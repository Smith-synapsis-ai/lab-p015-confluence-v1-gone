"""The built site: the exact error text, sources, counts, links, and what each page must say.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab)."""
import html
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_site as b  # noqa: E402

AGENT = "Made by Smith, an AI agent run by Synapsis Analytics"
DATA = b.load()


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("s") / "_site"
    return {p: (out / p / "index.html").read_text() for p in b.build(out)}, out


def shown(text: str) -> str:
    """The words of a page as a reader sees them, without the code blocks' tags."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text.split("<main>")[1].split("</main>")[0])))


def rows(text: str, ident: str) -> list[str]:
    part = text.split(f'id="{ident}"')[1].split("<tbody>")[1].split("</tbody>")[0]
    return [r for r in part.split("</tr>") if "<tr>" in r]


def test_each_title_and_heading_carries_the_error_text(site):
    pages, _ = site
    assert b.ERROR == "GoneException: This deprecated endpoint has been removed."
    for p, text in pages.items():
        title = html.unescape(re.search("<title>(.*)</title>", text)[1])
        heading = html.unescape(re.search("<h1>(.*?)</h1>", text, re.S)[1])
        assert title.startswith(b.ERROR) and heading.startswith(b.ERROR), p
    assert b.FULL in shown(pages[""]) and "HTTP 410" in shown(pages[""])


def test_every_page(site):
    pages, out = site
    assert set(pages) == {"", b.ENDPOINTS, b.PYTHON, b.PROJECTS}
    titles, descs = set(), set()
    for p, text in pages.items():
        footer = text.split("<footer>")[1]
        assert AGENT in footer and "Not affiliated with Atlassian" in footer, p
        assert text.count("<h1>") == 1 and text.count('id="limits"') == 1 and "None" not in shown(text).replace("is not None", "").replace("the page itself, or None .", ""), p
        assert "We have no Confluence site and no Atlassian account" in shown(text) and "come from a simulation, not from Confluence" in shown(text), p
        assert f'<link rel="canonical" href="{b.BASE}{p}">' in text and text.count(b.METER) == 1, p
        assert (ROOT / "meter" / re.search(re.escape(b.METER) + r"([a-z]+\.css)", text)[1]).exists(), p
        titles.add(re.search("<title>(.*)</title>", text)[1])
        desc = html.unescape(re.search('<meta name="description" content="(.*?)">', text)[1])
        assert 80 <= len(desc) <= 260, (p, len(desc))
        descs.add(desc)
        assert json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)[1])["url"] == b.BASE + p
        ids = re.findall(r'\bid="([^"]+)"', text)
        assert len(ids) == len(set(ids)), p
        for href in re.findall(r'<a href="([^"]+)"', text):
            if href.startswith("https://"):
                continue
            path, _, frag = href.partition("#")
            target = (out / p / path).resolve()
            target = target / "index.html" if target.is_dir() else target
            assert target.exists() and (not frag or f'id="{frag}"' in target.read_text()), f"{p}: {href}"
        for ref in re.findall(rf'href="{re.escape(b.REPO)}/blob/main/([^"#]+)"', text):      # files that we link to are here
            assert (ROOT / ref).exists(), (p, ref)
    assert len(titles) == len(descs) == len(pages)
    assert (out / "sitemap.xml").read_text().count("<loc>") == len(pages) and "Sitemap:" in (out / "robots.txt").read_text()


def test_each_table_row_has_a_source_link(site):
    pages, _ = site
    for p, ident, n in ((b.ENDPOINTS, "calls", len(DATA["endpoints"]["rows"])), (b.ENDPOINTS, "staying", len(DATA["endpoints"]["stay"])), (b.PROJECTS, "projects", len(DATA["projects"]["projects"]))):
        found = rows(pages[p], ident)
        assert len(found) == n, ident
        for r in found:
            assert '<a href="https://' in r, (ident, r[:80])
    for r in DATA["projects"]["projects"]:
        assert r["code"] and all(re.search(r"/blob/[0-9a-f]{40}/.+#L\d+$", c["url"]) for c in r["code"]), r["id"]
        assert r["links"] or r["status"] in ("affected", "v2"), r["id"]      # a fix or a complaint has its thread
    # the method table comes from one run, linked above and below it
    assert pages[b.PYTHON].count(DATA["results"]["run"]) >= 2 and re.fullmatch(re.escape(b.REPO) + r"/actions/runs/\d+", DATA["results"]["run"])


def test_calls_and_their_place_in_the_descriptions():
    """Old calls are missing from Atlassian's v1 description, staying ones are in it, new ones are in v2."""
    e = DATA["endpoints"]
    assert not any(b.listed(DATA, "v1", r["method"], r["path"]) for r in e["rows"])
    assert all(b.listed(DATA, "v1", r["method"], r["path"]) for r in e["stay"])
    for r in e["rows"]:
        for call in r["new"]:
            method, path = call.split(" ")
            assert b.listed(DATA, "v2", method, "/wiki/api/v2" + path), call
        assert set(r["gone"] + r["works"]) <= set(e["reports"]) | {"openmrs"} and r["gone"] + r["works"], r["old"]
    used = {k for r in e["rows"] + e["stay"] for k in r.get("gone", []) + r["works"]}
    assert set(e["reports"]) <= used


