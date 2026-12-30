# Data

No stored data, setting or format changes. These values exist only during a run.

## Release

| Field | Rule |
| --- | --- |
| `Release.version` | `v<major>.<minor>.<patch>` from the pushed tag, digits only. Empty if the run is no release |
| `Release.source` | `sha-` and the 40 lowercase hexadecimal digits of the commit |

## ReleaseCheck

The result of `release-check` for the image of one job.

| Field | Rule |
| --- | --- |
| `ReleaseCheck.digest` | `sha256:` and 64 lowercase hexadecimal digits: the digest of `Release.source` |
| `ReleaseCheck.missing` | `true` or `false`: whether this image still needs the version. Empty in runs that are no release |

## States

| Commit's tag | Version tag | Result |
| --- | --- | --- |
| Missing for one or both images | any | Fails, nothing written |
| Both there | Another digest for one or both images | Fails, nothing written |
| Both there | Missing for this image | Scan, then add the version |
| Both there | Right digest for this image | Nothing to write |
| Unclear answer for any tag | any | This job fails, nothing written |
