# Changelog

## 0.4.3 - 2026-12-10
- Upgrade keeps the saved device scan: it is stored in the plugin data folder (`data/plugins/bosch2lox`),
  which LoxBerry replaces on upgrade, so pre/postupgrade now back it up and restore it there
  (0.4.2 restored the wrong folder).
- The package data folder holds a README instead of a hidden placeholder file.
- Hot water mode names fixed to match the HPC 400 display: `low` = Komfort, `high` = Eco, `eco` = Eco+
  (0.4.1 had Komfort and Eco swapped).

## 0.4.2 - 2026-12-10
- Upgrade keeps the saved device scan (`data/scan.json`): before, every update emptied it, so the ready-made
  hot water commands and the write checks of `/api/set` were missing until a new scan was run.

## 0.4.1 - 2026-12-10
- Hot water control from Loxone: Virtual Output commands for the hot water mode (Off / Komfort / Eco / Eco+ /
  own program, names as on the HPC 400 display) and analog commands (`<v>`) for the one-off charge temperature
  and duration and for the Komfort / Eco / Eco+ temperatures. Commands are generated from the device scan.
- New suggested status points `dhw_mode`, `dhw_charge_setpoint`, `dhw_charge_duration` and `dhw_level_high` /
  `dhw_level_low` / `dhw_level_eco`.
- `/api/set` checks writes against the scan: numbers are clamped to the device range and rounded to 0.5,
  unknown text values and read-only points are refused (HTTP 400).
- Loxone guide in the web UI: hot water section, analog commands marked with their range.

## 0.4.0 - 2026-12-04
- Fault decoding: every notification is shown with its display code, numeric cause code, a Czech title, the
  English original, description, responsibility level and the list of possible causes with actions
  (163 heat pump codes; table from bosch-thermostat-client, Apache License 2.0).
- New status field `fault_text` (e.g. `A01-5246 Poplach Z1: ...`, `-` when there is no fault) and code lookup
  in the web UI and at `/api/errorcode/<code>`.
- Optional push of the fault text to a Loxone Virtual Text Input, using the Miniserver login stored in
  LoxBerry (never logged, never returned by the API). New endpoints `/api/miniservers` and
  `/api/loxone_text/test`.
- The log shows decoded fault lines instead of raw JSON.

## 0.3.1 - 2026-12-04
- First public release on GitHub.
- Documentation: full README, Czech guide (docs/NAVOD_cs.md), screenshots.
- Scan table layout: paths no longer wrap in the middle of a word.

## 0.3.0 - 2026-12-04
- Fault reporting: `/system/healthStatus` and `/notifications` are polled and exposed as `fault`
  (0 ok, 1 maintenance, 2 error), `fault_count` and `fault_code`; details are shown in the web UI and logged.
- Text data points (e.g. hot water charge `stop`/`start`) are exposed to Loxone as their index in
  `allowedValues`; the legend is shown in the Loxone section.
- Loxone output template contains ready-made commands for the one-off hot water charge when the device offers it.
- More suggested status points (supply setpoint, hot water setpoint, hot water charge).

## 0.2.0 - 2026-12-04
- Setup guide at the top of the web UI (connection -> scan -> modes -> Loxone) with progress ticks.
- Device scan shows a plain-language meaning for every known data point (descriptions.json).
- "Suggest modes from scan": fills heating / cooling / summer / automatic from the detected
  suWiSwitchMode switch and proposes useful status points. Nothing is saved until confirmed.
- New mode "auto" (automatic summer/winter changeover), number 4.
- Loxone wizard: step-by-step import of the Virtual Output and Virtual HTTP Input templates, with a table
  of every command and input and what it means. Templates contain only configured modes and use readable titles.
- Mode buttons in the web UI ask for confirmation before switching the heat pump.

## 0.1.2 - 2026-12-03
- New plugin icon (red).

## 0.1.1 - 2026-12-03
- Show/hide toggle for both passwords (stored values are fetched only through the LoxBerry web UI, never over the LAN API).
- Set the personal password directly in the gateway (PUT /gateway/userpassword) when it was paired only through the cloud.
- Fix: secrets and userpassword endpoints are restricted to localhost.

## 0.1.0 - 2026-12-03
- First release: local KM200 protocol (AES-256-ECB), connection test with diagnosis of cloud-only pairing,
  device scan, configurable heating / cooling / summer modes, status points, HTTP API, optional UDP push,
  Loxone Config templates.
