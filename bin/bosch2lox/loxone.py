"""Loxone Config import templates (Virtual Output / Virtual HTTP Input)."""
from xml.sax.saxutils import quoteattr

MODE_TITLES = {  # ASCII-only source: diacritics as escapes
    "heating": "Re\u017eim vyt\u00e1p\u011bn\u00ed",
    "cooling": "Re\u017eim chlazen\u00ed",
    "summer": "Re\u017eim trval\u00e9 l\u00e9to",
    "auto": "Re\u017eim automaticky",
}
DEVICE = "Bosch tepeln\u00e9 \u010derpadlo"

BASE_FIELDS = (
    ("online", "Online"),
    ("auth", "Spojen\u00ed OK"),
    ("mode_num", "Re\u017eim (1 vyt\u00e1p\u011bn\u00ed, 2 chlazen\u00ed, 3 l\u00e9to, 0 nezn\u00e1m\u00fd)"),
    ("fault", "Porucha (0 ok, 1 \u00fadr\u017eba, 2 porucha)"),
    ("fault_code", "K\u00f3d poruchy"),
)


def virtual_output(modes, base_url, api_key="", extras=None):
    key = ("?key=%s" % api_key) if api_key else ""
    out = '<?xml version="1.0" encoding="utf-8"?>\n'
    out += ('<VirtualOut Title=%s Comment="Bosch2Lox (LoxBerry)" Address=%s '
            'CmdInit="" CloseAfterSend="true" CmdSep="">\n' % (quoteattr(DEVICE), quoteattr(base_url)))
    ready = {k: m for k, m in modes.items() if m.get("writes")} or modes  # only modes that can be switched
    for name, m in sorted(ready.items(), key=lambda kv: kv[1].get("num", 0)):
        title = "Bosch T\u010c / %s" % (MODE_TITLES.get(name) or m.get("label") or name)
        out += ('\t<VirtualOutCmd Title=%s Comment="" CmdOnMethod="GET" CmdOn=%s CmdOnHTTP="" CmdOnPost="" '
                'CmdOffMethod="GET" CmdOff="" CmdOffHTTP="" CmdOffPost="" Analog="false" Repeat="0" '
                'RepeatRate="0"/>\n' % (quoteattr(title), quoteattr("/api/mode/%s%s" % (name, key))))
    for cmd in extras or []:
        url = cmd["url"] + (("&key=%s" % api_key) if api_key else "")
        out += ('\t<VirtualOutCmd Title=%s Comment="" CmdOnMethod="GET" CmdOn=%s CmdOnHTTP="" CmdOnPost="" '
                'CmdOffMethod="GET" CmdOff="" CmdOffHTTP="" CmdOffPost="" Analog="%s" Repeat="0" '
                'RepeatRate="0"/>\n' % (quoteattr("Bosch T\u010c / %s" % cmd["title"]), quoteattr(url),
                                         "true" if cmd.get("analog") else "false"))
    out += "</VirtualOut>\n"
    return out


def virtual_http_input(points, base_url, poll=60, labels=None):
    out = '<?xml version="1.0" encoding="utf-8"?>\n'
    out += ('<VirtualInHttp Title=%s Comment="Bosch2Lox (LoxBerry)" '
            'Address=%s PollingTime="%d">\n' % (quoteattr(DEVICE + " - stav"), quoteattr("%s/api/status" % base_url),
                                                max(10, int(poll))))
    labels = labels or {}
    fields = list(BASE_FIELDS) + [(p["id"], labels.get(p["id"]) or p["id"]) for p in points]
    for field, title in fields:
        out += ('\t<VirtualInHttpCmd Title=%s Comment="" Check=%s Signed="true" Analog="true" '
                'SourceValLow="0" DestValLow="0" SourceValHigh="100" DestValHigh="100" DefVal="0" '
                'MinVal="-2147483648" MaxVal="2147483647"/>\n'
                % (quoteattr("Bosch T\u010c / %s" % title), quoteattr('"%s":\\v' % field)))
    out += "</VirtualInHttp>\n"
    return out
