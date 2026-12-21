# Release decisions — #295

Baseline: `4dea47d`; [human decisions](spec.md#clarifications).

| Decision | Evidence and trade-off |
| --- | --- |
| Build two isolated exports in the existing management image. | [Dockerfile](../../code/management/Dockerfile) exports one app; [the publisher](../../.github/workflows/images.yml) builds one management image. A second build costs time and space, but a second image conflicts with Q2 and runtime compilation needs tools absent from the final stage. |
| Switch the whole compiled tree before startup, not just the navigation or page list. | [Startup](../../code/management/management_app/start.py) rewrites client origins and compressed siblings. The [image tests](../../code/tools/tests/test_management_image.py) also read route metadata. Overlaying files could retain inactive chunks. Keep separate, clean build outputs and a single mounted tree. |
| Separate release selection from display configuration. | [Terraform](../../code/infra/terraform/app_environment/container_apps.tf) already derives the code; [live settings](../../code/management/management_app/settings.py) include display only for v2. Labels alone would change legacy upgrades. The [review CLI](../../code/management/management_app/fingerprint.py) and [live builder](../../code/management/management_app/live.py) already distinguish the two manifests; retain that contract rather than introduce a second hash scheme. |
| Test the image as well as the existing sessions. | [The editor host](../../code/management/tests/editor_app.py) selects the registry itself and cannot prove shipped startup. [Image smoke](../../code/tools/scripts/test_images.py) already runs the image suite. Use its image with test-only external doubles, never add a deployed test switch. |
