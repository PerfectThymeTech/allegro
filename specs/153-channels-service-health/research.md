# Research: Console v2 Channels service health and text explainer

## How Service shows health

- **Decision**: Reuse `service_health()` with an optional argument that adds the details of today's Status page under each row. Overview keeps the default.
- **Rationale**: Both places share one card, one state and one wording. The details already exist in `StatusState.cards`, from the same answer.
- **Alternatives**: A second card in the Channels page copies the rows, states and failure handling. Showing the details on Overview too contradicts the answer to Q3.

## When Service loads health

- **Decision**: The **Service** menu button opens the section and starts `StatusState.load`.
- **Rationale**: Channels always opens at Voice, so the button is the only way into Service. The server's cache makes reopening cheap.
- **Alternatives**: Loading with the page checks health for editors who never open Service. A mount hook inside a switched section may run with the page instead of the section.

## What replaces the fixed deployment values

- **Decision**: Remove them from the Channels page. `SettingsState.environment` stays, because the legacy Settings page shows it.
- **Rationale**: The health details repeat the same hosts, deployments and region.
- **Alternatives**: Keeping both shows each value twice.

## How `/status` moves in the v2 shell

- **Decision**: Make `/status` an old address of Overview, and define the legacy Status page next to the legacy projection in `page_registry.py`. The projection drops an old address that is a page in the legacy shell.
- **Rationale**: Redirects, return addresses after sign-in and the exported pages all follow the registry already. The legacy pages are projected from the v2 list, so deleting the v2 entry alone would remove the legacy page too, and the new old address would collide with its route.
- **Alternatives**: A hidden v2 page adds a flag that every consumer must respect. A redirect outside the registry would miss sign-in and export.
