"""Bosch2Lox service: polls a Bosch IP-Modul / KM200 gateway locally and serves an HTTP API for Loxone."""
import copy
import json
import logging
import os
import re
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from urllib.parse import parse_qs, unquote, urlparse

from . import faults, km200, lbms, loxone

LOG = logging.getLogger("bosch2lox")
VERSION = "0.4.3"
MASK = "********"

DEFAULT_MODES = {
    "heating": {"label": "Vytapeni", "num": 1, "writes": [], "match": []},
    "cooling": {"label": "Chlazeni", "num": 2, "writes": [], "match": []},
    "summer": {"label": "Trvale leto", "num": 3, "writes": [], "match": []},
    "auto": {"label": "Automaticky", "num": 4, "writes": [], "match": []},
}

DEFAULT_CONFIG = {
    "http_port": 8078,
    "http_bind": "0.0.0.0",
    "api_key": "",
    "poll_interval": 60,
    "loglevel": "INFO",
    "device": {"host": "", "gateway_password": "", "private_password": ""},
    "points": [
        {"id": "outdoor_temp", "path": "/system/sensors/temperatures/outdoor_t1"},
        {"id": "supply_temp", "path": "/system/sensors/temperatures/supply_t1"},
    ],
    "modes": copy.deepcopy(DEFAULT_MODES),
    "udp": {"enabled": False, "host": "", "port": 0, "prefix": "bosch2lox"},
    "loxone_text": {"enabled": False, "miniserver": "1", "input": ""},
}

ID_RE = re.compile(r"^[a-z0-9_]{1,32}$")
PATH_RE = re.compile(r"^/[A-Za-z0-9_/.\-]{1,200}$")


DESC_EXACT, DESC_RE = {}, []


