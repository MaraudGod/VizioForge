#!/usr/bin/env python3
"""Example SDK usage: read only a compatibility report from your own TV."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge_sdk import TvClient

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tv", help="Your own TV's private IPv4 address")
    p.add_argument("--port", type=int, choices=[7345, 9000], default=7345)
    args = p.parse_args()
    print(json.dumps(TvClient(args.tv, args.port).report(), indent=2))

if __name__ == "__main__":
    main()
