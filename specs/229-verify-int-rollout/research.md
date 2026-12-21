# Offline replay decisions

| Decision | Evidence and rejected alternative |
| --- | --- |
| Reuse a single `Context` with synthetic access and simulated time. | [Checker](../../code/tools/scripts/check_environment.py): `revisions_healthy` sets the deadline used by `images_running`. [Existing tests](../../code/tools/tests/test_check_environment.py) use `Fake.clock` and `Fake.sleep` to test this boundary. `run_checks` also invokes unrelated checks, so it is not an offline entry point. |
| Capture structured observations where the existing checker evaluates recipients. | `serving_revisions` already validates pagination and weights. `observe_image` and `observe_recipient` reduce results to prose, which omits some recipients on failure and can include resource names. Parsing that prose, rereading pages or selecting recipients again risks incorrect or unsafe output. |
| Offer fixed synthetic cases, not a file of real responses. | The [delivery runbook](../../docs/runbooks/terraform-delivery.md#what-a-run-does) separates apply and subsequent checks. Their outcomes can differ. Synthetic cases exercise both without importing a manifest, reading settings or using an identity. |
| Allow only known fixture values in the report. | The [two public repositories](../../docs/runbooks/image-publishing.md) are known. Image syntax alone cannot establish that a path or tag is public. Raw error text and resource names are not safe evidence. |