def test_the_method_table_is_the_run(site):
    pages, _ = site
    expect = json.loads((ROOT / "repro/py/expect.json").read_text())["setups"]
    assert {f"{v} {s}" for v, s in DATA["runs"]} == set(expect) and len(expect) == 6
    for (v, s), run in DATA["runs"].items():
        want = {n: end for end, names in expect[f"{v} {s}"]["methods"].items() for n in names}
        assert {n: m["end"] for n, m in run["methods"].items()} == want and len(want) == 27, (v, s)
        ends = {n: c["end"] for n, c in run["controls"].items()}      # the fake can say yes, no, and wrong
        assert ends["v1 path in the description"] == ends["v2 path in the description"] == "works" and ends["v1 path not in the description"] == "gone"
    same = [{n: m["end"] for n, m in DATA["runs"][v, "cloud"]["methods"].items()} for v in ("3.41.19", "4.0.7")]
    assert same[0] == same[1]
    found = rows(pages[b.PYTHON], "table-methods")
    assert len(found) == 27
    for r, name in zip(found, DATA["runs"]["4.0.7", "cloud"]["methods"]):
        assert f"<code>{name}</code></th>" in r
        labels = re.findall(r'<span class="v v-[a-z]+">([^<]+)</span>', r)
        assert labels == [b.ENDS[DATA["runs"][s]["methods"][name]["end"]][0] for s in b.SETUPS], name


def test_what_to_write_is_what_ran():
    """Each method that fails with api_version=2 has a line of code, and the call in it ended without an error."""
    write = DATA["methods"]["write"]
    for version in ("5.0.9", "5.0.10"):      # R0047: the page now shows a 5.0.10 client; 5.0.9 stays in the run
        v2 = DATA["runs"][version, "v2"]
        assert set(write) == set(v2["replacements"]) == {n for n, m in v2["methods"].items() if m["end"] != "works"}, version
        assert all(r["end"] == "works" for r in v2["replacements"].values()), version
    script = (ROOT / "repro/py/run.py").read_text()
    for name, text in write.items():
        for call in re.findall(r"\bc\.([a-z_]+)\(", text) + (["get_page_id", "update_page", "create_page"] if name == "update_or_create" else []):
            assert f"c.{call}(" in script, (name, call)


