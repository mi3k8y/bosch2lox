# Bosch2Lox

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-jan__hajek-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/jan_hajek)

A [LoxBerry](https://wiki.loxberry.de) plugin ([LoxWiki page](https://wiki.loxberry.de/plugins/bosch2lox/start)) that connects a
**Bosch heat pump** to a **Loxone Miniserver** through the heat pump's **IP module** - on the local network only,
no cloud and no Bosch account at runtime.

- switch the heat pump between **heating**, **cooling**, **permanent summer** and **automatic** from Loxone
- read temperatures, setpoints, compressor output and hot water state into Loxone
- start a **one-off hot water charge**
- get **fault and maintenance notifications** from the heat pump in Loxone
- read or write any other value the module exposes

The plugin speaks the local protocol used by the Bosch IP-Modul and its siblings (Buderus KM200 / KM100 / KM50,
"IP inside", Junkers MB LAN 2). Czech guide: [docs/NAVOD_cs.md](docs/NAVOD_cs.md).

> This is an independent community project. It is not affiliated with, endorsed by or supported by
> Robert Bosch GmbH or Bosch Thermotechnik. "Bosch", "Buderus" and "Junkers" are trademarks of their owners and are
> used here only to say which devices the plugin works with.

![Status and setup guide](docs/img/status.png)

## Contents

- [Compatibility](#compatibility)
- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Setup](#setup)
- [Modes](#modes)
- [Status values](#status-values)
- [Faults](#faults)
- [Loxone](#loxone)
- [HTTP API](#http-api)
- [Useful data points](#useful-data-points)
- [Troubleshooting](#troubleshooting)
- [Security](#security)
- [Limitations](#limitations)
- [Development](#development)
- [Credits](#credits)

## Compatibility

| Device | Status |
|---|---|
| Bosch Compress 7000i AW with Bosch IP-Modul, firmware 04.08.02, system type `NSC_ICOM_GATEWAY`, bus EMS2 | tested: connection, device scan, status values, writing the mode switch |
| Other Bosch / Buderus / Junkers appliances with an IP module of the same family (KM200, KM100, KM50, IP inside, MB LAN 2) | should work - same protocol - but untested. Reports are welcome. |
| Newer cloud-only modules (e.g. MX300 / MX400, K30 / K40) | not supported - they have no local API |

What a particular installation offers depends on the controller and firmware. The plugin therefore hard-codes
nothing: it scans the device and lets you pick, or pre-fills the settings for you.

## How it works

The IP module serves a small REST-like tree on plain HTTP port 80 (`/system/...`, `/heatingCircuits/...`,
`/dhwCircuits/...`, `/heatSources/...`). Every JSON body is AES-256 (ECB) encrypted and base64 encoded. The key is
derived from two passwords:

- the **gateway password** printed on the module label (four groups of characters), and
- the **personal password** chosen when the module was first paired.

The plugin runs a small Python service on the LoxBerry. It polls the module (default every 60 s), keeps the
last values, and serves them to Loxone over a plain HTTP API (and optionally pushes changes over UDP). Commands
from Loxone are translated into encrypted writes to the module.

```
Loxone Miniserver  --HTTP GET-->  LoxBerry: Bosch2Lox service :8078  --encrypted HTTP-->  IP module :80  --EMS bus-->  heat pump
```

## Requirements

- LoxBerry 3.0 or newer (Python 3.9+)
- the IP module connected to the same LAN as the LoxBerry, with a fixed IP address (DHCP reservation)
- the gateway password from the module label

## Installation

1. LoxBerry -> **Plugin Management** -> install the ZIP from the
   [latest release](https://github.com/mi3k8y/bosch2lox/releases/latest) (or "Install from URL").
   The installer creates a Python virtual environment and installs `pycryptodome`.
2. Open the plugin. The **setup guide** at the top shows the four steps below and ticks them off.

Updates keep the configuration. The HTTP API listens on port **8078** (configurable).

## Setup

### 1. Connection

Enter the module's IP address, the gateway password from the label (dashes are removed automatically) and the
personal password, press **Save** and then **Test connection**.

The test tells you which of these cases you are in:

| Result | Meaning | What to do |
|---|---|---|
| Decryption OK, root paths answer 200 | everything works | continue with the scan |
| "Key works only with an EMPTY private password" | the module was paired only through a cloud app with a Bosch ID (e.g. HomeCom Easy). No personal password is stored in the module, so it blocks all data locally (HTTP 403). | enter a new personal password in the field that appears and press **Set in module**. The plugin writes it to the module and stores it. |
| "Response cannot be decrypted" | the gateway password or the personal password is wrong | check both; use the eye button to display what is stored |
| Not reachable | wrong IP address, module offline | check the network |

The personal password must be 8-32 letters or digits. Avoid special characters - several community reports say
the module handles them badly.

### 2. Device scan

**Start scan** walks the whole data tree (1-5 minutes) and lists every value the module exposes locally, with a
plain-language description, the current value, the unit and the allowed values or range. Writeable values are
green. The result can be filtered and downloaded as JSON (it contains no passwords).

![Device scan](docs/img/scan.png)

The descriptions (Czech) come from the value names and from community experience, not from manufacturer
documentation. Paths the module refuses locally (HTTP 403) are not listed.

### 3. Modes

Press **Suggest modes from scan**. The plugin looks for the heating/cooling switch
(`/heatingCircuits/hcN/suWiSwitchMode`) and pre-fills the modes. Review them and press **Save**.

![Modes](docs/img/modes.png)

### 4. Loxone

Follow the **Loxone** section of the plugin - see [Loxone](#loxone) below.

## Modes

A mode is a named set of writes that Loxone triggers with one command, plus a rule for recognising that the
mode is active.

| Mode | `mode_num` | Typical write (`suWiSwitchMode`) | Meaning |
|---|---|---|---|
| `heating` | 1 | `forced` | heat pump heats permanently |
| `cooling` | 2 | `cooling` | heat pump cools permanently |
| `summer` | 3 | `off` | heating and cooling off, hot water keeps running |
| `auto` | 4 (write only) | `automatic` | the heat pump changes between heating and summer by outdoor temperature |

- **Write** lines have the form `/path = value`. A mode may contain several lines (e.g. one per heating circuit).
- **Recognise** lines have the same form; all of them must match for the mode to be reported as active.
  The suggestion uses `/heatingCircuits/hcN/currentSuWiMode`, i.e. what the heat pump is really doing.
- `auto` has no recognition on purpose: in automatic operation `mode_num` shows the real operation (1, 2 or 3).
- If no mode matches, `mode_num` is 0.

The mode buttons in the web UI really switch the heat pump (after a confirmation).

## Status values

Besides the built-in fields, any number of data points can be polled. One line per value:

```
outdoor_temp = /system/sensors/temperatures/outdoor_t1
supply_temp  = /system/sensors/temperatures/supply_t1
dhw_charge   = /dhwCircuits/dhw1/charge
dhw_mode     = /dhwCircuits/dhw1/operationMode
dhw_charge_setpoint = /dhwCircuits/dhw1/singleChargeSetpoint
```

The id (a-z, 0-9, `_`) becomes the field name in the API and in Loxone. **Text values are converted to
numbers** for Loxone: the value's position in the device's list of allowed values, counted from 0
(e.g. `stop, start` -> 0, 1). The legend is shown in the Loxone section of the plugin.

Built-in fields:

| Field | Meaning |
|---|---|
| `online` | 1 = the module answers on the network |
| `auth` | 1 = the passwords are correct and data can be read |
| `mode_num` | 0 unknown, 1 heating, 2 cooling, 3 summer |
| `fault` | 0 OK, 1 maintenance request / notification, 2 fault |
| `fault_count` | number of active notifications |
| `fault_code` | numeric code of the first active notification (0 = none) |
| `fault_text` | text only (not in the Loxone input template): display code, numeric code and Czech title of the first notification, e.g. `A01-5246 Poplach Z1: ...`; `-` when there is none |

## Faults

Every poll the plugin reads `/system/healthStatus` and `/notifications`.

- `fault` = 2 when the health status is `error`, 1 when it is `maintenance` or when the notification list is
  not empty, otherwise 0.
- Every entry is decoded: display code (`dcd`, e.g. `A01`), numeric cause code (`ccd`, e.g. `5246`), a
  title (Czech, with the English original), a description, who can deal with it (user / installer) and a
  list of possible causes with the recommended action. The web UI shows all of it; the log gets one line.
- **Look up a code** in the Status section shows the same information for any code you type in.
- The code table covers 163 heat pump codes (5xxx range and a few controller codes). It comes from the
  community project bosch-thermostat-client and is **not official manufacturer documentation**; unknown
  codes are shown as numbers only. The heat pump's manual and your installer have the last word.

In Loxone, connect `fault` to a "Greater than 0" block and fill in its "message on" text to get a push
notification, and show `fault_code` in a status block.

### Fault text in Loxone

A Virtual HTTP Input can only read numbers, so the plugin can push the text itself:

1. In Loxone Config create a **Virtual Text Input** (e.g. "Heat pump fault text").
2. In the plugin's **Settings** switch on *Text poruchy do Loxone*, pick the Miniserver (from the LoxBerry
   Miniserver settings) and enter the UUID of the text input (or its name, if it has no spaces or slashes).
3. *Poslat zkusebni text* sends a test string.

The plugin then sends e.g. `A01-5246 Poplach Z1: ...` whenever the text changes (and every 30 minutes), and
`-` when the fault is gone. It uses the Miniserver address and login stored in LoxBerry; the login is read
at send time and is never logged or returned by the API.

## Loxone

The plugin contains a step-by-step wizard with two templates.

![Loxone wizard](docs/img/loxone.png)

### A) Commands - Virtual Output

1. Download `VO_Bosch2Lox.xml` from the plugin.
2. In Loxone Config select *Virtual Outputs* in the periphery tree, then *Predefined devices -> Import template*
   and choose the file. Insert the new predefined device.
3. The output has one command per configured mode and, if the device offers it, the one-off hot water charge:

| Command | URL |
|---|---|
| Heating | `/api/mode/heating` |
| Cooling | `/api/mode/cooling` |
| Permanent summer | `/api/mode/summer` |
| Automatic | `/api/mode/auto` |
| Hot water - one-off charge start / stop | `/api/set?path=/dhwCircuits/dhw1/charge&value=start` / `...=stop` |
| Hot water - mode Off / Komfort / Eco / Eco+ / own program | `/api/set?path=/dhwCircuits/dhw1/operationMode&value=low` (`Off`, `low` = Komfort, `high` = Eco, `eco` = Eco+, `ownprogram`) |
| Hot water - one-off charge temperature / duration (analog) | `/api/set?path=/dhwCircuits/dhw1/singleChargeSetpoint&value=<v>` / `.../chargeDuration&value=<v>` |
| Hot water - Komfort / Eco / Eco+ temperature (analog) | `/api/set?path=/dhwCircuits/dhw1/temperatureLevels/low&value=<v>` (`low` = Komfort, `high` = Eco, `eco` = Eco+) |

Hot water commands are added only when the scan shows the point as writeable (analog ones also need a min/max).
A digital command is sent on the rising edge of its input; an analog command (`<v>`) on every value change.
Writes are checked against the scan: numbers are clamped to the device's range and rounded to 0.5, unknown
text values and read-only points are refused with HTTP 400. Do not hold two mode commands on at the same time.

### B) Status - Virtual HTTP Input

1. Download `VI_Bosch2Lox.xml` and import it the same way under *Virtual Inputs*.
2. It polls `http://<loxberry>:8078/api/status` and creates one input per field with the command recognition
   `"<field>":\v`, e.g. `"mode_num":\v`.
3. Typical use: `mode_num` into a status block (1 = heating, 2 = cooling, 3 = summer), `auth` = 0 as "connection
   lost", `fault` > 0 as notification.

### C) Optional: UDP

If enabled in the settings, the plugin sends every changed numeric value as `<prefix>/<field>=<number>` to the
Miniserver. Recognition in a Virtual UDP Input: `bosch2lox/mode_num=\v`. The HTTP input is then not needed.

### Recommended logic in Loxone

- Send a mode command only when the requested mode differs from `mode_num`; this avoids commands after a
  Miniserver restart.
- Delay mode changes by a minute or two so the compressor is not switched back and forth.
- Block the cooling command when it is cold outside.

## HTTP API

Base URL `http://<loxberry>:8078`. All calls are GET unless noted. If an API key is set, add `?key=<key>`
(or `&key=`) to commands; status calls need no key.

| Endpoint | Purpose |
|---|---|
| `/api/status` | flat JSON with all fields, numbers only - for Loxone |
| `/api/status/<field>` | one value as plain text |
| `/api/details` | state, text values, legends, point errors, notifications (raw and decoded), mode readiness |
| `/api/errorcode/<code>` | meaning of a numeric fault code |
| `/api/miniservers` | Miniservers configured in LoxBerry (number, name, address - no credentials) |
| `/api/loxone_text/test` | send a test string to the configured Virtual Text Input |
| `/api/mode/<heating\|cooling\|summer\|auto>` | switch mode |
| `/api/get?path=/x/y` | read any data point (decrypted JSON from the module) |
| `/api/set?path=/x/y&value=v` | write any writeable data point; numbers are sent as numbers, everything else as text |
| `/api/test` | connection diagnostics |
| `/api/scan/start`, `/api/scan/stop`, `/api/scan`, `/api/scan/result` | device scan: control, progress, result |
| `/api/suggest` | mode and status point proposal from the last scan |
| `/api/commands` | ready-made extra commands found in the scan |
| `/api/loxone/vo.xml`, `/api/loxone/vi.xml` | Loxone Config templates |
| `/api/config` (GET / POST) | configuration without passwords / update |
| `/api/log?lines=200` | service log |

Example status:

```json
{"online":1,"auth":1,"mode":"heating","mode_num":1,"error":"","last_poll":1796340590,
 "fault":0,"fault_count":0,"fault_code":0,"fault_text":"-",
 "outdoor_temp":0.1,"supply_temp":42.0,"supply_setpoint":40.0,"dhw_temp":58.2,"dhw_charge":0}
```

Errors: 400 bad request / unknown mode, 403 wrong API key, 502 the module refused the request (the JSON contains
the module's HTTP status, e.g. 403 = path not available or value not allowed), 504 module not reachable.

## Useful data points

Seen on a Compress 7000i AW; other devices differ - use the scan.

| Path | Meaning | Writeable |
|---|---|---|
| `/heatingCircuits/hc1/suWiSwitchMode` | heating / cooling / summer / automatic switch (`forced`, `cooling`, `off`, `automatic`) | yes |
| `/heatingCircuits/hc1/currentSuWiMode` | what the heat pump is really doing (`forced`, `cooling`, `off`) | |
| `/system/sensors/temperatures/outdoor_t1` | outdoor temperature | |
| `/system/sensors/temperatures/supply_t1` | supply (flow) water temperature | |
| `/system/sensors/temperatures/supply_t1_setpoint` | requested supply temperature | |
| `/system/sensors/temperatures/return` | return water temperature | |
| `/system/sensors/temperatures/switch` | temperature at the low-loss header / buffer | |
| `/heatSources/actualModulation` | compressor output in % | |
| `/heatSources/numberOfStarts` | compressor starts | |
| `/heatingCircuits/hc1/roomtemperature` | measured room temperature | |
| `/heatingCircuits/hc1/currentRoomSetpoint` | active room setpoint | |
| `/heatingCircuits/hc1/temporaryRoomSetpoint` | temporary room setpoint until the next program point (-1 = inactive) | yes |
| `/heatingCircuits/hc1/operationMode` | `auto` (time program) / `manual` | yes |
| `/dhwCircuits/dhw1/actualTemp` | hot water temperature | |
| `/dhwCircuits/dhw1/currentSetpoint` | hot water setpoint | |
| `/dhwCircuits/dhw1/operationMode` | hot water mode (`Off`, `low`, `high`, `eco`, `ownprogram`) | yes |
| `/dhwCircuits/dhw1/charge` | one-off hot water charge (`start` / `stop`) | yes |
| `/dhwCircuits/dhw1/singleChargeSetpoint`, `chargeDuration` | temperature and duration of the one-off charge | yes |
| `/system/healthStatus` | `ok` / `maintenance` / `error` | |
| `/notifications` | list of active faults and notifications | |

Do not change `/gateway/instAccess` and `/gateway/instWriteAccess` (installer access).

**Energy:** `/heatSources/energyMonitoring/consumption` exists, but on the tested device it grows in step with
compressor output x nominal power and looks like a calculated estimate, not a measurement. The detailed energy
counters (`/heatSources/*/energyMonitoring/...`) are refused locally. Use a real electricity meter.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Only `/gateway/uuid` answers, everything else is HTTP 403 | no personal password in the module (cloud-only pairing) - use **Set in module** in the connection test |
| "wrong gateway or private password" | the response cannot be decrypted; check both passwords with the eye button. The gateway password is case sensitive. |
| Test worked, some paths in the scan are 403 | normal - the module does not expose every value locally |
| A write returns 502 with module status 403 / 400 | the value is not writeable, not in the allowed values, or outside the range shown in the scan |
| `mode_num` stays 0 | no mode has recognition rules, or the device reports a value none of them expects - check **Modes** |
| Mode command accepted but nothing changes | the heat pump may delay the change (start / stop timers); check `currentSuWiMode` after a few minutes |
| A text value arrives in Loxone as 0 | plugin older than 0.3.0, or the value is not in the device's list of allowed values |
| Service not running | *Restart service* in the plugin; see the log at the bottom of the page |

## Security

- Both passwords are stored only on the LoxBerry in `config/plugins/bosch2lox/config.json` (mode 600). They are
  never written to the log and never returned by the HTTP API on the network; the web UI can display them only
  through the LoxBerry admin login.
- The HTTP API on port 8078 is unauthenticated by default, like most Loxone integrations. Anyone on your LAN can
  switch the heat pump. Set an **API key** in the settings if that matters to you.
- The module itself uses plain HTTP with a static key. Keep it in a trusted network segment.

## Limitations

- Switching to cooling, summer and automatic, the one-off hot water charge and fault reporting were verified
  against an emulated module only. On the real Compress 7000i AW the write path was verified with the mode that
  was already active. Field reports are welcome.
- The format of fault entries in `/notifications` was confirmed on a real Compress 7000i AW (A01 / 5246).
  The meanings of the codes come from a community table, see [Faults](#faults).
- The web UI and the data point descriptions are in Czech.
- One heat pump (one IP module) per plugin instance.

## Development

```
pip install -r bin/requirements.txt
python3 tests/test_bosch2lox.py      # end-to-end test against an emulated gateway
./build.sh                           # -> bosch2lox_v<version>.zip
```

Source files (`.py`, `.sh`, `.cfg`) are kept pure ASCII for LoxBerry; non-ASCII texts live in
`descriptions.json` (escaped) and in the PHP page. A GitHub release tagged `vX.Y.Z` builds and attaches the ZIP.

Layout: `bin/bosch2lox/km200.py` (protocol), `service.py` (polling, API), `faults.py` (fault decoding),
`lbms.py` (text push to the Miniserver), `loxone.py` (templates), `descriptions.json` (data point meanings),
`errorcodes.json` + `errorcodes_cs.json` (fault codes), `webfrontend/htmlauth/` (web UI).

## Credits

The local protocol was worked out by the home automation community long before this plugin. Thanks to the authors
of the FHEM KM200 module, the ioBroker km200 and ems-esp adapters, the openHAB KM200 binding and the
bosch-thermostat-client library for Home Assistant, whose public work documents how these gateways talk.

The fault code table (`bin/bosch2lox/errorcodes.json`) is taken from bosch-thermostat-client by Pawel Szafer,
licensed under the Apache License 2.0 - see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

MIT - see [LICENSE](LICENSE). Third-party data: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
