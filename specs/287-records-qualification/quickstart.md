# Offline acceptance rehearsal

For implementation and review, not evidence of a completed run. Use a
disposable offline checkout with prepared locked tools and backend
environments, synthetic inputs and fake Actions, registry and Terraform
interfaces. No cloud credentials, live state, publishing or apply.

1. Record full reviewed #182 and #291 SHAs and the resulting integrated tree
   ID in the PR. Use the actual combined sources and reviewed test adapter.
   Missing adapter, unresolved conflict or changed pin means stop. Do not
   execute PR code in trusted delivery.
2. From that root run the planned checks on the combined tree:

   ```sh
   uv run --offline --project code/tools --locked pytest code/tools/tests/test_records_qualification.py code/tools/tests/test_terraform_delivery.py
   uv run --offline --project code/backend --locked pytest code/backend/tests/load/test_record_capacity.py
   ```

   Run #182's full required checks unchanged in ordinary CI. Report a timing
   failure as such; it still blocks under the old gate. Do not use an
   expected refusal to turn a required failure green.
3. Inspect decisions and fake effect counts:

   | Case | Expected |
   | --- | --- |
   | Every environment including `int`, absent/false, fresh, upgrade and safe rollback | Same behavior and audio, no new metadata effects; retain existing state |
   | Invalid setting, unknown state, destructive diff, changed grant, parity or loss mismatch | Block; no mutation |
   | Valid fixture exactly at both limits | All 20 groups pass offline; no activation without subsequent matching owner authorization |
   | Change one sample group, job, digest, revision, policy or target; skip a required check | Reject; no substitution by fixture, tag or old approval |
   | Every route, enabled upgrade or rollback, replay and drift after review | Only the verified, then authorized, unchanged simulated plan reaches fake apply; zero effects on refusal |
   | Missing control or integrated proof | Keep original timing requirement, stop promotion and reverify |

4. Follow the [runbook decision](spec.md#clarifications) through refusal,
   preservation and safe return to off. Record run links, pins, route
   inventory, outcomes and outstanding owner evidence in ledger history.
   Separate simulated results from actual qualification and live evidence.
