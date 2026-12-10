#!/bin/bash
P="${3:-bosch2lox}"; LBHOMEDIR="${5:-$LBHOMEDIR}"
B="/tmp/${P}_upgrade"
if [ -f "$B/config.json" ]; then
  cp -a "$B/config.json" "$LBHOMEDIR/config/plugins/$P/config.json"
  if [ -d "$B/data" ]; then
    # keep the saved device scan (write checks and ready-made Loxone commands depend on it)
    mkdir -p "$LBHOMEDIR/config/plugins/$P/data"
    cp -a "$B/data/." "$LBHOMEDIR/config/plugins/$P/data/"
  fi
  rm -rf "$B"
  echo "<OK> Configuration restored"
fi
"$LBHOMEDIR/bin/plugins/$P/bosch2lox_ctl.sh" restart
exit 0
