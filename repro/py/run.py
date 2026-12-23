#!/usr/bin/env python3
"""Call 27 common methods of atlassian-python-api against a fake Confluence Cloud, and write down how each call ends.

    python repro/py/run.py SETUP OUT.json      SETUP: cloud (cloud=True, what most scripts use) or v2 (api_version=2)

No request leaves this process: we replace the function of the requests library that sends. The fake answers like this:
- a v1 path that is in Atlassian's v1 API description (paths.json): status 200
- any other v1 path: status 410 with the text that people report from real sites
- a v2 path that is in Atlassian's v2 API description: status 200; any other v2 path: status 404
- a v2 call with letters where the description wants a whole number, with a value that is not in the description's list
  for a parameter, or for a new page with a space id that is not a number: status 400. That is our rule, made from the
  description. A real site can answer something else.
A path that is missing from the description is not proof that every real site answers 410 for it today.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import inspect
import json
import logging
import re
import sys
import warnings
from importlib.metadata import version
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests

logging.disable(logging.CRITICAL)
warnings.simplefilter("ignore")
GONE = "com.atlassian.confluence.api.service.exceptions.pagesmodes.GoneException: This deprecated endpoint has been removed."
SPEC = json.loads(Path(__file__).with_name("paths.json").read_text())
ITEM = {"id": "1", "key": "K", "title": "T", "spaceId": "1", "status": "current", "version": {"number": 1},
        "body": {"storage": {"value": "x", "representation": "storage"}}, "_links": {}}


def table(name):
    rows = []
    for path, methods in SPEC[name]["paths"].items():
        names = re.findall(r"\{([^}]+)\}", path)
        pattern = "".join("([^/]+)" if part.startswith("{") else re.escape(part) for part in re.split(r"(\{[^}]+\})", path))
        rows.append((re.compile(pattern + "/?"), names, methods))
    # a path without a gap wins over one with a gap: /content/search is not /content/{id}
    return sorted(rows, key=lambda r: len(r[1]))


TABLES = {name: table(name) for name in SPEC}
log = []


def answer(method, url, body):
    parts = urlparse(url)
    name = "v2" if "/api/v2/" in parts.path else "v1"
    hits = [(m, names, methods[method]) for pattern, names, methods in TABLES[name]
            if method in methods and (m := pattern.fullmatch(parts.path))]
    if not hits and name == "v2":
        return 404, {"errors": [{"status": 404, "title": "fake server: not in the v2 description"}]}
    if not hits:
        return 410, {"statusCode": 410, "data": {"authorized": True, "valid": True, "errors": [], "successful": True}, "message": GONE}
    if name == "v2":
        m, names, whole = hits[0]
        given = dict(zip(names, m.groups()))
        wrong = [f"{k}={given[k]}" for k in whole.get("path", []) if not given[k].isdigit()]
        wrong += [f"{k}={v}" for k, vs in parse_qs(parts.query).items() if k in whole.get("query", []) for v in vs if not v.isdigit()]
        wrong += [f"{k}={v}" for k, vs in parse_qs(parts.query).items() if k in whole.get("values", {}) for v in vs if v not in whole["values"][k]]
        if method == "POST" and parts.path.rstrip("/").endswith("/api/v2/pages"):
            space = str(json.loads(body)["spaceId"])
            wrong += [] if space.isdigit() else [f"spaceId={space}"]
        if wrong:
            return 400, {"errors": [{"status": 400, "title": "fake server: not as described: " + ", ".join(wrong)}]}
    return 200, {"results": [ITEM], "size": 1, "limit": 25, "start": 0, **ITEM}


def send(self, request, **_):
    status, data = answer(request.method, request.url, request.body)
    r = requests.Response()
    r.request, r.url, r.status_code, r._content = request, request.url, status, json.dumps(data).encode()
    r.headers["Content-Type"] = "application/json"
    log.append(f"{request.method} {urlparse(request.url).path} {status}")
    return r


requests.Session.send = send
import atlassian  # noqa: E402

CALLS = [      # the call as scripts for v1 write it: the space is a key ("K"), the page is an id ("1")
    ("get_page_by_id", ("1",), {}),
    ("get_page_by_title", ("K", "T"), {}),
    ("get_page_id", ("K", "T"), {}),
    ("page_exists", ("K", "T"), {}),
    ("create_page", ("K", "T", "b"), {}),
    ("update_page", ("1", "T", "b"), {}),
    ("update_or_create", ("1", "T", "b"), {}),
    ("append_page", ("1", "T", "b"), {}),
    ("remove_page", ("1",), {}),
    ("get_page_child_by_type", ("1",), {}),
    ("get_child_pages", ("1",), {}),
    ("get_all_pages_from_space", ("K",), {}),
    ("get_all_spaces", (), {}),
    ("get_space", ("K",), {}),
    ("get_attachments_from_content", ("1",), {}),
    ("get_page_labels", ("1",), {}),
    ("set_page_label", ("1", "l"), {}),
    ("get_page_comments", ("1",), {}),
    ("add_comment", ("1", "t"), {}),
    ("get_page_properties", ("1",), {}),
    ("get_page_ancestors", ("1",), {}),
    ("get_page_space", ("1",), {}),
    ("cql", ("type=page",), {}),
    ("attach_content", (b"x", "n.txt", "text/plain"), {"page_id": "1"}),
    ("history", ("1",), {}),
    ("get_draft_page_by_id", ("1",), {}),
    ("get_all_pages_by_label", ("l",), {}),
]


def end(call):
    """How one call ends, with the requests that it made.

    works, gone (410, and it raises an error), gone-hidden (410, but no error), refused (our 400), no-method, or other."""
    log.clear()
    try:
        value = call()
        if inspect.isgenerator(value):
            value = list(value)
    except Exception as e:      # noqa: BLE001 - each way to fail is a result here
        text = re.sub(r"\s+", " ", str(e))[:160]
        if isinstance(e, AttributeError) and not log and "has no attribute" in text:
            return {"end": "no-method", "error": text, "requests": []}
        last = log[-1].rsplit(" ", 1)[1] if log else ""      # the status that stopped the call; the text of the error can hide it
        return {"end": {"410": "gone", "400": "refused"}.get(last, "other"), "error": f"{type(e).__name__}: {text}", "requests": log[:]}
    if any(line.endswith(" 410") for line in log):
        return {"end": "gone-hidden", "returned": str(value)[:80], "requests": log[:]}
    return {"end": "works", "requests": log[:]}


def replacements(c):
    """For api_version=2: what we would write instead of the methods that are missing or that want an id now, not a key."""
    def update_or_create():
        page_id = c.get_page_id("K", "T")
        if page_id:
            return c.update_page(page_id, "T", "b")
        return c.create_page(space_id=c.get_space_by_key("K")["id"], title="T", body="b")

    def append_page():
        page = c.get_page_by_id("1", body_format="storage")
        return c.update_page("1", page["title"], page["body"]["storage"]["value"] + "b")

    return {
        "page_exists": lambda: c.get_page_id("K", "T") is not None,
        "create_page": lambda: c.create_page(space_id=c.get_space_by_key("K")["id"], title="T", body="b"),
        "update_or_create": update_or_create,
        "append_page": append_page,
        "remove_page": lambda: c.delete_page("1"),
        "get_page_child_by_type": lambda: c.get_child_pages("1"),
        "get_all_pages_from_space": lambda: c.get_pages(space_id=c.get_space_by_key("K")["id"]),
        "get_space": lambda: c.get_space_by_key("K"),
        "get_attachments_from_content": lambda: c.get_page_attachments("1"),
        "set_page_label": lambda: c.add_page_label("1", "l"),
        "get_page_comments": lambda: (c.get_page_footer_comments("1"), c.get_page_inline_comments("1")),
        "add_comment": lambda: c.create_page_footer_comment("1", "t"),
        "attach_content": lambda: c.put("rest/api/content/1/child/attachment", headers={"X-Atlassian-Token": "no-check", "Accept": "application/json"},
                                        files={"file": ("n.txt", b"x", "text/plain")}),
        "history": lambda: c.get_page_versions("1"),
        "get_draft_page_by_id": lambda: c.get("api/v2/pages/1", params={"get-draft": "true"}),
        "get_all_pages_by_label": lambda: c.cql('type = page AND label = "l"'),
    }


def main():
    setup, out = sys.argv[1:]
    how = {"api_version": 2} if setup == "v2" else {"cloud": True}
    c = atlassian.Confluence(url="https://example.atlassian.net", username="u", password="p", **how)
    controls = {      # the fake must be able to say yes and no, or a table full of 410 would prove nothing
        "v1 path in the description": end(lambda: c.get("rest/api/search", params={"cql": "type=page"})),
        "v1 path not in the description": end(lambda: c.get("rest/api/content/1")),
        "v2 path in the description": end(lambda: c.get("api/v2/pages/1")),
        "v2 path not in the description": end(lambda: c.get("api/v2/no-such-path")),
        "v2 path with a space key as id": end(lambda: c.get("api/v2/spaces/K")),
        "v2 path with a value that is not listed": end(lambda: c.get("api/v2/pages", params={"body-format": "none"})),
    }
    methods = {name: end(lambda: getattr(c, name)(*args, **kwargs)) for name, args, kwargs in CALLS}
    result = {"package": "atlassian-python-api", "version": version("atlassian-python-api"), "setup": setup, "controls": controls, "methods": methods}
    if setup == "v2":
        result["replacements"] = {name: end(call) for name, call in replacements(c).items()}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    for part in ("controls", "methods", "replacements"):
        for name, r in result.get(part, {}).items():
            print(f"{part[:-1]:12} {name:34} {r['end']:12} {'; '.join(r['requests'])}  {r.get('error', r.get('returned', ''))}")


main()