def load_descriptions():
    """Human readable meaning of known data points (descriptions.json next to this file)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "descriptions.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        LOG.warning("descriptions.json not loaded: %s", exc)
        return
    DESC_EXACT.clear()
    del DESC_RE[:]
    for key, text in data.items():
        if "{n}" in key:
            DESC_RE.append((re.compile("^" + re.escape(key).replace(re.escape("{n}"), "[0-9]+") + "$"), text))
        else:
            DESC_EXACT[key] = text


def describe(path):
    if path in DESC_EXACT:
        return DESC_EXACT[path]
    for rx, text in DESC_RE:
        if rx.match(path):
            return text
    return ""


SUWI_RE = re.compile(r"^/heatingCircuits/hc[0-9]+/suWiSwitchMode$")
SUWI_VALUES = (("heating", "forced"), ("cooling", "cooling"), ("summer", "off"), ("auto", "automatic"))
POINT_CANDIDATES = (
    ("outdoor_temp", "/system/sensors/temperatures/outdoor_t1"),
    ("supply_temp", "/system/sensors/temperatures/supply_t1"),
    ("return_temp", "/system/sensors/temperatures/return"),
    ("dhw_temp", "/dhwCircuits/dhw1/actualTemp"),
    ("room_temp", "/heatingCircuits/hc1/roomtemperature"),
    ("modulation", "/heatSources/actualModulation"),
    ("supply_setpoint", "/system/sensors/temperatures/supply_t1_setpoint"),
    ("dhw_setpoint", "/dhwCircuits/dhw1/currentSetpoint"),
    ("dhw_charge", "/dhwCircuits/dhw1/charge"),
    ("dhw_mode", "/dhwCircuits/dhw1/operationMode"),
    ("dhw_charge_setpoint", "/dhwCircuits/dhw1/singleChargeSetpoint"),
    ("dhw_charge_duration", "/dhwCircuits/dhw1/chargeDuration"),
    ("dhw_level_high", "/dhwCircuits/dhw1/temperatureLevels/high"),
    ("dhw_level_low", "/dhwCircuits/dhw1/temperatureLevels/low"),
    ("dhw_level_eco", "/dhwCircuits/dhw1/temperatureLevels/eco"),
)
HEALTH_LEVEL = {"ok": 0, "maintenance": 1, "error": 2}
CHARGE_RE = re.compile(r"^/dhwCircuits/(dhw[0-9]+)/charge$")


DHW_RE = re.compile(r"^/dhwCircuits/(dhw[0-9]+)/(charge|operationMode|singleChargeSetpoint|chargeDuration|"
                    r"temperatureLevels/(?:high|low|eco))$")
DHW_MODE_TITLES = (  # KM200 value -> name on the HPC 400 display (ASCII-only source)
    ("Off", "Vypnuto"),
    ("low", "Komfort"),
    ("high", "Eco"),
    ("eco", "Eco+"),
    ("ownprogram", "Vlastn\u00ed program"),
)
DHW_ANALOG_TITLES = {
    "singleChargeSetpoint": ("dhw_charge_setpoint", "teplota jednor\u00e1zov\u00e9ho oh\u0159evu (\u00b0C)"),
    "chargeDuration": ("dhw_charge_duration", "d\u00e9lka jednor\u00e1zov\u00e9ho oh\u0159evu (min)"),
    "temperatureLevels/low": ("dhw_level_low", "teplota Komfort (\u00b0C)"),
    "temperatureLevels/high": ("dhw_level_high", "teplota Eco (\u00b0C)"),
    "temperatureLevels/eco": ("dhw_level_eco", "teplota Eco+ (\u00b0C)"),
}


def dhw_mode_title(value):
    return dict(DHW_MODE_TITLES).get(value, value)


def extra_commands(scan):
    """Ready-made Loxone commands for well-known writeable points found in the scan."""
    out = []
    for leaf in (scan or {}).get("leaves", []):
        m = DHW_RE.match(leaf.get("id") or "")
        if not (m and leaf.get("writeable")):
            continue
        circuit, kind = m.group(1), m.group(2)
        suffix = "" if circuit == "dhw1" else " " + circuit
        key_suffix = "" if circuit == "dhw1" else "_" + circuit
        allowed = leaf.get("allowedValues") or []
        base = "/api/set?path=%s&value=" % leaf["id"]
        if kind == "charge" and "start" in allowed:
            out.append({"key": "dhw_charge_start" + key_suffix, "analog": False,
                        "title": "Tepl\u00e1 voda%s - jednor\u00e1zov\u00fd oh\u0159ev start" % suffix,
                        "url": base + "start"})
            out.append({"key": "dhw_charge_stop" + key_suffix, "analog": False,
                        "title": "Tepl\u00e1 voda%s - jednor\u00e1zov\u00fd oh\u0159ev stop" % suffix,
                        "url": base + "stop"})
        elif kind == "operationMode":
            for value, title in DHW_MODE_TITLES:
                if value in allowed:
                    out.append({"key": "dhw_mode_%s%s" % (value.lower(), key_suffix), "analog": False,
                                "title": "Tepl\u00e1 voda%s - re\u017eim %s" % (suffix, title),
                                "url": base + value})
        elif kind in DHW_ANALOG_TITLES and "minValue" in leaf and "maxValue" in leaf:
            key, title = DHW_ANALOG_TITLES[kind]
            out.append({"key": key + key_suffix, "analog": True,
                        "title": "Tepl\u00e1 voda%s - %s" % (suffix, title),
                        "url": base + "<v>", "min": leaf["minValue"], "max": leaf["maxValue"]})
    return out


def check_value(leaf, value):
    """Validate/limit a value against the point's metadata from the scan (KM200 rejects anything else)."""
    if not leaf:
        return value
    allowed = leaf.get("allowedValues")
    if isinstance(value, str) and isinstance(allowed, list) and allowed:
        if value not in allowed:
            raise ValueError("value '%s' not allowed for %s (allowed: %s)" % (value, leaf.get("id"), ", ".join(allowed)))
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        lo, hi = leaf.get("minValue"), leaf.get("maxValue")
        if isinstance(lo, (int, float)) and value < lo:
            value = lo
        if isinstance(hi, (int, float)) and value > hi:
            value = hi
        if leaf.get("type") == "floatValue":
            value = float(round(value * 2) / 2.0)  # KM200 setpoints use 0.5 steps
    return value


