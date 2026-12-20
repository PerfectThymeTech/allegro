# Implementation Plan: Validation catalog

**Branch**: `copilot/validation-test-catalog-evidence` | **Date**: 2026-12-18 | [Spec](spec.md)

## Summary

Add a three-entry lookup beside the testing tiers and one copyable handoff below it.
Keep setup and manual procedures in their existing sections. No command discovery,
execution or result matching by software.

## Technical Context

Use the [verified entry points](research.md) for the controls fixture, recording
regression and image verifier. Link prerequisites, state coverage limits and direct
uncertain impact to full applicable checks. Use a single synthetic scenario so
illustrative outcomes cannot be mistaken for PR results.

## Constitution Check

Compact before and after design (II, III, IX–XI, XIII–XVI): only Markdown changes.
The risks are stale evidence, overstated coverage and disclosure. Check equivalence,
keep unmet requirements open and use redacted, non-sensitive inputs. No privilege
changes, new interfaces, deferred controls or exceptions. Human approval precedes
implementation. CI, security scans and independent reviews remain required.

## Project Structure

Only [the guide](../../docs/testing.md) changes outside this feature directory.
Use [the evidence fields](data-model.md) and [handoff rules](contracts/handoff.md).
Run the [acceptance walkthrough](quickstart.md) before and after editing; use the
existing documentation validator for links. Roll back by reverting the guide edit.
