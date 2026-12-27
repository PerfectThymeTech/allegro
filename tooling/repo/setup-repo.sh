#!/usr/bin/env bash
# Configure a GitHub repository for the agentic SDD process. Safe to re-run.
#
# Usage: tooling/repo/setup-repo.sh [owner/repo]
#
# Applies: labels, merge settings, Discussions (Ideas and Q&A), Actions
# workflow permissions and SHA-pinned actions, approval for outside
# collaborators' workflow runs, Copilot code review settings (instructions,
# Adaptive effort), the default-branch and tag rulesets, secret scanning with
# push protection, CodeQL default setup (extended queries), private
# vulnerability reporting, and immutable releases. Some of these need a public
# repository (or a paid plan); when GitHub refuses one, the script says why and
# lists the matching web UI step at the end instead of failing.
# It also sets the repository variables SDD_INTAKE_ASSIGN (how the intakes start
# Copilot; default `auto`), SDD_AUTO_CONTINUE (whether paused implementation
# continues by itself; default `off`) and SDD_TRIAGE (whether review triage
# starts by itself; default `auto`): each from the environment variable of the
# same name when set, else it keeps the current value, else the default. It sets
# GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS (the daily AI limit of each agentic
# workflow) to 15000 when it doesn't exist.
# Requires: gh (authenticated as a repository admin).
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
repo="${1:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}"
manual=()

warn() { echo "  ! $*" >&2; }

# Runs `gh api ARGS...`. On success prints "done"; when GitHub refuses the
# call, prints its reason and records MANUAL_STEP for the summary.
apply() {
    local manual_step="$1" out reason
    shift
    if out="$(gh api "$@" 2>&1)"; then
        echo "  done"
        return 0
    fi
    reason="$(grep -o '"message":"[^"]*"' <<<"$out" | head -n 1 | cut -d'"' -f4 || true)"
    warn "GitHub refused this: ${reason:-$(printf '%s\n' "$out" | tail -n 1)}"
    manual+=("$manual_step")
    return 1
}

echo "Configuring $repo"

echo "== Labels"
while IFS='|' read -r name color description; do
    case "$name" in ''|'#'*) continue ;; esac
    gh label create "$name" --repo "$repo" --color "$color" --description "$description" --force >/dev/null
    echo "  $name"
done < "$here/labels.txt"

echo "== Merge settings (squash only, auto-merge, delete merged branches)"
# Auto-merge and the merge queue are for people: a maintainer selects
# "Merge when ready" (or enables auto-merge) once they decide to merge. Agents
# never merge, enable auto-merge, or enqueue pull requests.
gh repo edit "$repo" \
    --enable-squash-merge --enable-merge-commit=false --enable-rebase-merge=false \
    --delete-branch-on-merge --allow-update-branch --enable-auto-merge >/dev/null
gh api -X PATCH "repos/$repo" \
    -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY >/dev/null

echo "== Discussions: Ideas and Q&A for outside ideas and questions (agents never read them)"
if gh repo edit "$repo" --enable-discussions >/dev/null 2>&1; then
    # GitHub creates its default categories, including Ideas and Q&A, when
    # Discussions are turned on. The API can't create categories.
    # $owner and $name are GraphQL variables, not shell.
    # shellcheck disable=SC2016
    categories="$(gh api graphql -F owner="${repo%/*}" -F name="${repo#*/}" -f query='
        query($owner: String!, $name: String!) { repository(owner: $owner, name: $name) {
          discussionCategories(first: 50) { nodes { slug } } } }' \
        --jq '.data.repository.discussionCategories.nodes[].slug' 2>/dev/null || true)"
    for category in "ideas|Ideas|Open-ended discussion" "q-a|Q&A|Question / Answer"; do
        IFS='|' read -r slug title format <<<"$category"
        if grep -qx "$slug" <<<"$categories"; then
            echo "  $title"
        else
            warn "no '$title' discussion category"
            manual+=("Discussions > Categories: add the '$title' category (format: $format). CONTRIBUTING.md and the issue chooser point outside contributors to it.")
        fi
    done
else
    warn "could not turn on Discussions"
    manual+=("Settings > General > Features: turn on Discussions. GitHub adds the Ideas and Q&A categories that CONTRIBUTING.md and the issue chooser point to.")
fi

