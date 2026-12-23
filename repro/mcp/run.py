#!/usr/bin/env python3
"""Make 16 calls to 15 Confluence tools of the published mcp-atlassian package against a fake Confluence Cloud, and write down how each ends.

    python repro/mcp/run.py SETUP OUT.json      SETUP: plain, or filter (with CONFLUENCE_SPACES_FILTER=DOC)

The tools are called as an MCP client calls them: with fastmcp's client, on the server object that the package starts.
The settings are the ones for an API token: site address, user name, token. No request leaves this process: we replace the
function of the requests library that sends. The fake follows the same rule as repro/py/run.py, with the same paths.json:
- a v1 path that is in Atlassian's v1 API description: 200; any other v1 path: 410 with the text that people report
- a v2 path that is in Atlassian's v2 API description: 200; any other v2 path: 404
A path that is missing from the description is not proof that every real site answers 410 for it today.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import asyncio
import json
import logging
import os
import re
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests

setup, out = sys.argv[1:]
for name in [n for n in os.environ if n.startswith(("CONFLUENCE_", "JIRA_", "ATLASSIAN_"))]:
    del os.environ[name]
os.environ |= {"CONFLUENCE_URL": "https://example.atlassian.net/wiki", "CONFLUENCE_USERNAME": "you@example.com", "CONFLUENCE_API_TOKEN": "made-up"}
if setup == "filter":
    os.environ["CONFLUENCE_SPACES_FILTER"] = "DOC"

GONE = "com.atlassian.confluence.api.service.exceptions.pagesmodes.GoneException: This deprecated endpoint has been removed."
SPEC = json.loads((Path(__file__).parent.parent / "py/paths.json").read_text())
WHEN = "2026-12-01T10:00:00.000Z"
BODY = {"storage": {"value": "<p>Hello from the page</p>", "representation": "storage"}}
VERSION = {"number": 7, "message": "", "createdAt": WHEN, "authorId": "a1"}
LINKS = {"webui": "/spaces/DOC/pages/101/Title", "download": "/download/n.txt"}
SPACE = {"id": "5", "key": "DOC", "name": "Documents", "type": "global", "status": "current", "homepageId": "100", "_links": {}}
PAGE = {"id": "101", "type": "page", "status": "current", "title": "Title", "spaceId": "5", "parentId": "100", "parentType": "page", "authorId": "a1", "createdAt": WHEN,
        "version": VERSION, "body": BODY, "_links": LINKS}
COMMENT = {"id": "301", "status": "current", "title": "Re: Title", "pageId": "101", "version": VERSION, "body": BODY, "_links": {}}
FILE = {"id": "att201", "status": "current", "title": "n.txt", "pageId": "101", "mediaType": "text/plain", "fileSize": 5, "version": VERSION, "_links": LINKS, "downloadLink": "/download/n.txt"}
FILE_V1 = {**FILE, "type": "attachment", "extensions": {"mediaType": "text/plain", "fileSize": 5}}
LABEL = {"id": "401", "name": "team", "prefix": "global", "label": "team"}
HIT = {"content": {"id": "101", "type": "page", "status": "current", "title": "Title", "space": {"id": 5, "key": "DOC", "name": "Documents"}, "_links": LINKS}, "title": "Title", "excerpt": "Hello", "url": LINKS["webui"], "lastModified": WHEN,
       "resultGlobalContainer": {"title": "Documents", "displayUrl": "/spaces/DOC"}}


def table(name):
    rows = []
    for path, methods in SPEC[name]["paths"].items():
        pattern = "".join("[^/]+" if part.startswith("{") else re.escape(part) for part in re.split(r"(\{[^}]+\})", path))
        rows.append((re.compile(pattern + "/?"), path.count("{"), set(methods)))
    return sorted(rows, key=lambda r: r[1])      # a path without a gap wins: /content/search is not /content/{id}


TABLES = {name: table(name) for name in SPEC}
log = []


def answer(method, url, query):
    path = urlparse(url).path
    name = "v2" if "/api/v2/" in path else "v1"
    if not any(method in methods and pattern.fullmatch(path) for pattern, _, methods in TABLES[name]):
        if name == "v2":
            return 404, {"errors": [{"status": 404, "title": "fake server: not in the v2 description"}]}
        return 410, {"statusCode": 410, "data": {"authorized": True, "valid": True, "errors": [], "successful": True}, "message": GONE}
    if method == "DELETE":
        return 204, None
    end = path.rstrip("/").split("/wiki/")[1]
    many = lambda *items: {"results": list(items), "start": 0, "limit": 25, "size": len(items), "totalSize": len(items), "_links": {"base": "https://example.atlassian.net/wiki"}}      # noqa: E731
    if name == "v1":
        if end.endswith("/child/attachment"):
            return 200, many(FILE_V1)
        if end.endswith("/label"):
            return 200, many(LABEL)
        if end.endswith("search"):
            return 200, many(HIT)
        if end.endswith("user/current"):
            return 200, {"type": "known", "accountId": "a1", "displayName": "A. User", "email": "you@example.com"}
        return 200, {"pageId": "101"} if "/move/" in end else {}
    last = end.split("/")[-1]
    if end.startswith("api/v2/spaces") and last != "pages":
        return 200, many(SPACE) if last == "spaces" else SPACE
    if last in ("footer-comments", "inline-comments"):
        return 200, COMMENT if method == "POST" else many(COMMENT) if "/pages/" in end else many()
    if "/footer-comments/" in end or "/inline-comments/" in end:
        return 200, many() if last == "children" else COMMENT
    lists = {"labels": LABEL, "attachments": FILE, "versions": VERSION, "ancestors": {"id": "100", "type": "page"}, "direct-children": {**PAGE, "id": "102", "title": "Child"}, "children": {**PAGE, "id": "102", "title": "Child"}}
    if last in lists:
        return 200, many(lists[last])
    if last == "properties":
        return 200, many() if method == "GET" else {"id": "1", "key": "k", "value": "v", "version": {"number": 1}}
    if last == "pages" and method == "GET":
        return 200, many({**PAGE, "title": query.get("title", ["Title"])[0]})
    number = 8 if method == "PUT" else int(query.get("version", [7])[0])
    return 200, {**PAGE, "version": {**VERSION, "number": number}}


def send(self, request, **_):
    parts = urlparse(request.url)
    if parts.hostname != "example.atlassian.net":
        raise AssertionError(f"a request to {parts.hostname}")
    status, data = answer(request.method, request.url, parse_qs(parts.query))
    r = requests.Response()
    r.request, r.url, r.status_code, r._content = request, request.url, status, b"" if data is None else json.dumps(data).encode()
    r.headers["Content-Type"] = "application/json"
    log.append(f"{request.method} {parts.path} {status}")
    return r


requests.Session.send = send
from fastmcp import Client  # noqa: E402
from mcp_atlassian.servers import main_mcp  # noqa: E402

os.chdir(tempfile.mkdtemp())      # upload_attachment takes files from the working folder
Path("n.txt").write_text("hello")
CALLS = [
    ("get_page", {"page_id": "101"}),
    ("get_page, by title", {"title": "Title", "space_key": "DOC"}),
    ("get_page_children", {"parent_id": "101"}),
    ("get_space_page_tree", {"space_key": "DOC"}),
    ("get_page_history", {"page_id": "101", "version": 6}),
    ("create_page", {"space_key": "DOC", "title": "New", "content": "Hello"}),
    ("update_page", {"page_id": "101", "title": "Title", "content": "Hello again"}),
    ("delete_page", {"page_id": "101"}),
    ("get_comments", {"page_id": "101"}),
    ("add_comment", {"page_id": "101", "body": "Hello"}),
    ("get_labels", {"page_id": "101"}),
    ("add_label", {"page_id": "101", "name": "team"}),
    ("get_attachments", {"content_id": "101"}),
    ("upload_attachment", {"content_id": "101", "file_path": "n.txt"}),
    ("search", {"query": "type=page"}),
    ("move_page", {"page_id": "101", "target_parent_id": "102"}),
]


async def end(client, name, args):
    """works (no error, no 410), gone (the tool reports an error after a 410), gone-hidden (a 410, but no error reported), or other."""
    log.clear()
    result = await client.call_tool("confluence_" + name.split(",")[0], args, raise_on_error=False)
    text = " ".join(c.text for c in result.content if hasattr(c, "text"))
    try:
        data = json.loads(text)
    except ValueError:
        data = {}
    failed = result.is_error or isinstance(data, dict) and (bool(data.get("error")) or data.get("success") is False)
    gone = any(line.endswith(" 410") for line in log)
    bad = any(line.endswith(" 404") for line in log)
    how = ("gone" if failed else "gone-hidden") if gone else "other" if failed or bad or not log else "works"
    return {"end": how, "answer": re.sub(r"\s+", " ", text)[:300], "requests": log[:]}


async def main():
    async with Client(main_mcp) as client:
        start = log[:]
        tools = {name: await end(client, name, args) for name, args in CALLS}
    probe = {f"{m} {p}": answer(m, "https://example.atlassian.net/wiki" + p, {})[0] for m, p in (
        ("GET", "/rest/api/content/101"), ("GET", "/rest/api/space/DOC"), ("GET", "/rest/api/content/101/label"), ("POST", "/rest/api/content/101/label"),
        ("GET", "/rest/api/search"), ("GET", "/api/v2/pages/101"), ("GET", "/api/v2/no-such-path"))}      # the fake can say yes and no
    result = {"package": "mcp-atlassian", "version": version("mcp-atlassian"), "setup": setup, "fake": probe, "start": start, "tools": tools}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    print("start:", "; ".join(start))
    for name, r in tools.items():
        print(f"{name:22} {r['end']:12} {'; '.join(r['requests'])}\n{'':22} -> {r['answer'][:220]}")


logging.disable(logging.CRITICAL)
asyncio.run(main())
