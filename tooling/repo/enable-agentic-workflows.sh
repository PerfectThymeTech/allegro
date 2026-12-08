#!/usr/bin/env bash
# Turn the SDD agentic workflows on (or off) for a repository. Safe to re-run.
#
# Usage: tooling/repo/enable-agentic-workflows.sh [--delete-automations | --skip-automations] [--off] [owner/repo]
#
# Turning on:
#   1. Checks that the required secrets exist: COPILOT_GITHUB_TOKEN and
#      GH_AW_AGENT_TOKEN, as repository secrets or as organization secrets
#      shared with the repository (docs/setup.md#secrets-for-the-agentic-workflows).
#   2. Checks that the compiled workflows are on the default branch.
#   3. Cutover: disables the Copilot Automations that these workflows replace
#      (SDD intake, Assess intake, SDD spec-conformance review, SDD review
#      triage, SDD daily dashboard), so both never handle the same event. With
#      --delete-automations, deletes them instead. If the Automations can't be
#      listed, it stops without changing anything; --skip-automations confirms
#      that the repository has none (for example, a public repository).
#   4. Sets the repository variable AGENTIC_WORKFLOWS to `on`. Every agentic
#      workflow, and the SDD triage sweep that dispatches review triage, checks
#      it before doing anything.
# --off sets AGENTIC_WORKFLOWS to `off` (a kill switch) and changes nothing else.
#
# Requires: gh, authenticated as a repository admin (secrets are listed, not read).
set -euo pipefail

delete=false
skip_automations=false
off=false
repo=""
for arg in "$@"; do
    case "$arg" in
        --delete-automations) delete=true ;;
        --skip-automations) skip_automations=true ;;
        --off) off=true ;;
        -*) echo "unknown option: $arg" >&2; exit 2 ;;
        *) repo="$arg" ;;
    esac
done
repo="${repo:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}"

if [ "$off" = true ]; then
    gh variable set AGENTIC_WORKFLOWS --repo "$repo" --body off
    echo "AGENTIC_WORKFLOWS=off: the agentic workflows on $repo skip every event."
    exit 0
fi

echo "== Secrets"
# Repository secrets, and organization secrets shared with this repository. A
# repository secret overrides an organization secret with the same name.
repo_secrets="$(gh secret list --repo "$repo" --json name --jq '.[].name')"
read -r owner_type visibility < <(gh api "repos/$repo" --jq '"\(.owner.type) \(.visibility)"')
org_secrets=""
org_lookup_error=""
if [ "$owner_type" = "Organization" ]; then
    err="$(mktemp)"
    if ! org_secrets="$(gh api "repos/$repo/actions/organization-secrets" --paginate --jq '.secrets[].name' 2>"$err")"; then
        org_secrets=""
        org_lookup_error="$(tr '\n' ' ' <"$err")"
    fi
    rm -f "$err"
fi
missing=()
for name in COPILOT_GITHUB_TOKEN GH_AW_AGENT_TOKEN; do
    if grep -qx "$name" <<<"$repo_secrets"; then
        if grep -qx "$name" <<<"$org_secrets"; then
            echo "  $name: repository secret (it overrides the organization secret with the same name)"
        else
            echo "  $name: repository secret"
        fi
    elif grep -qx "$name" <<<"$org_secrets"; then
        echo "  $name: organization secret"
        if [ "$visibility" = "private" ]; then
            echo "    ! Private repositories can read organization secrets only on a paid plan (GitHub Team or" >&2
            echo "      Enterprise). On GitHub Free, store it as a repository secret or make the repository public." >&2
        fi
    else
        missing+=("$name")
    fi
done
if [ "${#missing[@]}" -gt 0 ]; then
    if [ -n "$org_lookup_error" ]; then
        echo "Not repository secrets: ${missing[*]}. Couldn't list the organization secrets shared with $repo, so" >&2
        echo "they may still exist there: $org_lookup_error" >&2
        echo "Nothing was changed. Fix the error (for example, authenticate as a repository admin) and run this again." >&2
        exit 1
    fi
    echo "Missing secret(s): ${missing[*]}." >&2
    echo "Create them as repository secrets, or as organization secrets shared with $repo, as described in" >&2
    echo "docs/setup.md#secrets-for-the-agentic-workflows, then run this again." >&2
    exit 1
fi
echo "  (Secret values can't be read here. If they still hold the PLACEHOLDER values,"
echo "  every workflow stops with 'Repository secret(s) not set up'. Replace them first.)"

echo "== Workflows on the default branch"
branch="$(gh repo view "$repo" --json defaultBranchRef --jq .defaultBranchRef.name)"
for wf in sdd-intake assess-intake sdd-spec-review sdd-review-triage sdd-dashboard; do
    if ! gh api "repos/$repo/contents/.github/workflows/$wf.lock.yml?ref=$branch" --silent 2>/dev/null; then
        echo "  .github/workflows/$wf.lock.yml isn't on $branch yet. Merge the agentic workflows first." >&2
        exit 1
    fi
    echo "  $wf.lock.yml"
done

echo "== Cutover: Copilot Automations replaced by these workflows"
api="agents/repos/$repo/automations"
if [ "$skip_automations" = true ]; then
    echo "  Skipped (--skip-automations): no Copilot Automations were checked or changed."
else
    err="$(mktemp)"
    if ! listing="$(gh api "$api" --paginate --slurp 2>"$err")"; then
        echo "Couldn't list the Copilot Automations of $repo: $(tr '\n' ' ' <"$err")" >&2
        echo "Nothing was changed. Fix the error and run this again. If this repository has no Copilot Automations (for example, a public repository), run it with --skip-automations." >&2
        rm -f "$err"
        exit 1
    fi
    rm -f "$err"
    for name in "SDD intake" "Assess intake" "SDD spec-conformance review" "SDD review triage" "SDD daily dashboard"; do
        # Prints "<id> <enabled>", or an empty line when the Automation is absent.
        read -r id enabled < <(printf '%s' "$listing" | python3 -c '
import json, sys
name = sys.argv[1]
pages = json.load(sys.stdin)
for page in pages if isinstance(pages, list) else [pages]:
    for item in page.get("automations", []):
        if item["name"] == name:
            enabled = item.get("enabled", not item.get("disabled", False))
            print(item["id"], "true" if enabled else "false")
            sys.exit(0)
print()
' "$name")
        if [ -z "$id" ]; then
            echo "  $name: not present"
            continue
        fi
        if [ "$name" = "SDD daily dashboard" ] && [ "$enabled" = true ]; then
            # Keep the daily digest running in its new home.
            gh variable set SDD_DASHBOARD --repo "$repo" --body on
            echo "  SDD_DASHBOARD=on (the Automation was enabled)"
        fi
        if [ "$delete" = true ]; then
            gh api -X DELETE "$api/$id" --silent
            echo "  $name: deleted"
        else
            gh api -X PATCH "$api/$id" -F enabled=false --silent
            echo "  $name: disabled"
        fi
    done
fi

echo "== Turn on"
gh variable set AGENTIC_WORKFLOWS --repo "$repo" --body on
echo "  AGENTIC_WORKFLOWS=on"
echo
echo "Done. Optional: set the repository variable SDD_DASHBOARD to 'on' for the daily dashboard."
if [ "$delete" = false ]; then
    echo "The Automations are disabled, not deleted. Once the workflows have run well, delete them with --delete-automations."
fi
