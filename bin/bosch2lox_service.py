#!/usr/bin/env python3
"""Entry point: bosch2lox_service.py --config <file> [--log <file>] [--port N]"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bosch2lox.service import run  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="LoxBerry Bosch2Lox service")
    ap.add_argument("--config", required=True)
    ap.add_argument("--log", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--data", default=None)
    a = ap.parse_args()
    run(a.config, a.log, a.port, a.data)
