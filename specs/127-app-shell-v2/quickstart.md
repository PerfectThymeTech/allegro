# Validate #127 without activation

Use the [prepared environments](../../docs/development-setup.md) including
the pinned Terraform tools, frontend and Chromium. Run serially from the
repository root through the [disposable test runner](../../docs/testing.md);
do not start management pytest in the tracked project. No cloud credentials,
live tenant, infrastructure apply or change to `int` is required.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
```

The required Linux jobs also run `code/tools/scripts/verify_terraform.py check`
with scanning and `code/tools/scripts/verify_docs.py` with Mermaid rendering
in the tools environment. Local link checks do not replace these jobs.

Expected evidence after implementation:

1. **Quick:** project both registry versions, test all role combinations and
   both tester-policy states. Check every alias, hostile return values,
   unknown event IDs and authenticated/anonymous responses against the
   [contract](contracts/shell.md). Vary each synthetic label independently:
   the candidate hash changes, the unbound legacy hash does not.
2. **Checks:** verify all checked-in environments omit the binding. Compare
   management settings with the baseline in mocked Terraform tests: no delta
   by default; four nonsecret settings only on a complete synthetic binding.
   Invalid candidates fail validation. Retain formatting, validation and scans.
3. **Frontend and full tests:** run the existing legacy journey and the
   isolated v2 editor host. Open `/settings` signed out, sign in as an editor
   and expect Channels. Repeat as tester and expect Role required and refused
   data. Check the breadcrumb, title, cards, sign-out and expiry for stale
   labels. Verify a badge, no value and provider failure.
4. **Accessibility:** distribute both themes across desktop (1440), rail
   (1100) and Menu (360); resize across 1181/1180 and 768/767. Check long
   tenant, no horizontal scroll, visible code and page, skip, focus order,
   hover/focus explanations, theme, Profile, Escape, logout and notices.
5. **Rollback:** compare the original legacy contract with an upgrade lacking
   labels, malformed inputs, and a restored legacy selection after the v2
   fixture. No change to routes, session, title, events, fingerprint or grants.
   Record revision, results and gaps in the ledger, not in task wording.

Stop on discrepancies. Fixture success is not live qualification. After the
environment owner's separate reviewed activation, the shell owner checks
visual fit in `int` before release.