def suggest(scan):
    """Propose mode and status point settings from a device scan (nothing is saved)."""
    leaves = {l.get("id"): l for l in (scan or {}).get("leaves", [])}
    switches = [leaves[p] for p in sorted(leaves) if SUWI_RE.match(p or "") and leaves[p].get("writeable")]
    modes = {k: {"writes": [], "match": []} for k in DEFAULT_MODES}
    notes = []
    for leaf in switches:
        allowed = leaf.get("allowedValues") or []
        current = leaf["id"].replace("suWiSwitchMode", "currentSuWiMode")
        match_path = current if current in leaves else leaf["id"]
        for mode, value in SUWI_VALUES:
            if value not in allowed:
                continue
            modes[mode]["writes"].append({"path": leaf["id"], "value": value})
            if mode != "auto":  # automatic shows the real operation (heating/cooling/summer)
                modes[mode]["match"].append({"path": match_path, "value": value})
    if not leaves:
        notes.append("no_scan")
    elif not switches:
        notes.append("no_switch")
    elif not modes["cooling"]["writes"]:
        notes.append("no_cooling")
    points = [{"id": pid, "path": path} for pid, path in POINT_CANDIDATES
              if isinstance(leaves.get(path, {}).get("value"), (int, float))
              or (leaves.get(path, {}).get("value") in (leaves.get(path, {}).get("allowedValues") or []))]
    return {"found": bool(switches), "modes": modes, "points": points, "notes": notes}


def parse_value(text):
    """'21.5' -> 21.5, '3' -> 3, 'auto' -> 'auto' (KM200 is strict about JSON types)."""
    if isinstance(text, (int, float)):
        return text
    s = str(text).strip()
    if re.match(r"^-?\d+$", s):
        return int(s)
    if re.match(r"^-?\d+\.\d+$", s):
        return float(s)
    return s


def same_value(a, b):
    if a is None or b is None:
        return False
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError):
        return str(a).strip().lower() == str(b).strip().lower()


