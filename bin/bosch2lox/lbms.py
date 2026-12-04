"""Send a text to a Loxone Miniserver virtual text input, using the Miniserver login stored in LoxBerry.

The credentials are read from LoxBerry's general.json at send time and never logged or returned.
"""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request


def general_path():
    home = os.environ.get("LBHOMEDIR") or "/opt/loxberry"
    return os.path.join(home, "config", "system", "general.json")


def _load():
    try:
        with open(general_path(), encoding="utf-8") as fh:
            return (json.load(fh).get("Miniserver") or {})
    except (OSError, ValueError):
        return {}


def miniservers():
    """Configured Miniservers without credentials."""
    return [{"no": str(no), "name": ms.get("Name", ""), "ip": ms.get("Ipaddress", "")}
            for no, ms in sorted(_load().items(), key=lambda kv: str(kv[0]))]


def send_text(ms_no, target, text, timeout=8):
    """GET /dev/sps/io/<target>/<text>. Returns (ok, message)."""
    ms = _load().get(str(ms_no))
    if not ms:
        return False, "Miniserver %s is not configured in LoxBerry" % ms_no
    if not target:
        return False, "no virtual text input configured"
    user = ms.get("Admin_raw") or urllib.parse.unquote(ms.get("Admin", ""))
    password = ms.get("Pass_raw") or urllib.parse.unquote(ms.get("Pass", ""))
    https = str(ms.get("Preferhttps", "0")) in ("1", "true", "True")
    port = ms.get("Porthttps" if https else "Port") or ("443" if https else "80")
    url = "%s://%s:%s/dev/sps/io/%s/%s" % ("https" if https else "http", ms.get("Ipaddress", ""), port,
                                           urllib.parse.quote(str(target), safe=""),
                                           urllib.parse.quote(str(text), safe=""))
    req = urllib.request.Request(url)
    token = base64.b64encode(("%s:%s" % (user, password)).encode("utf-8")).decode("ascii")
    req.add_header("Authorization", "Basic " + token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            body = res.read(300).decode("utf-8", "replace")
            ok = res.status == 200 and 'Code="200"' in body.replace("'", '"') or (res.status == 200 and "Code" not in body)
            return ok, "HTTP %s" % res.status if ok else "Miniserver answered: %s" % body[:120]
    except urllib.error.HTTPError as exc:
        return False, "HTTP %s from Miniserver (login or input name wrong?)" % exc.code
    except (urllib.error.URLError, OSError) as exc:
        return False, "Miniserver not reachable: %s" % getattr(exc, "reason", exc)
