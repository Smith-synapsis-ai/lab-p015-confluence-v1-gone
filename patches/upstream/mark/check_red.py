"""Check that the new tests fail on unpatched mark, and fail for the reported reason.

Usage: check_red.py RESULT.json   (RESULT.json is the output of `go test -json`)

Green only if each test below ended as written here:
  gone     failed, and its output has mark's own error text for the 410
  fail     failed for another reason (v1 is not switched off in that test)
  pass     passed: Server and Data Center, the control
A test of ours that is not in the list, or did not run, is an error too.
"""
import json
import sys

STATUS = "the Confluence API returned unexpected status: 410 Gone for http://"
GONE = "GoneException: This deprecated endpoint has been removed."

CALLS = [
    "create_a_page", "delete_a_page", "find_a_page", "find_the_home_page", "list_attachments", "list_child_pages",
    "read_a_page", "read_inline_comments", "read_labels", "read_properties", "read_what_may_be_done_in_a_space",
    "update_a_page",
]
EXPECT = {"TestPublishToACloudSite": "gone", "TestInlineCommentsNotFoundIsAnError": "fail"}
EXPECT |= {name: "gone" for name in (
    "TestCloudSiteUpdateStoresThePageWidth", "TestCloudSiteUpdateRetriesAStaleVersion",
    "TestCloudSiteCreateNamesTheTrashedPageHoldingTheTitle")}
EXPECT |= {f"TestCloudSiteContentCallsUseV2/{call}": "gone" for call in CALLS}
EXPECT |= {f"TestDataCenterContentCallsStayOnV1/{call}": "pass" for call in CALLS}
EXPECT |= {f"TestInlineCommentsThroughV2/{base}/{kind}": "gone"
           for base in ("site", "gateway") for kind in ("page", "blogpost")}
# go test also reports the parent of each group; only its children are judged
GROUPS = {name.split("/")[0] for name in EXPECT if "/" in name} | {
    f"TestInlineCommentsThroughV2/{base}" for base in ("site", "gateway")}

action, output = {}, {}
with open(sys.argv[1], encoding="utf-8") as stream:
    for line in stream:
        event = json.loads(line)
        test = event.get("Test")
        if not test:
            continue
        if event["Action"] == "output":
            output[test] = output.get(test, "") + event["Output"]
        elif event["Action"] in ("pass", "fail", "skip"):
            action[test] = event["Action"]

wrong = []
for test, want in sorted(EXPECT.items()):
    got = action.get(test, "did not run")
    if got == "fail" and any(STATUS in line and GONE in line for line in output[test].splitlines()):
        got = "gone"
    print(f"{'ok   ' if got == want else 'WRONG'} {test}: {got}")
    if got != want:
        wrong.append(test)
for test in sorted(set(action) - set(EXPECT) - GROUPS):
    print(f"WRONG {test}: not in the list")
    wrong.append(test)

example = next((line.strip() for text in output.values() for line in text.splitlines() if STATUS in line), "")
print("\nmark's error, unpatched:\n" + example)
sys.exit(1 if wrong else 0)