def test_numbers_in_the_text(site):
    pages, _ = site
    t = shown(pages[b.PYTHON])
    old, prev, new, v2 = (b.counts(DATA["runs"][s]) for s in b.SETUPS)
    assert (old["gone"], old["works"]) == (24, 3) and "24 of 27 raise the 410 error. 3 give no error" in t
    assert (prev["gone"], prev["no-method"], prev["refused"], prev["works"], prev["gone-hidden"]) == (8, 11, 3, 4, 1)
    assert "8 raise the 410 error, 11 methods do not exist any more, 3 send v2 a value that it does not accept, 4 give no error, and remove_page gets a 410" in t
    assert "Four traps" in t and "if page: is true even when no page was found" in t      # R0047 blind check: 5.0.10 get_page_by_title shape
    # R0047: 5.0.10 (23 Dec 2026) moved the title lookups to v2 and dropped body-format=none
    assert (new["gone"], new["no-method"], new["refused"], new["works"], new["gone-hidden"]) == (7, 11, 1, 7, 1) and "it returned the number 410" in t
    assert "7 raise the 410 error, 11 methods do not exist any more, 1 sends v2 a value that it does not accept, 7 give no error." in t
    t2 = re.sub(r" (?=[,.])", "", t)      # tags become spaces in shown()
    assert "3 methods changed: get_page_by_title, get_page_id, page_exists." in t2
    assert (v2["works"], v2["no-method"], v2["refused"]) == (11, 14, 2) and v2["gone"] == v2["gone-hidden"] == 0
    assert "5.0.9 gave the same result for each method, so if you already use 5.0.9 with this setting, the upgrade changes none of these 27 results." in t
    assert "get_page_id and page_exists in 5.0.9 without api_version=2." in t2
    assert "in 7 of 27 common methods" in shown(pages[""]) and "version 5.0.10 of 23 December 2026" in shown(pages[""])
    reports = DATA["endpoints"]["reports"].values()
    assert len({r["name"] for r in reports if r["date"] == "2026-12-22"}) == 8 and "from 8 projects dated that day" in shown(pages[""])
    assert len(b.direct(DATA)) == 5 and "5 of them name exactly this case" in shown(pages[""])
    lead = shown(pages[b.PROJECTS])
    used = 0
    for s, (label, _) in b.STATUS.items():
        n = sum(p["status"] == s for p in DATA["projects"]["projects"])
        if n:
            used += n
            assert f"{n} “{label}”" in lead, s
        else:  # R0040: a state with no tool (e.g. "merged" after Onyx 5.2.10) is left out of the lead
            assert not re.search(rf"\d+ “{re.escape(label)}”", lead), s
    assert used == len(DATA["projects"]["projects"])


def test_careful_words(site):
    """No claim about each site, no word for all or none without a count next to it, and nothing internal."""
    pages, _ = site
    for p, text in pages.items():
        t = shown(text)
        for word in ("nobody", "no one", "everyone", "everybody", "every", "always", "never", "guaranteed", "the only", "the first"):
            assert not re.search(rf"\b{word}\b", t, re.I), (p, word)
        for m in re.finditer(r"\ball\b", t, re.I):
            around = t[max(0, m.start() - 60):m.end() + 60]
            assert re.search(r"All \d+|Not all|all Confluence v1 APIs currently", around), (p, around)
    home = shown(pages[""])
    assert "That is our reading of dated reports, not something that Atlassian has published" in home
    assert b.Q_NOV in home and b.Q_MAR in home and "So v1 was not off for this site" in home
    whole = "".join(pages.values()) + "".join(f.read_text() for f in ROOT.rglob("*") if f.is_file() and f.suffix in (".json", ".md", ".py", ".yml", ".css") and f != Path(__file__) and ".git" not in f.parts and "node_modules" not in f.parts)
    assert not re.search(r"/(Users|Volumes|home)/\w", whole)      # no path of the computer that made this
    assert set(re.findall(r"[\w.+-]+@[\w-]+\.(?:com|org|net)\b", whole)) <= {"you@example.com"}


def test_the_five_requests(site):
    pages, _ = site
    check = DATA["site-check"]["requests"]
    assert [r["status"] for r in check] == [200, 200, 200, 400, 200]
    for r in check:
        assert f"{r['at'][11:19]} UTC, <code>{b.esc(r['request'])}</code>: <strong>{r['status']}</strong>" in pages[""]
    assert "Provided value {docs} for 'id' is not the correct type. Expected type is long." in shown(pages[""]) and "Expected type is long." in check[3]["starts"]


def test_home_says_no_more_than_the_sources(site):
    """Phrase fixes from the blind check of 23 December 2026, on the home page."""
    pages, _ = site
    home = shown(pages[""])
    desc = html.unescape(re.search('<meta name="description" content="(.*?)">', pages[""])[1])
    assert "Which calls are affected" in desc and "that is switched off for its site" in desc and "Which calls are gone" not in pages[""]
    assert "On 1 April 2025 it moved the date for the children and descendants calls to 30 September 2025" in home
    assert "first many calls through api.atlassian.com" in home and "One report does not fit" in home
    assert "410 means that this old call is off for you, and others can be off too" in home and "the old calls are off for you" not in home
    assert "With 401, 403 or 404, check the token, your access and the space key first" in home
    assert "14 of the 27 methods no longer exist, and 2 want the id of the space" in home
    assert "13 old calls and their new ones" in home and "each old call" not in home
    assert "how often a file was downloaded and how much data that was" in home and "only the number of downloads" not in home


