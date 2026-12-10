"""End-to-end test against a fake KM200 gateway (no real hardware needed).

Run: python3 tests/test_bosch2lox.py
"""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bin"))
from bosch2lox import km200, service  # noqa: E402

GW, PRIV = "abcd-EFGH-ijkl-MNOP", "secret123"
STATE = {"priv": ""}


def key():
    return km200.make_key(GW, STATE["priv"])


TREE = {
    "/gateway": {"id": "/gateway", "type": "refEnum", "references": [{"id": "/gateway/uuid"}]},
    "/gateway/uuid": {"id": "/gateway/uuid", "type": "stringValue", "value": "123456789", "writeable": 0},
    "/system": {"id": "/system", "type": "refEnum", "references": [{"id": "/system/sensors"},
                                                                    {"id": "/system/healthStatus"}]},
    "/system/healthStatus": {"id": "/system/healthStatus", "type": "stringValue", "value": "ok",
                             "allowedValues": ["error", "maintenance", "ok"]},
    "/notifications": {"id": "/notifications", "type": "errorList", "values": []},
    "/dhwCircuits": {"id": "/dhwCircuits", "type": "refEnum", "references": [
        {"id": "/dhwCircuits/dhw1/charge"}, {"id": "/dhwCircuits/dhw1/operationMode"},
        {"id": "/dhwCircuits/dhw1/singleChargeSetpoint"}, {"id": "/dhwCircuits/dhw1/temperatureLevels/high"}]},
    "/dhwCircuits/dhw1/operationMode": {"id": "/dhwCircuits/dhw1/operationMode", "type": "stringValue",
                                        "value": "high", "writeable": 1,
                                        "allowedValues": ["Off", "low", "high", "ownprogram", "eco"]},
    "/dhwCircuits/dhw1/singleChargeSetpoint": {"id": "/dhwCircuits/dhw1/singleChargeSetpoint", "type": "floatValue",
                                               "value": 65, "writeable": 1, "minValue": 50, "maxValue": 70},
    "/dhwCircuits/dhw1/temperatureLevels/high": {"id": "/dhwCircuits/dhw1/temperatureLevels/high",
                                                 "type": "floatValue", "value": 40, "writeable": 0,
                                                 "minValue": 30, "maxValue": 46},
    "/dhwCircuits/dhw1/charge": {"id": "/dhwCircuits/dhw1/charge", "type": "stringValue", "value": "stop",
                                 "writeable": 1, "allowedValues": ["stop", "start"]},
    "/system/sensors": {"id": "/system/sensors", "type": "refEnum",
                        "references": [{"id": "/system/sensors/temperatures/outdoor_t1"}]},
    "/system/sensors/temperatures/outdoor_t1": {"id": "/system/sensors/temperatures/outdoor_t1",
                                                "type": "floatValue", "value": 3.5, "unitOfMeasure": "C"},
    "/heatingCircuits": {"id": "/heatingCircuits", "type": "refEnum", "references": [{"id": "/heatingCircuits/hc1"}]},
    "/heatingCircuits/hc1": {"id": "/heatingCircuits/hc1", "type": "refEnum",
                             "references": [{"id": "/heatingCircuits/hc1/suWiSwitchMode"},
                                            {"id": "/heatingCircuits/hc1/cooling"}]},
    "/heatingCircuits/hc1/suWiSwitchMode": {"id": "/heatingCircuits/hc1/suWiSwitchMode", "type": "stringValue",
                                            "value": "automatic", "writeable": 1,
                                            "allowedValues": ["off", "automatic", "forced"]},
    "/heatingCircuits/hc1/cooling": {"id": "/heatingCircuits/hc1/cooling", "type": "stringValue",
                                     "value": "off", "writeable": 1, "allowedValues": ["off", "on"]},
}
LOCKED = {"/solarCircuits"}


MS_CALLS = []