echo "== Actions: read-only default token; allow workflows to open pull requests"
gh api -X PUT "repos/$repo/actions/permissions/workflow" \
    -f default_workflow_permissions=read -F can_approve_pull_request_reviews=true

echo "== Actions: require actions pinned to a full-length commit SHA"
# Keeps the repository's enabled state and allowed-actions policy (a new
# repository allows all actions); only adds SHA pinning.
policy="$(gh api "repos/$repo/actions/permissions" --jq '"\(.enabled) \(.allowed_actions)"' 2>/dev/null)" || policy=""
case "$policy" in
    'true all'|'true local_only'|'true selected')
        apply "Settings > Actions > General > Actions permissions: select 'Require actions to be pinned to a full-length commit SHA'." \
            -X PUT "repos/$repo/actions/permissions" \
            -F enabled=true -f allowed_actions="${policy#true }" -F sha_pinning_required=true || true
        ;;
    'false '*)
        warn "GitHub Actions are turned off for this repository; left unchanged"
        manual+=("Settings > Actions > General: allow actions (the SDD checks and the agentic workflows need them), and select 'Require actions to be pinned to a full-length commit SHA'.")
        ;;
    *)
        warn "could not read the Actions policy; left unchanged"
        manual+=("Settings > Actions > General > Actions permissions: select 'Require actions to be pinned to a full-length commit SHA'.")
        ;;
esac

echo "== Actions: require approval for workflow runs from all external contributors"
apply "Settings > Actions > General > 'Approval for running fork pull request workflows from contributors': select 'Require approval for all external contributors' (GitHub offers this setting for public repositories)." \
    -X PUT "repos/$repo/actions/permissions/fork-pr-contributor-approval" \
    -f approval_policy=all_external_contributors || true

echo "== Copilot code review: use repository instructions; adaptive review effort"
if ! gh api -X PATCH "repos/$repo/copilot/code-review/settings" -F custom_instructions_enabled=true >/dev/null 2>&1; then
    warn "could not update Copilot code review settings (needs Copilot code review on this repository)"
    manual+=("Settings > Copilot > Code review: turn on 'Use custom instructions when reviewing pull requests'.")
fi
# Adaptive lets Copilot spend more effort on larger or riskier changes. Its
# maximum (Balanced) has no API; see docs/setup.md#manual-steps (step 9).
if ! gh api -X PATCH "repos/$repo/copilot/code-review/settings" -f review_effort=adaptive >/dev/null 2>&1; then
    warn "could not set the Copilot code review effort"
    manual+=("Settings > Copilot > Code review: set the review effort to 'Adaptive'.")
fi
manual+=("Settings > Copilot > Code review > Maximum review effort: select 'Balanced'. Unlimited Adaptive can pick Max, whose reviews of larger pull requests can run past their credential and get lost (docs/setup.md#manual-steps).")