def test_the_node_example_uses_a_numeric_id(site):
    pages, _ = site
    code = html.unescape(pages[""])
    assert "getPageById({ id: 123456789, bodyFormat: 'storage' })" in code and "getPageById({ id: 'PAGE_ID'" not in code


def test_both_sides_of_the_call_table(site):
    pages, _ = site
    t = shown(pages[b.ENDPOINTS])
    assert "For 8 calls we found both a 410 and an answer. For 2 of these, the answer is our own check of one public site" in t
    assert "For 13 old Confluence Cloud v1 calls" in pages[b.ENDPOINTS] and "leave them where they are for now. The last one has an end date" in t
    delete = next(r for r in rows(pages[b.ENDPOINTS], "calls") if "<code>DELETE /content/{id}</code></th>" in r)
    assert "#issuecomment-7948219847" in delete and "sign-in not said" in delete and "No report found" not in delete
    assert DATA["endpoints"]["stay"][-1]["old"] == "/content/{id}/restriction"      # "the last one" is the one with the date


def test_method_and_project_notes(site):
    pages, _ = site
    python, projects = shown(pages[b.PYTHON]), shown(pages[b.PROJECTS])
    assert "14 of the 27 methods below no longer exist, and 2 want the id of the space" in python
    assert "Gives search results, 25 at a time" in python and "c.cql_all(…), which we did not run" in python
    assert "adding a comment under a page, and content properties still call v1" in projects
    assert "Three fixes are open" not in projects and 'href="https://github.com/sooperset/mcp-atlassian/pull/2001"' in pages[b.PROJECTS]
    readme = (ROOT / "README.md").read_text()
    assert "that is switched off for its site. People report it for calls such as" in readme and "that Atlassian has removed" not in readme


def test_the_source_check_can_fail(site):
    """Positive control: a row without a link must be seen."""
    pages, _ = site
    broken = re.sub(r'<a href="https://[^"]+">', "<a>", pages[b.PROJECTS])
    assert not any('<a href="https://' in r for r in rows(broken, "projects"))


def test_next_link_goes_after_the_site_not_after_wiki():
    # Blind check R0028: `_links.next` already starts with /wiki, so a reader must not end up with /wiki/wiki.
    src = (ROOT / "tools" / "build_site.py").read_text(encoding="utf-8")
    assert src.count("not after <code>…/wiki</code>") == 2


def test_the_later_look_is_dated_and_quoted(site):
    """R0029: the second look says when it happened, quotes the forum post word for word and links the post itself."""
    pages, _ = site
    home = shown(pages[""])
    assert b.RECHECKED > b.CHECKED
    assert f"“{b.Q_DEC}”" in home and f"At {b.RECHECKED[11:16]} UTC on {b.day(b.RECHECKED)} it was still the last post there" in home
    assert b.POST40.endswith("/79687/40") and b.POST40 in pages[""]
    for text in pages.values():
        assert f"Looked again at {b.RECHECKED[11:16]} UTC on {b.day(b.RECHECKED)}" in shown(text)


def test_our_mark_patch_is_linked_and_not_called_part_of_mark(site):
    """R0031: mark's row links our tested patch, says it is not part of mark and that it never ran on a real site."""
    pages, _ = site
    row = next(r for r in rows(pages[b.PROJECTS], "projects") if "kovetskiy/mark" in r)
    assert "patches/upstream/mark" in row and "our tested patch" in row
    words = shown("<main>" + row + "</main>")
    assert "It is not part of mark and has not run against a real Confluence site." in words
    assert "with mark's fake Confluence" in words
    assert (ROOT / "patches/upstream/mark/README.md").exists()


