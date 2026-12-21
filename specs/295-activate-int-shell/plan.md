# Implementation Plan: Preview Console v2 in int

**Branch**: `copilot/activate-app-shell-int-validation` | **Date**: 2026-12-21 | [Spec #295](spec.md)

## Summary

Build both label-free frontends into one management image. A reviewed, optional
`management_shell` choice selects exactly one export and registry per revision.
Omission keeps legacy. Reject mismatches before readiness, never switch on request.
See [decisions](research.md), [release states](data-model.md) and [contract](contracts/release.md).

## Technical Context

Existing Python 3.15/Reflex management app, Linux container and Terraform.
No new storage, service or dependency. Keep non-root startup, existing readiness
deadlines, origin rewriting and role checks. Use pytest, browser fixtures, mocked
Terraform and [image validation](quickstart.md); do not compile at runtime.

## Constitution Check

Compact (X): reversible pre-production choice within existing trust, access,
nonsecret display and deployment boundaries. Before and after design: no
exception or deferred review. No environment file, permission, runtime app,
workflow or live change. Stop for renewed review if scope or risk increases.
Require human intent before code (XI), test-first proof, WCAG 2.2 AA checks,
security scans, CI and independent reviews (II, IX, XIV–XV, XVII).

## Project Structure

1. `code/management`: reuse existing registries, session and fingerprint logic;
   isolate exports and verify the selected tree against live composition.
2. `code/infra/terraform/app_environment` and `code/tools`: validate the target,
   project management-only settings and detect drift; test the same image both ways.
3. `docs/`: update the routing diagram, settings and recovery guidance. Before
   merge check publisher controls and link a separate open activation handoff
   to #295. Owners and checkpoints are in the [contract](contracts/release.md).
