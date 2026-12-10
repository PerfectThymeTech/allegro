# Contract: published image reference

Consumers: `.github/workflows/images.yml` (`IMAGE`), `code/tools/scripts/verify_published_images.py` (`--image`),
`code/infra/environments/<env>/<env>.tfvars.json` (`app_environment.container_apps.<app>.image.repository`).

| Input | Accepted | Result |
| --- | --- | --- |
| `ghcr.io/perfectthymetech/allegro/runtime` | yes | checks run |
| `ghcr.io/perfectthymetech/allegro/management` | yes | checks run |
| `ghcr.io/marvinbuss/caller-ai/runtime` (old path) | no | `{"result": "published_image_check_failed", "reason": "published_image_reference_invalid"}`, exit 2, no registry call |
| any other path, or a path with extra segments | no | same as above |

Tags: unchanged (`sha-<40 hex>` or `v<major>.<minor>.<patch>`; anything else is `published_image_reference_invalid`).
