"""Local client for Bosch / Buderus / Junkers iCom gateways (IP-Modul, KM200, KM100, MB LAN 2).

Protocol (reverse engineered by the community, see FHEM 47_KM200, ioBroker.km200,
bosch-thermostat-client):
  * plain HTTP on port 80, header "User-Agent: TeleHeater"
  * every JSON body is AES-256-ECB encrypted and base64 encoded
  * key = MD5(gateway_password + SALT) || MD5(SALT + private_password)
    - gateway_password: the device password from the label, without dashes
    - private_password: the personal password set when the gateway was paired with a Bosch app
  * write = HTTP PUT of the encrypted JSON {"value": ...}, success = HTTP 204
"""
import base64
import hashlib
import json
import threading
import time
import urllib.error
import urllib.request

try:
    from Crypto.Cipher import AES
except ImportError:  # pragma: no cover - reported by the service at start-up
    AES = None

SALT = bytes.fromhex("867845e97c4e29dce522b9a7d3a3e07b152bffadddbed7f5ffd842e9895ad1e4")
HEADERS = {"User-Agent": "TeleHeater", "Content-Type": "application/json", "Connection": "close"}
BS = 16


class KMError(Exception):
    """Gateway answered with an HTTP error (403 = path not allowed / not existing)."""

    def __init__(self, path, status, text=""):
        self.path = path
        self.status = status
        super().__init__("%s: HTTP %s %s" % (path, status, text))


class KMDecryptError(Exception):
    """Response could not be decrypted -> wrong gateway or private password."""


class KMConnectionError(Exception):
    pass


def normalize_gateway_password(pw):
    return "".join(ch for ch in str(pw or "") if ch not in "- \t")


def make_key(gateway_password, private_password):
    gw = normalize_gateway_password(gateway_password).encode("utf-8")
    priv = str(private_password or "").encode("utf-8")
    return hashlib.md5(gw + SALT).digest() + hashlib.md5(SALT + priv).digest()


def encrypt(key, plaintext):
    if AES is None:
        raise RuntimeError("pycryptodome is not installed")
    data = plaintext.encode("utf-8") if isinstance(plaintext, str) else plaintext
    if len(data) % BS:
        data += b"\x00" * (BS - len(data) % BS)
    return base64.b64encode(AES.new(key, AES.MODE_ECB).encrypt(data))


def decrypt(key, payload):
    if AES is None:
        raise RuntimeError("pycryptodome is not installed")
    try:
        raw = base64.b64decode(payload.strip() if isinstance(payload, (bytes, str)) else payload)
    except (ValueError, TypeError) as exc:
        raise KMDecryptError("response is not base64: %s" % exc)
    if not raw:
        return ""
    if len(raw) % BS:
        raw += b"\x00" * (BS - len(raw) % BS)
    plain = AES.new(key, AES.MODE_ECB).decrypt(raw).rstrip(b"\x00")
    # some firmwares use PKCS#7 padding instead of zero padding
    if plain and 0 < plain[-1] < BS and plain.endswith(bytes([plain[-1]]) * plain[-1]):
        plain = plain[: -plain[-1]]
    try:
        return plain.decode("utf-8")
    except UnicodeDecodeError:
        raise KMDecryptError("cannot decrypt response - wrong gateway or private password")


def decode_json(key, payload):
    text = decrypt(key, payload)
    try:
        return json.loads(text) if text else {}
    except ValueError:
        raise KMDecryptError("decrypted data is not JSON - wrong gateway or private password")


class KM200:
    def __init__(self, host, gateway_password, private_password, timeout=10):
        self.host = (host or "").strip()
        self.key = make_key(gateway_password, private_password)
        self.timeout = timeout
        self.lock = threading.Lock()  # the gateway does not like parallel requests
        self.last_request = 0.0

    def _url(self, path):
        if not path.startswith("/"):
            path = "/" + path
        return "http://%s%s" % (self.host, path)

    def _request(self, method, path, body=None):
        if not self.host:
            raise KMConnectionError("no gateway host configured")
        req = urllib.request.Request(self._url(path), data=body, method=method, headers=HEADERS)
        with self.lock:
            wait = 0.15 - (time.time() - self.last_request)
            if wait > 0:
                time.sleep(wait)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as res:
                    return res.status, res.read()
            except urllib.error.HTTPError as exc:
                return exc.code, exc.read() or b""
            except (urllib.error.URLError, OSError) as exc:
                raise KMConnectionError("%s: %s" % (self.host, getattr(exc, "reason", exc)))
            finally:
                self.last_request = time.time()

    def raw_get(self, path):
        """Return (status, raw body) without decrypting."""
        return self._request("GET", path)

    def get(self, path):
        status, body = self._request("GET", path)
        if status != 200:
            raise KMError(path, status)
        return decode_json(self.key, body)

    def put(self, path, value):
        body = encrypt(self.key, json.dumps({"value": value}, separators=(",", ":")))
        status, resp = self._request("PUT", path, body)
        if status not in (200, 204):
            raise KMError(path, status, resp[:80].decode("latin-1", "replace"))
        return True


ROOTS = (
    "/gateway",
    "/system",
    "/heatingCircuits",
    "/dhwCircuits",
    "/heatSources",
    "/solarCircuits",
    "/notifications",
    "/application",
    "/devices",
    "/ventilation",
    "/recordings",
)
SKIP_PREFIXES = ("/recordings/",)  # history data: huge and useless for control


def leaf_info(node):
    keep = ("id", "type", "value", "writeable", "recordable", "allowedValues", "unitOfMeasure",
            "minValue", "maxValue", "stepSize", "state")
    return {k: node[k] for k in keep if k in node}


def walk(client, roots=ROOTS, progress=None, stop=None, limit=3000):
    """Breadth-first walk over the refEnum tree. Returns dict with leaves and errors."""
    queue = list(roots)
    seen = set()
    leaves, errors = [], {}
    while queue and len(seen) < limit:
        if stop is not None and stop.is_set():
            break
        path = queue.pop(0)
        if path in seen or any(path.startswith(p) for p in SKIP_PREFIXES):
            continue
        seen.add(path)
        if progress:
            progress(path, len(seen), len(queue))
        try:
            node = client.get(path)
        except KMError as exc:
            errors[path] = exc.status
            continue
        except KMDecryptError as exc:
            errors[path] = "decrypt: %s" % exc
            continue
        if not isinstance(node, dict):
            continue
        if node.get("type") == "refEnum":
            for ref in node.get("references", []):
                rid = ref.get("id")
                if rid and rid not in seen:
                    queue.append(rid)
        else:
            leaves.append(leaf_info(node))
    return {"leaves": leaves, "errors": errors, "visited": len(seen), "pending": len(queue)}
