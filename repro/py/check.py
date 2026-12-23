#!/usr/bin/env python3
"""Compare the result of run.py with expect.json, which was committed before the first run.

    python repro/py/check.py OUT.json

Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import json
import sys
from pathlib import Path

CONTROLS = {"v1 path in the description": "works", "v1 path not in the description": "gone", "v2 path in the description": "works",
            "v2 path not in the description": "other", "v2 path with a space key as id": "refused",
            "v2 path with a value that is not listed": "refused"}

got = json.loads(Path(sys.argv[1]).read_text())
expect = json.loads(Path(__file__).with_name("expect.json").read_text())["setups"][f"{got['version']} {got['setup']}"]
want = {"controls": CONTROLS, "methods": {name: how for how, names in expect["methods"].items() for name in names}}
if "replacements" in got:
    want["replacements"] = dict.fromkeys(got["replacements"], "works")
bad = []
for part, rows in want.items():
    seen = {name: r["end"] for name, r in got[part].items()}
    bad += [f"{part}: {name}: expected {rows.get(name)}, got {seen.get(name)}" for name in rows.keys() | seen.keys() if rows.get(name) != seen.get(name)]
counts = {}
for r in got["methods"].values():
    counts[r["end"]] = counts.get(r["end"], 0) + 1
print(got["version"], got["setup"], len(got["methods"]), "methods:", counts)
print("\n".join(bad) or "as expected")
sys.exit(bool(bad))