class FakeMiniserver(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        MS_CALLS.append((self.path, self.headers.get("Authorization", "")))
        body = b'<LL control="dev/sps/io/x" value="1" Code="200"/>'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _reply(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("User-Agent") != "TeleHeater":
            return self._reply(403)
        node = TREE.get(self.path)
        if node is None or self.path in LOCKED or (not STATE["priv"] and self.path != "/gateway/uuid"):
            return self._reply(403)
        self._reply(200, km200.encrypt(key(), json.dumps(node)))

    def do_PUT(self):
        body = self.rfile.read(int(self.headers.get("Content-Length")))
        if self.path == "/gateway/userpassword":
            STATE["priv"] = km200.decode_json(key(), body)["value"]
            return self._reply(204)
        if not STATE["priv"]:
            return self._reply(403)
        node = TREE.get(self.path)
        if not node or not node.get("writeable"):
            return self._reply(403)
        val = km200.decode_json(key(), body)["value"]
        if "allowedValues" in node and val not in node["allowedValues"]:
            return self._reply(400)
        node["value"] = val
        self._reply(204)


def get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read())


def main():
    # crypto round trip incl. block-size edge cases
    for n in range(0, 40):
        s = "x" * n
        assert km200.decrypt(key(), km200.encrypt(key(), s)) == s
    fake = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    host = "127.0.0.1:%d" % fake.server_port

    tmp = tempfile.mkdtemp()
    ms = ThreadingHTTPServer(("127.0.0.1", 0), FakeMiniserver)
    threading.Thread(target=ms.serve_forever, daemon=True).start()
    os.makedirs(os.path.join(tmp, "lb", "config", "system"))
    with open(os.path.join(tmp, "lb", "config", "system", "general.json"), "w") as fh:
        json.dump({"Miniserver": {"2": {"Name": "MS2", "Ipaddress": "127.0.0.1", "Port": str(ms.server_port),
                                         "Admin_raw": "lbuser", "Pass_raw": "lb-secret-pw"}}}, fh)
    os.environ["LBHOMEDIR"] = os.path.join(tmp, "lb")
    cfgp = os.path.join(tmp, "config.json")
    t = threading.Thread(target=service.run, args=(cfgp, os.path.join(tmp, "l.log"), 18978, tmp), daemon=True)
    t.start()
    time.sleep(1)
    base = "http://127.0.0.1:18978"

    def post(path, data):
        req = urllib.request.Request(base + path, data=json.dumps(data).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())

    # cloud-only pairing: no local private password yet, user enters some guess
    cfg = post("/api/config", {"device": {"host": host, "gateway_password": GW, "private_password": "guess"}})
    assert cfg["device"]["gateway_password"] == service.MASK and "abcd" not in json.dumps(cfg)
    test = get(base + "/api/test")["result"]
    assert test["reachable"] and not test["auth"] and test["auth_empty_private"], test
    assert get(base + "/api/secrets")["private_password"] == "guess"  # localhost = web UI
    post("/api/userpassword", {"password": PRIV})
    assert STATE["priv"] == PRIV
    test = get(base + "/api/test")["result"]
    assert test["auth"] and test["roots"]["/solarCircuits"] == 403 and test["roots"]["/system"] == 200, test
    stored = json.load(open(cfgp))
    assert stored["device"]["gateway_password"] == "abcdEFGHijklMNOP"

    # modes
    post("/api/config", {"modes": {
        "cooling": {"writes": [{"path": "/heatingCircuits/hc1/cooling", "value": "on"}],
                    "match": [{"path": "/heatingCircuits/hc1/cooling", "value": "on"}]},
        "summer": {"writes": [{"path": "/heatingCircuits/hc1/cooling", "value": "off"},
                              {"path": "/heatingCircuits/hc1/suWiSwitchMode", "value": "off"}],
                   "match": [{"path": "/heatingCircuits/hc1/suWiSwitchMode", "value": "off"}]},
        "heating": {"writes": [{"path": "/heatingCircuits/hc1/cooling", "value": "off"},
                               {"path": "/heatingCircuits/hc1/suWiSwitchMode", "value": "forced"}],
                    "match": [{"path": "/heatingCircuits/hc1/suWiSwitchMode", "value": "forced"}]}},
        "points": [{"id": "outdoor_temp", "path": "/system/sensors/temperatures/outdoor_t1"},
                   {"id": "dhw_charge", "path": "/dhwCircuits/dhw1/charge"}]})
    assert get(base + "/api/mode/cooling")["ok"]
    time.sleep(3)
    st = get(base + "/api/status")
    assert st["mode_num"] == 2 and st["outdoor_temp"] == 3.5 and st["online"] == 1 and st["auth"] == 1, st
    assert st["dhw_charge"] == 0 and st["fault"] == 0 and st["fault_code"] == 0, st
    # one-off hot water charge + a fault reported by the gateway
    get(base + "/api/set?path=/dhwCircuits/dhw1/charge&value=start")
    TREE["/system/healthStatus"]["value"] = "error"
    TREE["/notifications"]["values"] = [{"t": "2026-12-04T12:16:23", "dcd": "A01", "ccd": 5246, "cat": "C"},
                                        {"t": "2026-12-04T12:17:00", "dcd": "A11", "ccd": 99999}]
    post("/api/config", {"loxone_text": {"enabled": True, "miniserver": "2", "input": "21b5-text-uuid"}})
    time.sleep(3)
    st = get(base + "/api/status")
    assert st["dhw_charge"] == 1 and st["fault"] == 2 and st["fault_code"] == 5246 and st["fault_count"] == 2, st
    assert st["fault_text"].startswith("A01-5246 Poplach Z1: elektrick") and st["fault_text"].endswith("(+1)"), st
    det = get(base + "/api/details")
    assert det["point_text"]["dhw_charge"] == "start" and det["faults"][0]["dcd"] == "A01", det
    d0, d1 = det["faults_decoded"]
    assert d0["known"] and d0["level"] == "Customer" and len(d0["alternatives"]) == 12 and "boost" in d0["title_en"], d0
    assert not d1["known"] and d1["label"] == "A11-99999" and d1["title"] == "", d1
    # fault text pushed to the Miniserver virtual text input with the LoxBerry login, credentials never exposed
    assert MS_CALLS, "no call to the Miniserver"
    path, authz = MS_CALLS[-1]
    assert path.startswith("/dev/sps/io/21b5-text-uuid/A01-5246%20Poplach%20Z1") and authz.startswith("Basic "), MS_CALLS[-1]
    mss = get(base + "/api/miniservers")["result"]
    assert mss == [{"no": "2", "name": "MS2", "ip": "127.0.0.1"}], mss
    assert get(base + "/api/loxone_text/test")["ok"] and MS_CALLS[-1][0].endswith("/Bosch2Lox%20test")
    look = get(base + "/api/errorcode/5448")["result"]
    assert look["known"] and "chladiva" in look["title"] and look["title_en"], look
    assert "lb-secret-pw" not in json.dumps(det) + json.dumps(mss)
    TREE["/system/healthStatus"]["value"] = "ok"
    TREE["/notifications"]["values"] = []
    get(base + "/api/mode/heating")
    time.sleep(3)
    assert get(base + "/api/status")["mode_num"] == 1
    assert TREE["/heatingCircuits/hc1/cooling"]["value"] == "off"
    # invalid write is reported
    try:
        get(base + "/api/set?path=/heatingCircuits/hc1/cooling&value=maybe")
        raise AssertionError("expected error")
    except urllib.error.HTTPError as e:
        assert e.code == 502
    # scan
    get(base + "/api/scan/start")
    for _ in range(50):
        if not get(base + "/api/scan")["result"]["running"]:
            break
        time.sleep(0.3)
    res = get(base + "/api/scan/result")
    ids = {l["id"] for l in res["leaves"]}
    assert "/heatingCircuits/hc1/suWiSwitchMode" in ids and res["errors"].get("/solarCircuits") == 403, res
    assert any(l["id"].endswith("suWiSwitchMode") and "forced" in l["desc"] for l in res["leaves"])
    sug = get(base + "/api/suggest")["result"]
    assert sug["found"] and sug["modes"]["heating"]["writes"] == [
        {"path": "/heatingCircuits/hc1/suWiSwitchMode", "value": "forced"}], sug
    assert sug["modes"]["summer"]["match"] == [{"path": "/heatingCircuits/hc1/suWiSwitchMode", "value": "off"}]
    assert sug["modes"]["auto"]["writes"] and not sug["modes"]["auto"]["match"]
    assert "no_cooling" in sug["notes"] and sug["points"] == [
        {"id": "outdoor_temp", "path": "/system/sensors/temperatures/outdoor_t1"},
        {"id": "dhw_charge", "path": "/dhwCircuits/dhw1/charge"},
        {"id": "dhw_mode", "path": "/dhwCircuits/dhw1/operationMode"},
        {"id": "dhw_charge_setpoint", "path": "/dhwCircuits/dhw1/singleChargeSetpoint"},
        {"id": "dhw_level_high", "path": "/dhwCircuits/dhw1/temperatureLevels/high"}], sug
    # hot water commands: modes with display names, analog setpoint with <v>, read-only level skipped
    cmds = {c["key"]: c for c in get(base + "/api/commands")["result"]}
    assert set(cmds) == {"dhw_charge_start", "dhw_charge_stop", "dhw_mode_off", "dhw_mode_high", "dhw_mode_low",
                         "dhw_mode_eco", "dhw_mode_ownprogram", "dhw_charge_setpoint"}, sorted(cmds)
    assert cmds["dhw_mode_low"]["title"].endswith("Komfort") and cmds["dhw_mode_high"]["title"].endswith("Eco") and cmds["dhw_mode_eco"]["title"].endswith("Eco+")
    assert cmds["dhw_charge_setpoint"]["analog"] and cmds["dhw_charge_setpoint"]["url"].endswith("value=<v>")
    xml = urllib.request.urlopen(base + "/api/loxone/vo.xml").read().decode()
    assert "/api/mode/cooling" in xml and "/api/set?path=/dhwCircuits/dhw1/charge&amp;value=start" in xml, xml
    assert 'singleChargeSetpoint&amp;value=&lt;v&gt;" CmdOnHTTP="" CmdOnPost="" CmdOffMethod="GET" CmdOff="" ' \
           'CmdOffHTTP="" CmdOffPost="" Analog="true"' in xml, xml
    # writes are checked against the scan: clamped to the range, 0.5 steps, unknown text and read-only refused
    get(base + "/api/set?path=/dhwCircuits/dhw1/singleChargeSetpoint&value=80")
    assert TREE["/dhwCircuits/dhw1/singleChargeSetpoint"]["value"] == 70.0
    get(base + "/api/set?path=/dhwCircuits/dhw1/singleChargeSetpoint&value=55.3")
    assert TREE["/dhwCircuits/dhw1/singleChargeSetpoint"]["value"] == 55.5
    get(base + "/api/set?path=/dhwCircuits/dhw1/operationMode&value=eco")
    assert TREE["/dhwCircuits/dhw1/operationMode"]["value"] == "eco"
    for bad in ("/dhwCircuits/dhw1/operationMode&value=turbo", "/dhwCircuits/dhw1/temperatureLevels/high&value=45"):
        try:
            get(base + "/api/set?path=" + bad)
            raise AssertionError("expected error for " + bad)
        except urllib.error.HTTPError as e:
            assert e.code == 400, (bad, e.code)
    post("/api/config", {"points": [{"id": "outdoor_temp", "path": "/system/sensors/temperatures/outdoor_t1"},
                                    {"id": "dhw_mode", "path": "/dhwCircuits/dhw1/operationMode"}]})
    time.sleep(2.5)
    st = get(base + "/api/status")
    assert st["dhw_mode"] == 4, st
    xml = urllib.request.urlopen(base + "/api/loxone/vi.xml").read().decode()
    assert '"outdoor_temp":\\v' in xml
    log = open(os.path.join(tmp, "l.log")).read()
    assert PRIV not in log and "abcdEFGH" not in log and "lb-secret-pw" not in log and "lbuser" not in log
    time.sleep(2.5)
    assert get(base + "/api/status")["fault_text"] == "-" and MS_CALLS[-1][0].endswith("/-"), MS_CALLS[-1]
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    import urllib.error  # noqa: F401
    main()
