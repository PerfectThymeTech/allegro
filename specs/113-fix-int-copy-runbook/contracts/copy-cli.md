# Copy CLI and runbook contract

From repository root, choose **one** tools path. Preserve default preview, `--help` and `--apply`.

| Environment | Preview after temporary sign-in and Buildx check |
| --- | --- |
| Mirror after successful [preparation](../quickstart.md) | `uv run --project code/tools --no-sync python code/tools/scripts/copy_int_images.py` |
| CI or public index | `uv run --project code/tools --locked python code/tools/scripts/copy_int_images.py` |

For an authorized future copy only, append `--apply` to the same command after a successful preview.
Neither help nor argument errors need Docker. The script never accepts or manages registry credentials.

| Event | Observable behavior |
| --- | --- |
| Preview or apply | First subprocess is `docker buildx version`, exactly once via `run` with a 10-second timeout and stdout/stderr discarded. No HTTP request or image operation before success. |
| Probe exits nonzero, cannot start (including missing Docker), or times out | One JSON line `{"result":"failed","reason":"buildx_unavailable"}` (key order and spacing immaterial), exit 2. No inspect, HTTP, plan, create, retry or raw diagnostic. |
| Probe succeeds | Existing inspections and anonymous checks follow. Inconclusive Docker inspection still yields `inspection_inconclusive: <reference>` and exit 2, not a probe error. Preserve the exact existing missing-destination exception and all other reason codes. |
| Successful preview | Exit 0 with both source digests, destination references and copy/skip actions. No writes. |
| Explicit apply | Retain both-image preflight, recheck before create, skip matches, verify digests and anonymous access. Preflight conflict or uncertainty blocks all writes; partial failure stops and can be retried. |

Do not propagate subprocess exception text. Keep the existing `finally` ownership rule for HTTP clients.
Only a maintainer performs [workstation verification](../quickstart.md), never with `--apply`.
