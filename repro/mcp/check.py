#!/usr/bin/env python3
"""Compare the result of run.py with expect.py.

    python repro/mcp/check.py OUT.json

Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import json
import sys
from pathlib import Path

from expect import FAKE, expected

got = json.loads(Path(sys.argv[1]).read_text())
want = expected(got["version"], got["setup"])
seen = {name: r["end"] for name, r in got["tools"].items()}
bad = [f"{name}: expected {want.get(name)}, got {seen.get(name)}" for name in want.keys() | seen.keys() if want.get(name) != seen.get(name)]
if got["fake"] != FAKE:
    bad.append(f"the fake server answers {got['fake']}")
v1 = sorted({q.rsplit(" ", 1)[0] for r in got["tools"].values() for q in r["requests"] if "/wiki/rest/api/" in q})
counts = {}
for end in seen.values():
    counts[end] = counts.get(end, 0) + 1
print(got["package"], got["version"], got["setup"], len(seen), "calls:", counts)
print("v1 calls:", "; ".join(v1))
print("\n".join(bad) or "as expected")
sys.exit(bool(bad))
