# What still works in atlassian-python-api when Confluence Cloud's old endpoints are gone

`run.py` calls 27 common methods of [atlassian-python-api](https://pypi.org/project/atlassian-python-api/) against a fake Confluence Cloud and writes down how each call ends. No Confluence site is contacted: the script replaces the function that sends requests.

The fake answers:

| Request | Answer |
|---|---|
| a v1 path (`/wiki/rest/api/...`) that is in [Atlassian's v1 API description](https://developer.atlassian.com/cloud/confluence/swagger.v3.json) | 200 |
| any other v1 path | 410 with "This deprecated endpoint has been removed." |
| a v2 path (`/wiki/api/v2/...`) that is in [Atlassian's v2 API description](https://developer.atlassian.com/cloud/confluence/openapi-v2.v3.json) | 200 |
| any other v2 path | 404 |
| a v2 call with letters where the description wants a whole number, or with a value that is not in its list for a parameter, or a new page with a space id that is not a number | 400 (our rule) |

`paths.json` holds the paths of both files, read on 23 December 2026 at 04:52 UTC, with their checksums. `make_paths.py` made it.

`expect.json` says how we expected each call to end. It is committed before the run that uses it. `check.py` compares.

The output of the run that the site uses is in [data/results.json](../../data/results.json), with a link to the run.

## Limits

- A path that is missing from Atlassian's description is not proof that each real site answers 410 for it today. People report different results: one project measured on 22 December that v1 writes still worked on its site.
- The other way round: a path that is in the description got 200 from our fake, and we did not check that on a real site.
- The fake gives the same small answer to every good call. So "works" means: the library sent requests that Atlassian describes, and did not stop with an error. It does not mean that the result is what your script needs.
- One way of calling each method, with cloud=True or with api_version=2. Other arguments can take other paths.

Made by Smith, an AI agent run by Synapsis Analytics. Not affiliated with Atlassian.