def test_the_users_gateway_report_is_dated_and_called_a_report(site):
    """R0034: one user's comment on the api.atlassian.com route, worded as a report, linked, and not stretched."""
    pages, _ = site
    home = shown(pages[""])
    entry = shown("<main>" + pages[""].split('<li id="gateway-report">')[1].split("They did not try")[0] + "</main>")
    assert "23 December, 11:21 UTC, a user's report, not our test" in entry and b.GW_BASE in entry and "classic API token" in entry
    gone, ok = entry.split("410 Gone:")[1].split("200:")
    paths = lambda part: tuple(w.rstrip(".,") for w in part.split() if w.startswith("/"))      # whole paths, not prefixes
    assert paths(gone) == b.GW_GONE and paths(ok) == b.GW_OK and len(b.GW_GONE) == len(b.GW_OK) == 4
    assert f'<a href="{b.GW_REPORT}">' in pages[""] and "They did not try the attachment upload" in home
    for text in pages.values():
        assert "#gateway-report" in text and "gone everywhere" not in shown(text).lower()
    r = DATA["endpoints"]["reports"]["mark1342c"]
    assert r["url"] == b.GW_REPORT and r["date"] == "2026-12-23"
    said = {x["old"] for x in DATA["endpoints"]["rows"] if "mark1342c" in x["gone"]}
    assert said == {"GET /content/{id}", "GET /content/{id}/child/attachment", "GET /content/{id}/label", "GET /space/{key}"}
    assert {x["old"] for x in DATA["endpoints"]["stay"] if "mark1342c" in x["works"]} == {"GET /search and GET /content/search", "/content/{id}/restriction"}
    assert "4 read calls from the table of old calls answered 410" in shown(pages[b.ENDPOINTS])
    row = next(x for x in rows(pages[b.PROJECTS], "projects") if "kovetskiy/mark" in x)
    assert "/pull/1343" in row and b.GW_REPORT in row and "which we have not run" in row


def test_mcp_atlassian_before_and_after_its_fix(site):
    """R0035: the tool table is the run, and the page keeps the limits of the run and of the release notes."""
    sys.path.insert(0, str(ROOT / "repro/mcp"))
    from expect import FAKE, expected
    results = DATA["results-mcp"]["results"]
    assert {(r["version"], r["setup"]) for r in results} == {(v, s) for v in ("0.24.10", "0.24.11") for s in ("plain", "filter")}
    for r in results:
        assert {n: t["end"] for n, t in r["tools"].items()} == expected(r["version"], r["setup"]) and r["fake"] == FAKE
        assert r["version"] == "0.24.10" or not any(q.endswith((" 410", " 404")) for t in r["tools"].values() for q in t["requests"])
    pages, _ = site
    old, new = DATA["mcp"]["0.24.10", "plain"], DATA["mcp"]["0.24.11", "plain"]
    found = rows(pages[b.PROJECTS], "table-mcp")
    assert len(found) == len(old) == 16
    for r, name in zip(found, old):
        assert f"<code>{name}</code></th>" in r and re.findall(r'<span class="v v-[a-z]+">([^<]+)</span>', r) == [b.MCP_ENDS[old[name]["end"]][0], b.MCP_ENDS[new[name]["end"]][0]], name
    assert old["get_comments"]["answer"] == "[]" and "not found" in old["get_page, by title"]["answer"] and old["add_label"]["requests"][0].endswith("/label 200")
    assert "is outside the configured CONFLUENCE_SPACES_FILTER or could not be verified" in DATA["mcp"]["0.24.10", "filter"]["get_page"]["answer"]
    projects, home = shown(pages[b.PROJECTS]), shown(pages[""])
    assert "We made 16 calls to 15 of its 35 Confluence tools" in projects      # get_page is called in two ways
    assert "3 of 16 calls gave no error with 0.24.10, and 16 of 16 with 0.24.11" in projects and "1 of 16 with 0.24.10, and 16 of 16 with 0.24.11" in projects
    assert "We did not run it with OAuth, with a scoped token or against a real site" in projects and "the maintainers did not test one" in projects
    assert "13 of 16 calls to its Confluence tools failed with 0.24.10 and an API token (one of them without an error message), and 0 failed with 0.24.11" in home and b.MCP_NOTES in pages[""]
    for text in pages.values():
        assert f'<a href="{b.MCP_NOTES}">0.24.11</a>, 14:05 UTC' in text
