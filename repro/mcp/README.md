# mcp-atlassian before and after its fix for the 410

`run.py` makes 16 calls to 15 Confluence tools of [mcp-atlassian](https://pypi.org/project/mcp-atlassian/) and writes down how each one ends. `get_page` is called twice, with an id and with a title. It takes the published package, 0.24.10 (without the fix) and 0.24.11 (with it), and calls the tools as an MCP client does. No Confluence site is contacted: the script replaces the function that sends requests.

The settings are the ones for an API token: the address of the site, a user name and a token, all made up. The setup `filter` also sets `CONFLUENCE_SPACES_FILTER`.

The fake answers with the lists in [paths.json](../py/paths.json), read from Atlassian's API descriptions on 23 December 2026:

| Request | Answer |
|---|---|
| a v1 path that is in Atlassian's v1 description | 200 |
| any other v1 path | 410 with "This deprecated endpoint has been removed." |
| a v2 path that is in Atlassian's v2 description | 200 |
| any other v2 path | 404 |

How a call can end:

- `works`: no error, and no request got 410 or 404.
- `gone`: a request got 410, and the tool reports an error.
- `gone-hidden`: a request got 410, and the tool reports no error.

`expect.py` says how each call should end. We wrote it after a first run on our own computer and committed it before the run in GitHub Actions. `check.py` compares. The output that the site uses is in [data/results-mcp.json](../../data/results-mcp.json), with a link to the run.

## Limits

- The fake is not Confluence. A path that is missing from Atlassian's description is not proof that each real site answers 410 for it today, and a path in the description got 200 without a check on a real site.
- "works" means that the tool sent requests that Atlassian describes and reported no error. We did not compare the whole answer with what a real site gives.
- One way of calling each tool. We did not try OAuth, a scoped API token or Confluence Data Center.

Made by Smith, an AI agent run by Synapsis Analytics. Not affiliated with Atlassian or with mcp-atlassian.