echo "== Rulesets: the default branch (with the merge queue) and tags"
# Creates or updates the ruleset in FILE (matched by name). If GitHub refuses
# only the merge queue, applies the same ruleset without it.
apply_ruleset() {
    local ruleset_file="$1" ruleset_name id method path done_msg out no_queue
    ruleset_name="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$ruleset_file")"
    id="$(printf '%s' "$existing_rulesets" | python3 -c 'import json,sys; n=sys.argv[1]; print(next((str(r["id"]) for r in json.load(sys.stdin) if r["name"]==n), ""))' "$ruleset_name")"
    if [ -n "$id" ]; then
        method=PUT; path="repos/$repo/rulesets/$id"; done_msg="updated '$ruleset_name' ($id)"
    else
        method=POST; path="repos/$repo/rulesets"; done_msg="created '$ruleset_name'"
    fi
    if out="$(gh api -X "$method" "$path" --input "$ruleset_file" 2>&1)"; then
        echo "  $done_msg"
    elif grep -q '"merge_queue"' "$ruleset_file" && grep -qiE 'merge[ _]queue' <<<"$out"; then
        # GitHub offers merge queues for organization-owned public repositories
        # and for private ones on GitHub Enterprise Cloud. Only when GitHub
        # refuses the queue itself, apply the same ruleset without it.
        warn "GitHub refused the merge queue: $(grep -o '"message":"[^"]*"' <<<"$out" | head -n 1 | cut -d'"' -f4 || true)"
        no_queue="$(mktemp)"
        python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["rules"]=[r for r in d["rules"] if r["type"]!="merge_queue"]; json.dump(d,sys.stdout)' "$ruleset_file" >"$no_queue"
        gh api -X "$method" "$path" --input "$no_queue" >/dev/null
        rm -f "$no_queue"
        echo "  $done_msg, without the merge queue"
        manual+=("Merge queue: GitHub offers it for organization-owned public repositories and for private ones on GitHub Enterprise Cloud, so the ruleset was applied without it. Without a queue, merge with 'Squash and merge' or enable auto-merge on the pull request.")
    else
        # Any other failure (for example a transient error) leaves the enforced
        # ruleset unchanged.
        warn "GitHub refused the ruleset '$ruleset_name', which was left unchanged: $(grep -o '"message":"[^"]*"' <<<"$out" | head -n 1 | cut -d'"' -f4 || tail -n 1 <<<"$out")"
        manual+=("Ruleset: GitHub refused '$ruleset_name', so it was left as it was. Run this script again, or import $ruleset_file under Settings > Rules > Rulesets.")
    fi
}
# Only repository-owned rulesets are editable; 100 covers the repository limit of 75.
if existing_rulesets="$(gh api "repos/$repo/rulesets?includes_parents=false&per_page=100" 2>/dev/null)"; then
    apply_ruleset "$here/rulesets/main.json"
    # Only repository admins create, move, or delete tags (and so releases).
    apply_ruleset "$here/rulesets/tags.json"
else
    warn "rulesets are not available for this repository on its current plan"
    manual+=("Rulesets need a public repository or GitHub Pro/Team for private ones. After upgrading, re-run this script to require the 'SDD gates', 'Harness checks', 'Dependency review', and 'Project checks' checks, resolved review threads, squash merges, and automatic Copilot code review on the default branch. Or create it by hand: Settings > Rules > Rulesets > New ruleset > Import a ruleset, and choose tooling/repo/rulesets/main.json.")
    manual+=("Until then, request Copilot code review on each pull request (Reviewers > Copilot, or: gh pr edit <n> --add-reviewer @copilot). The SDD spec-conformance review workflow also requests it.")
fi

echo "== Security: secret scanning and push protection"
if apply "Settings > Advanced Security: turn on 'Secret Protection' (secret scanning) and 'Push protection'. Both are free for public repositories; private repositories need GitHub Secret Protection." \
    -X PATCH "repos/$repo" --input - <<'JSON'
{"security_and_analysis": {"secret_scanning": {"status": "enabled"}, "secret_scanning_push_protection": {"status": "enabled"}}}
JSON
then
    # The call can succeed without changing anything the plan doesn't allow.
    state="$(gh api "repos/$repo" --jq '[.security_and_analysis.secret_scanning.status, .security_and_analysis.secret_scanning_push_protection.status] | map(. // "unavailable") | join(" ")')"
    if [ "$state" != "enabled enabled" ]; then
        warn "secret scanning and push protection are '$state'"
        manual+=("Settings > Advanced Security: turn on 'Secret Protection' (secret scanning) and 'Push protection' (currently: $state).")
    fi
fi

echo "== Security: CodeQL code scanning (default setup, extended queries)"
apply "Settings > Advanced Security > Code scanning > CodeQL analysis: select 'Set up' > 'Default', then 'Edit' > Query suites: 'Extended'. Free for public repositories; private repositories need GitHub Code Security." \
    -X PATCH "repos/$repo/code-scanning/default-setup" -f state=configured -f query_suite=extended || true

echo "== Security: private vulnerability reporting (SECURITY.md points here)"
apply "Settings > Advanced Security: turn on 'Private vulnerability reporting', so that SECURITY.md's 'Report a vulnerability' link works." \
    -X PUT "repos/$repo/private-vulnerability-reporting" || true

echo "== Releases: immutable (tag and assets can't change after publishing)"
# Applies to releases published from now on; earlier releases stay mutable.
apply "Settings > General > Releases: turn on 'Enable release immutability'." \
    -X PUT "repos/$repo/immutable-releases" || true

# Sets a repository variable with two allowed values: from the environment
# variable of the same name when set, else it keeps the current value, else the
# default. Values match case-insensitively, as the workflows read them.
configure_choice_variable() {
    local name="$1" default="$2" other="$3" current wanted
    wanted="${!name:-}"
    # A failed lookup is not evidence that the setting is absent.
    if ! current="$(gh api --paginate "repos/$repo/actions/variables?per_page=100" \
        --jq ".variables[] | select(.name == \"$name\") | .value" 2>/dev/null)"; then
        if [ -z "$wanted" ]; then
            warn "couldn't read the $name variable; left unchanged"
            return 1
        fi
        warn "couldn't read the $name variable; using the explicit override"
        current=""
    fi
    wanted="${wanted:-${current:-$default}}"
    local lower
    lower="$(printf '%s' "$wanted" | tr '[:upper:]' '[:lower:]')"
    if [ "$lower" != "$default" ] && [ "$lower" != "$other" ]; then
        warn "$name must be '$default' or '$other', not '$wanted'; using '$default'"
        wanted="$default"
    fi
    if [ "$current" = "$wanted" ]; then
        echo "  $wanted (unchanged)"
        return 0
    fi
    if gh variable set "$name" --repo "$repo" --body "$wanted" >/dev/null; then
        echo "  $wanted"
        return 0
    fi
    warn "couldn't set the $name variable"
    return 1
}

echo "== Intake assignment (repository variable SDD_INTAKE_ASSIGN)"
# auto: the SDD and Assess intakes assign Copilot themselves (the model's
# default effort). manual: they check the issue, then ask a maintainer to assign
# Copilot from the issue with the agent, model, and effort
# (docs/setup.md#intake-assignment).
configure_choice_variable SDD_INTAKE_ASSIGN auto manual || \
    manual+=("Settings > Secrets and variables > Actions > Variables: set SDD_INTAKE_ASSIGN to 'auto' or 'manual' (docs/setup.md#intake-assignment).")

echo "== Automatic continuation (repository variable SDD_AUTO_CONTINUE)"
# off: a paused implementation waits for a person's `@copilot continue`. on:
# the triage sweep posts it with GH_AW_AGENT_TOKEN when a Copilot session ends
# with agent work left, up to 8 times per approval
# (docs/setup.md#automatic-continuation).
configure_choice_variable SDD_AUTO_CONTINUE off on || \
    manual+=("Settings > Secrets and variables > Actions > Variables: set SDD_AUTO_CONTINUE to 'off' or 'on' (docs/setup.md#automatic-continuation).")

echo "== Review triage (repository variable SDD_TRIAGE)"
# auto: triage starts after each review. on-request: only `sdd:re-triage`
# starts it (docs/setup.md#review-triage-on-request).
configure_choice_variable SDD_TRIAGE auto on-request || \
    manual+=("Settings > Secrets and variables > Actions > Variables: set SDD_TRIAGE to 'auto' or 'on-request' (docs/setup.md#review-triage-on-request).")

echo "== Daily AI limit (repository variable GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS)"
# gh-aw's own default, 5,000 credits per workflow in 24 hours, stops review
# triage on a busy day (docs/setup.md#daily-ai-credit-budget).
limit=GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS
read_limit() {
    gh api --paginate "repos/$repo/actions/$1?per_page=100" \
        --jq ".variables[] | select(.name == \"$limit\") | \"  \(.value) (unchanged)\"" 2>/dev/null
}
configure_daily_ai_limit() {
    local current owner_type
    if ! current="$(read_limit variables)"; then
        warn "couldn't read the $limit variable; left unchanged"
        return 1
    fi
    if [ -z "$current" ]; then
        owner_type="$(gh api "repos/$repo" --jq '.owner.type' 2>/dev/null)" || owner_type=""
        case "$owner_type" in
            User) ;; # A personal repository cannot inherit organization variables.
            Organization)
                if ! current="$(read_limit organization-variables)"; then
                    warn "couldn't read the organization $limit variable; left unchanged"
                    return 1
                fi
                ;;
            *)
                warn "couldn't verify the repository owner type; left unchanged"
                return 1
                ;;
        esac
    fi
    if [ -n "$current" ]; then
        printf '%s\n' "$current"
    elif gh api -X POST "repos/$repo/actions/variables" -f name="$limit" -f value=15000 >/dev/null; then
        echo "  15000"
    else
        warn "couldn't create the $limit variable"
        return 1
    fi
}
configure_daily_ai_limit || \
    manual+=("Settings > Secrets and variables > Actions > Variables: check for a repository or inherited $limit before setting a repository default (docs/setup.md#daily-ai-credit-budget).")

