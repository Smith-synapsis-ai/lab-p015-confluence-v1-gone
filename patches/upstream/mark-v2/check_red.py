"""Check that the new tests fail on unpatched mark only where they should, and for the reported reason.

Usage: check_red.py RESULT.json   (RESULT.json is the output of `go test -json`)

Green only if each test below ended as written here:
  gone   failed, and mark's own error text has the 410
  v1     failed because mark asked v1 (the fake still answers that request; nobody on the issue reported it as gone)
  other  failed for another reason, named beside it
  pass   passed: the api.atlassian.com gateway, and Server and Data Center, are the controls
A test of ours that is not in the list, or did not run, is an error too.
"""
import json
import sys

STATUS = "the Confluence API returned unexpected status: 410 Gone for http://tenant.atlassian.net/wiki/rest/api/"
GONE = "GoneException: This deprecated endpoint has been removed."
ASKED_V1 = "/wiki/rest/api/"
NOT_UNDER = "is not under /wiki/api/v2/"

SITE = {
    "find_a_page": "gone", "find_the_home_page": "gone", "read_a_page": "gone", "list_attachments": "gone",
    "read_labels": "gone", "read_what_may_be_done_in_a_space": "gone",
    # v1's GET /space/{key} answers 410 and mark already falls back to v2 here
    "read_the_id_of_a_space": "v1",
    "create_a_page": "v1", "update_a_page": "v1", "delete_a_page": "v1", "list_child_pages": "v1",
    "read_properties": "v1",
}
EXPECT = {"TestPublishToCloud/site": "gone", "TestPublishToCloud/gateway": "pass"}
EXPECT |= {f"TestCloudContentCallsUseV2/site/{call}": want for call, want in SITE.items()}
EXPECT |= {f"TestCloudContentCallsUseV2/{base}/{call}": "pass"
           for base in ("gateway", "gateway_with_wiki") for call in SITE}
EXPECT |= {f"TestDataCenterContentCallsStayOnV1/{call}": "pass" for call in SITE}
EXPECT |= {
    "TestCloudSiteReadsEveryLabelAndAttachment/page": "gone",
    "TestCloudSiteReadsEveryLabelAndAttachment/blogpost": "gone",
    "TestCloudSiteAttachmentURL": "gone",
    "TestCloudSiteUpdateRetriesAStaleVersion": "gone",
    "TestCloudSiteCreateNamesTheTrashedPageHoldingTheTitle": "other",  # the lookup that would name the page gets the 410
    "TestCloudSiteUpdateStoresThePageWidth": "pass",  # v1's update carries the width; this guards the v2 path
}
GROUPS = {name.rsplit("/", depth)[0] for name in EXPECT for depth in (1, 2) if name.count("/") >= depth}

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


def how(test):
    got = action.get(test, "did not run")
    if got != "fail":
        return got
    lines = output[test].splitlines()
    if any(STATUS in line and GONE in line for line in lines):
        return "gone"
    if any(ASKED_V1 in line and NOT_UNDER in line for line in lines):
        return "v1"
    return "other"


wrong = []
for test, want in sorted(EXPECT.items()):
    got = how(test)
    print(f"{'ok   ' if got == want else 'WRONG'} {test}: {got}")
    if got != want:
        wrong.append(test)
for test in sorted(set(action) - set(EXPECT) - GROUPS):
    print(f"WRONG {test}: not in the list")
    wrong.append(test)

example = next((line.strip() for text in output.values() for line in text.splitlines() if STATUS in line), "")
print(f"\n{len(EXPECT)} checks, {len(wrong)} wrong. mark's error, unpatched:\n{example}")
sys.exit(1 if wrong else 0)