def num(value):
    """Loxone-friendly number (bools -> 0/1, strings -> None)."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class Config:
    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.data = copy.deepcopy(DEFAULT_CONFIG)
        self.load()

    def load(self):
        try:
            with open(self.path) as fh:
                loaded = json.load(fh)
        except FileNotFoundError:
            self.save()
            return
        except ValueError as exc:
            LOG.error("Config %s is not valid JSON (%s) - using defaults", self.path, exc)
            return
        merged = copy.deepcopy(DEFAULT_CONFIG)
        for k, v in loaded.items():
            if k in ("device", "udp", "loxone_text") and isinstance(v, dict):
                merged[k].update(v)
            elif k == "modes" and isinstance(v, dict):
                for mk, mv in v.items():
                    merged["modes"].setdefault(mk, {}).update(mv)
            else:
                merged[k] = v
        self.data = merged

    def save(self):
        with self.lock:
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w") as fh:
                json.dump(self.data, fh, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass

    def public(self):
        d = copy.deepcopy(self.data)
        for k in ("gateway_password", "private_password"):
            d["device"][k + "_set"] = bool(d["device"].get(k))
            d["device"][k] = MASK if d["device"].get(k) else ""
        return d


class Manager:
    def __init__(self, config_path, data_dir=None):
        self.config = Config(config_path)
        self.data_dir = data_dir or os.path.join(os.path.dirname(os.path.abspath(config_path)), "data")
        self.client = None
        self.state = {"online": 0, "auth": 0, "mode": "", "mode_num": 0, "error": "", "last_poll": 0,
                      "fault": 0, "fault_count": 0, "fault_code": 0, "fault_text": "-"}
        self.points = {}
        self.point_text = {}
        self.point_legend = {}
        self.faults = []
        self.health = ""
        self.point_errors = {}
        self.last_sent = {}
        self.decoded = []
        self.text_sent = None
        self.text_sent_at = 0
        self.text_status = ""
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.scan = {"running": False, "current": "", "visited": 0, "pending": 0, "started": 0, "finished": 0}
        self.scan_stop = threading.Event()
        self.build_client()

    # ------------------------------------------------------------ device
    def build_client(self):
        dev = self.config.data["device"]
        self.client = km200.KM200(dev.get("host"), dev.get("gateway_password"), dev.get("private_password"))

    def configured(self):
        dev = self.config.data["device"]
        return bool(dev.get("host") and dev.get("gateway_password"))

    def poll_once(self):
        if not self.configured():
            self._set_state(online=0, auth=0, error="gateway not configured")
            return
        try:
            self.client.get("/gateway/uuid")
            online, auth, err = 1, 1, ""
        except km200.KMDecryptError:
            online, auth, err = 1, 0, "wrong gateway or private password"
        except km200.KMError as exc:
            online, auth, err = 1, 0, str(exc)
        except km200.KMConnectionError as exc:
            online, auth, err = 0, 0, str(exc)
        values, errors, texts, legends = {}, {}, {}, {}
        if auth:
            for p in self.config.data.get("points", []):
                try:
                    node = self.client.get(p["path"])
                    val = node.get("value") if isinstance(node, dict) else node
                    allowed = node.get("allowedValues") if isinstance(node, dict) else None
                    if isinstance(val, str) and isinstance(allowed, list) and val in allowed:
                        # text value -> its position in allowedValues, so Loxone gets a number
                        texts[p["id"]], legends[p["id"]] = val, allowed
                        val = allowed.index(val)
                    values[p["id"]] = val
                except (km200.KMError, km200.KMDecryptError, km200.KMConnectionError) as exc:
                    errors[p["id"]] = str(exc)
        mode, mode_num = self.detect_mode(values) if auth else ("", 0)
        fault = self.read_faults() if auth else {"fault": self.state.get("fault", 0),
                                                 "fault_count": self.state.get("fault_count", 0),
                                                 "fault_code": self.state.get("fault_code", 0)}
        self.points, self.point_errors = values, errors
        self.point_text, self.point_legend = texts, legends
        self._set_state(online=online, auth=auth, error=err, mode=mode, mode_num=mode_num,
                        last_poll=int(time.time()), **fault)
        self.push_udp()
        if auth:
            self.push_text()

    def read_faults(self):
        """Health status + active notifications -> fault (0 ok, 1 maintenance, 2 error), count and code."""
        health, items = "", []
        try:
            node = self.client.get("/system/healthStatus")
            health = str(node.get("value") or "")
        except (km200.KMError, km200.KMDecryptError, km200.KMConnectionError):
            pass
        try:
            node = self.client.get("/notifications")
            items = [i for i in (node.get("values") or []) if isinstance(i, dict)]
        except (km200.KMError, km200.KMDecryptError, km200.KMConnectionError):
            pass
        level = HEALTH_LEVEL.get(health.lower(), 0)
        if items and level == 0:
            level = 1
        decoded = [faults.decode(i) for i in items]
        code = next((d["code"] for d in decoded if d["code"]), 0)
        if items != self.faults:
            if items:
                LOG.warning("notifications: %s", "; ".join(
                    "%s %s" % (d["label"], d["title_en"] or "unknown code") for d in decoded)[:500])
            else:
                LOG.info("notifications cleared")
        self.faults, self.health, self.decoded = items, health, decoded
        return {"fault": level, "fault_count": len(items), "fault_code": code,
                "fault_text": faults.summary(decoded)}

    def push_text(self, force=False):
        """Send the fault text to a Miniserver virtual text input (on change, and every 30 min)."""
        cfg = self.config.data.get("loxone_text") or {}
        if not (cfg.get("enabled") and cfg.get("input")):
            return None
        text = self.state.get("fault_text") or "-"
        if not force and text == self.text_sent and time.time() - self.text_sent_at < 1800:
            return None
        ok, msg = lbms.send_text(cfg.get("miniserver", "1"), cfg.get("input"), text)
        if ok:
            self.text_sent, self.text_sent_at = text, time.time()
        if msg != self.text_status or not ok:
            (LOG.info if ok else LOG.warning)("fault text to Miniserver: %s", msg)
        self.text_status = msg
        return ok, msg

    def detect_mode(self, values):
        """A mode is active when all its 'match' points have the expected value."""
        cache = {}
        for name, m in self.config.data.get("modes", {}).items():
            checks = m.get("match") or []
            if not checks:
                continue
            ok = True
            for c in checks:
                path = c.get("path")
                if path not in cache:
                    try:
                        node = self.client.get(path)
                        cache[path] = node.get("value") if isinstance(node, dict) else node
                    except Exception:  # noqa: BLE001 - unreadable point = no match
                        cache[path] = None
                if not same_value(cache[path], c.get("value")):
                    ok = False
                    break
            if ok:
                return name, int(m.get("num", 0))
        return "", 0

    def _set_state(self, **kw):
        changed = {k: v for k, v in kw.items() if self.state.get(k) != v and k != "last_poll"}
        self.state.update(kw)
        if changed:
            LOG.info("state %s", ", ".join("%s=%s" % kv for kv in sorted(changed.items())))

    def set_mode(self, name):
        modes = self.config.data.get("modes", {})
        if name not in modes:
            raise KeyError("unknown mode '%s' (known: %s)" % (name, ", ".join(modes)))
        writes = modes[name].get("writes") or []
        if not writes:
            raise ValueError("mode '%s' has no write points configured yet - see Mody in the web UI" % name)
        for w in writes:
            LOG.info("mode %s: PUT %s = %s", name, w["path"], w["value"])
            self.client.put(w["path"], parse_value(w["value"]))
        self.poll_soon()
        return {"mode": name, "written": len(writes)}

    def get_path(self, path):
        return self.client.get(path)

    def set_path(self, path, value):
        leaf = next((l for l in (self.scan_result() or {}).get("leaves", []) if l.get("id") == path), None)
        if leaf is not None and not leaf.get("writeable"):
            raise ValueError("%s is not writeable" % path)
        value = check_value(leaf, parse_value(value))
        LOG.info("PUT %s = %s", path, value)
        self.client.put(path, value)
        self.poll_soon()
        return True

    def test(self):
        """Connection diagnostics for the web UI (never returns secrets)."""
        dev = self.config.data["device"]
        res = {"host": dev.get("host"), "reachable": False, "uuid_http": None, "auth": False,
               "auth_empty_private": None, "roots": {}, "hint": ""}
        try:
            status, body = self.client.raw_get("/gateway/uuid")
        except km200.KMConnectionError as exc:
            res["hint"] = "Gateway is not reachable: %s" % exc
            return res
        res["reachable"] = True
        res["uuid_http"] = status
        if status == 200:
            try:
                km200.decode_json(self.client.key, body)
                res["auth"] = True
            except km200.KMDecryptError:
                alt = km200.make_key(dev.get("gateway_password"), "")
                try:
                    km200.decode_json(alt, body)
                    res["auth_empty_private"] = True
                except km200.KMDecryptError:
                    res["auth_empty_private"] = False
        for root in km200.ROOTS:
            try:
                st, _ = self.client.raw_get(root)
            except km200.KMConnectionError:
                st = None
            res["roots"][root] = st
        open_roots = [r for r, s in res["roots"].items() if s == 200]
        if not res["auth"] and res["auth_empty_private"]:
            res["hint"] = ("Key works only with an EMPTY private password: no local password is set on the "
                           "gateway (cloud-only pairing). Set a personal password locally with a Bosch app.")
        elif not res["auth"]:
            res["hint"] = "Response cannot be decrypted - check the gateway password (label) and the private password."
        elif not open_roots:
            res["hint"] = ("Passwords are correct but the gateway blocks all data paths (HTTP 403): local access "
                           "is not enabled for this pairing.")
        else:
            res["hint"] = "OK - run the device scan to find the data points."
        return res

    def set_user_password(self, new_pw):
        """Store a personal (private) password in the gateway itself (PUT /gateway/userpassword).

        Needed when the gateway was paired only through the cloud (HomeCom Easy / Bosch ID): the key then
        works only with an empty private password and the gateway blocks all data paths.
        """
        new_pw = str(new_pw or "")
        if not re.match(r"^[A-Za-z0-9]{8,32}$", new_pw):
            raise ValueError("password must be 8-32 letters or digits (no special characters)")
        dev = self.config.data["device"]
        status, body = self.client.raw_get("/gateway/uuid")
        if status != 200:
            raise km200.KMError("/gateway/uuid", status)
        key = None
        for candidate in (dev.get("private_password") or "", ""):
            k = km200.make_key(dev.get("gateway_password"), candidate)
            try:
                km200.decode_json(k, body)
                key = k
                break
            except km200.KMDecryptError:
                continue
        if key is None:
            raise ValueError("gateway password (label) is wrong - cannot authenticate")
        client = km200.KM200(dev.get("host"), "", "")
        client.key = key
        LOG.info("setting personal password in the gateway")
        client.put("/gateway/userpassword", new_pw)
        with self.config.lock:
            dev["private_password"] = new_pw
            self.config.save()
        self.build_client()
        self.poll_soon(1)
        return True

    # ------------------------------------------------------------ scan
    def start_scan(self):
        if self.scan["running"]:
            return self.scan_status()
        self.scan_stop.clear()
        self.scan.update(running=True, current="", visited=0, pending=0, started=int(time.time()), finished=0)
        threading.Thread(target=self._scan_worker, name="scan", daemon=True).start()
        return self.scan_status()

    def _scan_worker(self):
        def prog(path, visited, pending):
            self.scan.update(current=path, visited=visited, pending=pending)

        try:
            result = km200.walk(self.client, progress=prog, stop=self.scan_stop)
            result["finished"] = int(time.time())
            os.makedirs(self.data_dir, exist_ok=True)
            with open(os.path.join(self.data_dir, "scan.json"), "w") as fh:
                json.dump(result, fh, indent=1, ensure_ascii=False)
            LOG.info("scan finished: %d data points, %d errors", len(result["leaves"]), len(result["errors"]))
        except Exception as exc:  # noqa: BLE001
            LOG.exception("scan failed: %s", exc)
            self.scan["error"] = str(exc)
        finally:
            self.scan.update(running=False, finished=int(time.time()))

    def scan_status(self):
        return dict(self.scan)

    def scan_result(self):
        try:
            with open(os.path.join(self.data_dir, "scan.json")) as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return None
        for leaf in data.get("leaves", []):
            leaf["desc"] = describe(leaf.get("id", ""))
        return data

    # ------------------------------------------------------------ config
    def update_config(self, new):
        with self.config.lock:
            d = self.config.data
            for k in ("http_port", "poll_interval"):
                if k in new:
                    d[k] = max(1, int(new[k]))
            for k in ("api_key", "loglevel", "http_bind"):
                if k in new:
                    d[k] = str(new[k]).strip()
            if "device" in new:
                for k in ("host", "gateway_password", "private_password"):
                    if k in new["device"]:
                        v = str(new["device"][k]).strip()
                        if v == MASK:
                            continue
                        d["device"][k] = km200.normalize_gateway_password(v) if k == "gateway_password" else v
            if "loxone_text" in new:
                lt = new["loxone_text"]
                d["loxone_text"] = {"enabled": bool(lt.get("enabled")),
                                    "miniserver": str(lt.get("miniserver") or "1").strip(),
                                    "input": str(lt.get("input") or "").strip()}
                self.text_sent = None
            if "udp" in new:
                u = new["udp"]
                d["udp"]["enabled"] = bool(u.get("enabled"))
                d["udp"]["host"] = str(u.get("host", "")).strip()
                d["udp"]["port"] = int(u.get("port") or 0)
                d["udp"]["prefix"] = (str(u.get("prefix") or "bosch2lox").strip() or "bosch2lox")
            if "points" in new:
                pts, seen = [], set()
                for p in new["points"]:
                    pid, path = str(p.get("id", "")).strip(), str(p.get("path", "")).strip()
                    if not pid and not path:
                        continue
                    if not ID_RE.match(pid) or pid in seen or pid in self.state:
                        raise ValueError("invalid or duplicate point id '%s' (a-z, 0-9, _)" % pid)
                    if not PATH_RE.match(path):
                        raise ValueError("invalid path '%s'" % path)
                    seen.add(pid)
                    pts.append({"id": pid, "path": path})
                d["points"] = pts
            if "modes" in new:
                for name, m in new["modes"].items():
                    if name not in d["modes"]:
                        continue
                    for part in ("writes", "match"):
                        if part in m:
                            rows = []
                            for r in m[part]:
                                path = str(r.get("path", "")).strip()
                                if not path:
                                    continue
                                if not PATH_RE.match(path):
                                    raise ValueError("invalid path '%s'" % path)
                                rows.append({"path": path, "value": str(r.get("value", "")).strip()})
                            d["modes"][name][part] = rows
                    if "label" in m:
                        d["modes"][name]["label"] = str(m["label"]).strip()
            self.config.save()
        logging.getLogger("bosch2lox").setLevel(self.config.data.get("loglevel", "INFO"))
        self.build_client()
        self.poll_soon(0.2)

    # ------------------------------------------------------------ output
    def snapshot(self):
        s = dict(self.state)
        for k, v in self.points.items():
            s[k] = v
        return s

    def flat(self):
        out = {}
        for k, v in self.snapshot().items():
            n = num(v)
            out[k] = n if n is not None else v
        return out

    def push_udp(self):
        u = self.config.data.get("udp", {})
        if not (u.get("enabled") and u.get("host") and u.get("port")):
            return
        prefix = u.get("prefix") or "bosch2lox"
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            for k, v in self.snapshot().items():
                n = num(v)
                if n is None or k == "last_poll":
                    continue
                if self.last_sent.get(k) == n:
                    continue
                sock.sendto(("%s/%s=%s" % (prefix, k, n)).encode("ascii"), (u["host"], int(u["port"])))
                self.last_sent[k] = n
            sock.close()
        except OSError as exc:
            LOG.warning("UDP send failed: %s", exc)

    # ------------------------------------------------------------ loop
    def loop(self):
        while not self.stop.is_set():
            try:
                self.poll_once()
            except Exception as exc:  # noqa: BLE001
                LOG.exception("poll crashed: %s", exc)
            self.wake.wait(max(10.0, float(self.config.data.get("poll_interval", 60))))
            self.wake.clear()

    def poll_soon(self, delay=2.0):
        def later():
            time.sleep(delay)
            self.wake.set()

        threading.Thread(target=later, daemon=True).start()

    def start(self):
        if km200.AES is None:
            LOG.error("pycryptodome missing - reinstall the plugin")
        threading.Thread(target=self.loop, name="poll", daemon=True).start()

    def shutdown(self):
        self.stop.set()
        self.wake.set()
        self.scan_stop.set()


# ---------------------------------------------------------------------------- HTTP API
def make_handler(manager, log_path):
    class Handler(BaseHTTPRequestHandler):
        server_version = "Bosch2Lox/" + VERSION

        def log_message(self, fmt, *args):
            LOG.debug("HTTP %s - %s", self.address_string(), fmt % args)

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _authorized(self, query):
            key = manager.config.data.get("api_key") or ""
            if not key:
                return True
            supplied = query.get("key", [""])[0] or self.headers.get("X-Api-Key", "")
            return supplied == key or self.client_address[0] in ("127.0.0.1", "::1")

        def _body(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            if not raw:
                return {}
            try:
                return json.loads(raw.decode("utf-8"))
            except ValueError:
                return {k: v[0] for k, v in parse_qs(raw.decode("utf-8")).items()}

        def do_POST(self):
            self.do_GET(body=self._body())

        def do_GET(self, body=None):
            url = urlparse(self.path)
            query = parse_qs(url.query)
            parts = [unquote(p) for p in url.path.strip("/").split("/") if p]
            try:
                self.route(parts, query, body or {})
            except km200.KMError as exc:
                self._send(502, {"ok": False, "error": str(exc), "http": exc.status})
            except km200.KMDecryptError as exc:
                self._send(502, {"ok": False, "error": str(exc)})
            except km200.KMConnectionError as exc:
                self._send(504, {"ok": False, "error": str(exc)})
            except (ValueError, KeyError) as exc:
                self._send(400, {"ok": False, "error": str(exc).strip("'\"")})
            except Exception as exc:  # pragma: no cover
                LOG.exception("HTTP error")
                self._send(500, {"ok": False, "error": str(exc)})

        def route(self, parts, query, body):
            if not parts:
                return self._send(200, {"service": "bosch2lox", "version": VERSION})
            if parts[0] != "api":
                return self._send(404, {"ok": False, "error": "not found"})
            p = parts[1:]
            if not p or p[0] == "status":
                flat = manager.flat()
                if len(p) == 2:  # plain value for simple Loxone virtual inputs
                    v = flat.get(p[1], "")
                    return self._send(200, "" if v is None else str(v), "text/plain; charset=utf-8")
                return self._send(200, flat)
            if p[0] == "details":
                return self._send(200, {"version": VERSION, "state": manager.snapshot(),
                                        "point_errors": manager.point_errors,
                                        "point_text": manager.point_text,
                                        "point_legend": manager.point_legend,
                                        "health": manager.health, "faults": manager.faults,
                                        "faults_decoded": manager.decoded,
                                        "text_status": manager.text_status,
                                        "point_desc": {pt["id"]: describe(pt["path"])
                                                       for pt in manager.config.data.get("points", [])},
                                        "modes": {k: {"label": m.get("label"), "num": m.get("num"),
                                                      "ready": bool(m.get("writes"))}
                                                  for k, m in manager.config.data["modes"].items()}})
            local = self.client_address[0] in ("127.0.0.1", "::1")
            if p[0] in ("secrets", "userpassword"):
                # only for the LoxBerry web UI (ajax.php runs on localhost behind the admin login)
                if not local:
                    return self._send(403, {"ok": False, "error": "only available from the LoxBerry web UI"})
                if p[0] == "secrets":
                    dev = manager.config.data["device"]
                    return self._send(200, {"gateway_password": dev.get("gateway_password", ""),
                                            "private_password": dev.get("private_password", "")})
                return self._send(200, {"ok": manager.set_user_password(body.get("password"))})
            if not self._authorized(query):
                return self._send(403, {"ok": False, "error": "invalid api key"})
            if p[0] == "mode" and len(p) == 2:
                return self._send(200, {"ok": True, "result": manager.set_mode(p[1])})
            if p[0] == "get":
                path = query.get("path", [body.get("path", "")])[0]
                return self._send(200, {"ok": True, "result": manager.get_path(path)})
            if p[0] == "set":
                path = query.get("path", [body.get("path", "")])[0]
                value = query.get("value", [body.get("value")])[0]
                if value is None:
                    raise ValueError("missing value")
                return self._send(200, {"ok": manager.set_path(path, value)})
            if p[0] == "test":
                return self._send(200, {"ok": True, "result": manager.test()})
            if p[0] == "scan":
                if len(p) == 2 and p[1] == "start":
                    return self._send(200, {"ok": True, "result": manager.start_scan()})
                if len(p) == 2 and p[1] == "stop":
                    manager.scan_stop.set()
                    return self._send(200, {"ok": True})
                if len(p) == 2 and p[1] == "result":
                    return self._send(200, manager.scan_result() or {"leaves": [], "errors": {}})
                return self._send(200, {"ok": True, "result": manager.scan_status()})
            if p[0] == "errorcode" and len(p) == 2:
                return self._send(200, {"ok": True, "result": faults.lookup(p[1])})
            if p[0] == "miniservers":
                return self._send(200, {"ok": True, "result": lbms.miniservers()})
            if p[0] == "loxone_text" and len(p) == 2 and p[1] == "test":
                cfg = manager.config.data.get("loxone_text") or {}
                ok, msg = lbms.send_text(cfg.get("miniserver", "1"), cfg.get("input"), "Bosch2Lox test")
                manager.text_sent = None  # the real text is sent again with the next poll
                return self._send(200, {"ok": ok, "result": msg})
            if p[0] == "commands":
                return self._send(200, {"ok": True, "result": extra_commands(manager.scan_result())})
            if p[0] == "suggest":
                return self._send(200, {"ok": True, "result": suggest(manager.scan_result())})
            if p[0] == "config":
                if self.command == "POST":
                    manager.update_config(body)
                return self._send(200, manager.config.public())
            if p[0] == "loxone" and len(p) == 2:
                base = self._base()
                cfg = manager.config.data
                if p[1] == "vo.xml":
                    xml = loxone.virtual_output(cfg["modes"], base, cfg.get("api_key", ""),
                                                extra_commands(manager.scan_result()))
                else:
                    labels = {pt["id"]: describe(pt["path"]) for pt in cfg.get("points", [])}
                    xml = loxone.virtual_http_input(cfg.get("points", []), base, cfg.get("poll_interval", 60), labels)
                return self._send(200, xml, "application/xml; charset=utf-8")
            if p[0] == "log":
                lines = int(query.get("lines", ["200"])[0])
                try:
                    with open(log_path, encoding="utf-8", errors="replace") as fh:
                        text = "".join(fh.readlines()[-lines:])
                except (OSError, TypeError):
                    text = ""
                return self._send(200, text, "text/plain; charset=utf-8")
            return self._send(404, {"ok": False, "error": "unknown endpoint"})

        def _base(self):
            host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "loxberry"
            return "http://%s:%s" % (host.split(":")[0], manager.config.data.get("http_port", 8078))

    return Handler


def setup_logging(log_path, level):
    logger = logging.getLogger("bosch2lox")
    logger.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s")
    if log_path:
        os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
        fh = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)


def run(config_path, log_path=None, port=None, data_dir=None):
    manager = Manager(config_path, data_dir)
    setup_logging(log_path, manager.config.data.get("loglevel", "INFO"))
    LOG.info("Bosch2Lox %s starting (config %s)", VERSION, config_path)
    load_descriptions()
    faults.load()
    manager.start()
    http_port = int(port or manager.config.data.get("http_port", 8078))
    server = ThreadingHTTPServer((manager.config.data.get("http_bind", "0.0.0.0"), http_port),
                                 make_handler(manager, log_path))
    server.daemon_threads = True

    import signal

    def _term(*_):
        threading.Thread(target=server.shutdown, daemon=True).start()

    try:
        signal.signal(signal.SIGTERM, _term)
    except ValueError:  # not in main thread (tests)
        pass
    LOG.info("HTTP API listening on port %s", http_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        manager.shutdown()
        server.server_close()