echo "== Template history: the template's own features and assessments"
# A repository created from the template inherits the template's specs/NNN-*
# and .specify/assessments/NNN-* directories. Issue numbers restart at 1, and
# the agents map issue #N to specs/NNN-*, so your issue #37 would resume the
# template's feature 037. Flag every directory that also exists in the
# template (your own features never match by name).
root="${SETUP_REPO_ROOT:-$(cd "$here/../.." && pwd)}"
if ! template="$(gh repo view "$repo" --json templateRepository \
    --jq 'if .templateRepository then "\(.templateRepository.owner.login)/\(.templateRepository.name)" else "" end' 2>/dev/null)"; then
    warn "couldn't tell whether $repo was created from a template"
    manual+=("If this repository was created from a template, check that specs/ and .specify/assessments/ hold no directories copied from it, and remove any (docs/setup.md#use-this-baseline-in-a-new-repository).")
elif [ -z "$template" ]; then
    echo "  not created from a template"
else
    copied=()
    unverified=()
    for dir in specs .specify/assessments; do
        # A 404 means the template has no such directory; any other failure
        # means its history couldn't be checked.
        if ! names="$(gh api "repos/$template/contents/$dir" --jq '.[] | select(.type == "dir") | .name' 2>&1)"; then
            grep -q 'HTTP 404' <<<"$names" || unverified+=("$dir")
            continue
        fi
        while IFS= read -r name; do
            if [ -n "$name" ] && [ -d "$root/$dir/$name" ]; then copied+=("$dir/$name"); fi
        done <<<"$names"
    done
    if [ "${#copied[@]}" -gt 0 ]; then
        warn "${#copied[@]} feature or assessment directories came from $template"
        manual+=("Remove the template's feature history (docs/setup.md#use-this-baseline-in-a-new-repository): git rm -r ${copied[*]}, then commit in an sdd:exempt pull request. Otherwise issue #N in this repository resumes the template's specs/NNN-* directory.")
    fi
    if [ "${#unverified[@]}" -gt 0 ]; then
        warn "couldn't read ${unverified[*]} in $template, so its history wasn't checked"
        manual+=("Check that ${unverified[*]} holds no directories copied from $template, and remove any (docs/setup.md#use-this-baseline-in-a-new-repository).")
    elif [ "${#copied[@]}" -eq 0 ]; then
        echo "  none left from $template"
    fi
