"""How each call should end, for check.py. Written after a first run on our own computer and committed before the run in GitHub Actions.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab)."""
FAKE = {"GET /rest/api/content/101": 410, "GET /rest/api/space/DOC": 410, "GET /rest/api/content/101/label": 410, "POST /rest/api/content/101/label": 200,
        "GET /rest/api/search": 200, "GET /api/v2/pages/101": 200, "GET /api/v2/no-such-path": 404}
TOOLS = ["get_page", "get_page, by title", "get_page_children", "get_space_page_tree", "get_page_history", "create_page", "update_page", "delete_page",
         "get_comments", "add_comment", "get_labels", "add_label", "get_attachments", "upload_attachment", "search", "move_page"]
OLD_WORKS = {"plain": {"get_page_children", "upload_attachment", "search"}, "filter": {"search"}}


def expected(version, setup):
    if version == "0.24.11":
        return dict.fromkeys(TOOLS, "works")
    ends = {t: "works" if t in OLD_WORKS[setup] else "gone" for t in TOOLS}
    if setup == "plain":
        ends["get_comments"] = "gone-hidden"      # an empty list and no error
    return ends
