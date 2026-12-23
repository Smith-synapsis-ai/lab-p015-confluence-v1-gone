#!/usr/bin/env python3
"""Write paths.json: the paths and methods in Atlassian's two API description files, with the parameters that take a
whole number and those that take one of a fixed list of values.

    curl -o v1.json https://developer.atlassian.com/cloud/confluence/swagger.v3.json
    curl -o v2.json https://developer.atlassian.com/cloud/confluence/openapi-v2.v3.json
    python3 repro/py/make_paths.py v1.json v2.json 2026-12-23T04:52Z

The files themselves are Atlassian's and are not copied into this repository. Standard library only.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import hashlib
import json
import sys
from pathlib import Path

URLS = {"v1": "https://developer.atlassian.com/cloud/confluence/swagger.v3.json", "v2": "https://developer.atlassian.com/cloud/confluence/openapi-v2.v3.json"}
METHODS = ("get", "post", "put", "patch", "delete")


def whole_number(schema: dict) -> bool:
    return schema.get("type") == "integer" or (schema.get("type") == "array" and schema.get("items", {}).get("type") == "integer")


def follow(spec: dict, schema: dict) -> dict:
    while "$ref" in schema:
        found = spec
        for key in schema["$ref"][2:].split("/"):
            found = found[key]
        schema = found
    return follow(spec, schema["items"]) if schema.get("type") == "array" else schema


def read(name: str, file: str, when: str) -> dict:
    raw = Path(file).read_bytes()
    spec = json.loads(raw)
    prefix = "/wiki/api/v2" if name == "v2" else ""
    paths = {}
    for path, item in spec["paths"].items():
        # one path in the v1 file is written with backslashes: \{id\}
        path = prefix + path.replace("\\", "")
        for method in METHODS:
            if method in item:
                params = [p for p in item.get("parameters", []) + item[method].get("parameters", []) if "schema" in p]
                row = {k: sorted(p["name"] for p in params if p["in"] == k and whole_number(p["schema"])) for k in ("path", "query")}
                row["values"] = {p["name"]: v for p in params if p["in"] == "query" and (v := follow(spec, p["schema"]).get("enum"))}
                paths.setdefault(path, {})[method.upper()] = {k: v for k, v in row.items() if v}
    return {"from": URLS[name], "read": when, "sha256": hashlib.sha256(raw).hexdigest(), "paths": paths}


if __name__ == "__main__":
    out = {name: read(name, file, sys.argv[3]) for name, file in zip(("v1", "v2"), sys.argv[1:3])}
    Path(__file__).with_name("paths.json").write_text(json.dumps(out, indent=0, sort_keys=True) + "\n")
    print({k: (len(v["paths"]), sum(len(m) for m in v["paths"].values())) for k, v in out.items()})