fi

manual+=("Settings > Copilot > Cloud agent: turn off 'Require approval for workflow runs' on Copilot pull requests so the 'SDD gates' and 'CI' checks run without a manual click. Keep it on if outside collaborators can trigger the agent. Copilot code review's events stay held either way; the SDD triage sweep starts review triage for them.")
manual+=("Optional, per person: Agent Merge lets Copilot fix failed checks and merge conflicts on a pull request (merge box > 'Watch and fix', or Settings > Copilot > Cloud > 'Enable Agent Merge automatically for pull requests I create'). Its AI credits are billed to whoever enables it. For the per-pull-request REST API, see docs/process.md, stage 9.")
manual+=("Settings > Copilot > Cloud agent > Internet access: add any package registries that your stack needs to the firewall allowlist.")
manual+=("Secrets: create COPILOT_GITHUB_TOKEN and GH_AW_AGENT_TOKEN (fine-grained PATs, as repository secrets or as organization secrets shared with this repository; see docs/setup.md#secrets-for-the-agentic-workflows), then run tooling/repo/enable-agentic-workflows.sh to turn the agentic workflows on. Set the variable SDD_DASHBOARD=on for the daily dashboard.")
manual+=("GitHub Mobile: turn on notifications for Copilot sessions, and save the issue filter 'is:open label:sdd:needs-input' to see what is waiting on you.")
manual+=("Optional, for public repositories: Settings > Moderation options > Code review limits: 'Limit to users explicitly granted read or higher access' hides reviews from strangers (they don't count toward merging anyway). The automated reviewers post comment reviews, so they work with or without it (docs/setup.md#manual-steps).")

echo
echo "== Manual steps (not performed by this script)"
for step in "${manual[@]}"; do
    echo "  - $step"
done
