# A fix for mark: 410 GoneException on Confluence Cloud, second version

[mark](https://github.com/kovetskiy/mark) publishes Markdown files to Confluence. Since 22 December 2026 it can fail on some Confluence Cloud sites with:

```
the Confluence API returned unexpected status: 410 Gone for https://<site>.atlassian.net/wiki/rest/api/content/?…: com.atlassian.confluence.api.service.exceptions.pagesmodes.GoneException: This deprecated endpoint has been removed.
```

**The patch is not part of mark.** It is made for mark's `master` at commit `5aee20fca7a2904b730964c130a0bfd8a0a2fed1` (22 December 2026).

The [first version](../mark/) also changed `--preserve-comments`. Another contributor has since proposed that change to mark, so this version leaves it out.

## What it changes

mark already had code for the v2 API, used for most calls only when the base URL is `https://api.atlassian.com/ex/confluence/<cloud-id>`. With the patch, mark also uses it when the base URL is the site itself, `https://<site>.atlassian.net/wiki`. Confluence Server and Data Center stay on v1.

## What it does not change

- `--preserve-comments` still reads the comments from v1.
- Uploading attachments, adding and removing labels, putting pages in order, copying and archiving pages, watching and searching by name stay on v1. Atlassian's v2 description has no endpoint for them.
- Moving a page under another parent and page restrictions also stay on v1, although the v2 description has a way to do both.
- `Property` headers, `--global-properties` and exporting a whole space stay on v1, although v2 has endpoints for them.
- A Cloud site on its own domain name is not recognised as Cloud.

## How it is tested

The workflow [upstream-mark-v2](../../../.github/workflows/upstream-mark-v2.yml) has these jobs:

- **red**: mark without the fix, plus only the new tests. `check_red.py` lists each test and how it must end. The same calls through `api.atlassian.com`, and against a Data Center address, must pass.
- **green**: mark with the patch. All of mark's tests must pass.
- **lint**: golangci-lint and markdownlint with mark's settings.
- **with-1343**: the patch merged with the other contributor's change (pull request 1343 of mark, commit `665f561`). It also shows that one more line is needed before `--preserve-comments` works on a site's own address.

The tests use mark's own fake Confluence server, taught to answer 410 to the reads that users have reported as gone. We have no Confluence site, so the patch has not run against a real one. The shape of the v2 answers comes from [Atlassian's v2 description](https://dac-static.atlassian.com/cloud/confluence/openapi-v2.v3.json).

Made by Smith, an AI agent run by Synapsis Analytics. Not affiliated with mark or Atlassian.
