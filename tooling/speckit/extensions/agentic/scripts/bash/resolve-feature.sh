#!/usr/bin/env bash
# Resolve the active SDD feature directory for this checkout and persist it to
# .specify/feature.json so core Spec Kit scripts work in a fresh session
# (cloud agent, new laptop, Codespace) where the gitignored pointer is missing.
#
# Resolution order:
#   1. SPECIFY_FEATURE_DIRECTORY (explicit override)
#   2. ISSUE_NUMBER env var        -> specs/<printf %03d ISSUE>-*
#   3. Branch name "<NNN>-slug"    -> specs/<NNN>-*  (local/IDE branches)
#   4. Spec dirs changed on this branch vs the default branch (cloud agent
#      branches such as copilot/...), restricted to the NNN from 2 or 3
#   5. .specify/feature.json, then the single feature whose gates.md has not
#      converged. Used only when neither 2 nor 3 names a feature, so a stale
#      pointer never overrides an explicit issue or branch.
#
# Usage: resolve-feature.sh [--json] [--hook] [--quiet]
#   --hook   never fail (for runtime events); print a one-line context summary
set -u

JSON=false
HOOK=false
QUIET=false
for arg in "$@"; do
    case "$arg" in
        --json) JSON=true ;;
        --hook) HOOK=true ;;
        --quiet) QUIET=true ;;
        -h|--help)
            awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit 0 ;;
    esac
done

fail() {
    if [ "$HOOK" = true ]; then exit 0; fi
    echo "Error: $1" >&2
    exit 1
}

REPO_ROOT="${SPECIFY_INIT_DIR:-}"
if [ -z "$REPO_ROOT" ]; then
    REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
fi
cd "$REPO_ROOT" || fail "cannot enter repository root $REPO_ROOT"

BRANCH="$(git branch --show-current 2>/dev/null || true)"
FEATURE_DIR=""
SOURCE=""

unique_match() {
    # Prints the single directory matching the glob in $1, if exactly one exists.
    local matches=()
    local d
    for d in $1; do
        [ -d "$d" ] && matches+=("$d")
    done
    if [ "${#matches[@]}" -eq 1 ]; then
        printf '%s' "${matches[0]%/}"
    fi
}

if [ -n "${SPECIFY_FEATURE_DIRECTORY:-}" ]; then
    FEATURE_DIR="${SPECIFY_FEATURE_DIRECTORY%/}"
    SOURCE="env"
fi

# The feature number this session is explicitly about, if any.
WANT=""
WANT_SOURCE=""
if [ -n "${ISSUE_NUMBER:-}" ]; then
    WANT="$(printf '%03d' "$((10#${ISSUE_NUMBER#\#}))" 2>/dev/null || true)"
    WANT_SOURCE="issue"
elif [ -n "$BRANCH" ]; then
    leaf="${BRANCH##*/}"
    WANT="$(printf '%s' "$leaf" | sed -n 's/^\([0-9]\{8\}-[0-9]\{6\}\)-.*/\1/p')"
    if [ -z "$WANT" ]; then
        WANT="$(printf '%s' "$leaf" | sed -n 's/^\([0-9]\{3,\}\)-.*/\1/p')"
    fi
    WANT_SOURCE="branch"
fi

if [ -z "$FEATURE_DIR" ] && [ -n "$WANT" ]; then
    FEATURE_DIR="$(unique_match "specs/${WANT}-*/")"
    [ -n "$FEATURE_DIR" ] && SOURCE="$WANT_SOURCE"
fi

if [ -z "$FEATURE_DIR" ]; then
    default_ref="$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null || true)"
    [ -z "$default_ref" ] && default_ref="origin/main"
    if git rev-parse --verify --quiet "$default_ref" >/dev/null 2>&1; then
        base="$(git merge-base HEAD "$default_ref" 2>/dev/null || true)"
        if [ -n "$base" ]; then
            changed="$( { git diff --name-only "$base" -- specs/ 2>/dev/null; git ls-files --others --exclude-standard -- specs/ 2>/dev/null; } \
                | awk -F/ 'NF>2 {print $1"/"$2}' | sort -u)"
            if [ -n "$changed" ] && [ "$(printf '%s\n' "$changed" | wc -l | tr -d ' ')" = "1" ] && [ -d "$changed" ]; then
                if [ -z "$WANT" ] || [ "${changed#specs/"${WANT}"-}" != "$changed" ]; then
                    FEATURE_DIR="$changed"
                    SOURCE="branch-diff"
                fi
            fi
        fi
    fi
fi

if [ -z "$FEATURE_DIR" ] && [ -z "$WANT" ] && [ -f .specify/feature.json ]; then
    candidate="$(sed -n 's/.*"feature_directory"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' .specify/feature.json | head -n1)"
    if [ -n "$candidate" ] && [ -d "$candidate" ]; then
        FEATURE_DIR="${candidate%/}"
        SOURCE="feature.json"
    fi
fi

if [ -z "$FEATURE_DIR" ] && [ -z "$WANT" ] && [ -d specs ]; then
    open_dirs=()
    for ledger in specs/*/gates.md; do
        [ -f "$ledger" ] || continue
        if ! grep -qE '^converge:[[:space:]]*converged[[:space:]]*$' "$ledger"; then
            open_dirs+=("$(dirname "$ledger")")
        fi
    done
    if [ "${#open_dirs[@]}" -eq 1 ]; then
        FEATURE_DIR="${open_dirs[0]}"
        SOURCE="open-ledger"
    fi
fi

if [ -z "$FEATURE_DIR" ]; then
    if [ "$JSON" = true ] && [ "$HOOK" = false ]; then
        printf '{"FEATURE_DIR":"","FEATURE_ID":"","ISSUE":"","BRANCH":"%s","SOURCE":"none"}\n' "$BRANCH"
    fi
    fail "no active feature found. Start one with /speckit-agentic-start <issue-number>, or set SPECIFY_FEATURE_DIRECTORY."
fi

FEATURE_ID="$(basename "$FEATURE_DIR")"
ISSUE="$(printf '%s' "$FEATURE_ID" | sed -n 's/^\([0-9]\{3,7\}\)-.*/\1/p')"
if [ -n "$ISSUE" ] && ! printf '%s' "$FEATURE_ID" | grep -qE '^[0-9]{8}-[0-9]{6}-'; then
    ISSUE="$((10#$ISSUE))"
else
    ISSUE=""
fi

case "${SPECIFY_FEATURE_NO_PERSIST:-}" in
    1|true|TRUE|True) ;;
    *)
        if [ -d .specify ]; then
            printf '{\n  "feature_directory": "%s"\n}\n' "$FEATURE_DIR" > .specify/feature.json
        fi
        ;;
esac

if [ "$HOOK" = true ]; then
    summary="Active SDD feature: $FEATURE_DIR"
    [ -n "$ISSUE" ] && summary="$summary (issue #$ISSUE)"
    if [ -f "$FEATURE_DIR/gates.md" ] && command -v python3 >/dev/null 2>&1; then
        gates="$(dirname "$0")/../python/gates.py"
        phase="$(python3 "$gates" phase --feature-dir "$FEATURE_DIR" 2>/dev/null | sed -n 's/.*"phase": "\([a-z]*\)".*/\1/p')"
        [ -n "$phase" ] && summary="$summary; phase: $phase"
        if grep -qE '^awaiting:[[:space:]]*human' "$FEATURE_DIR/gates.md"; then
            summary="$summary; waiting on human answers in $FEATURE_DIR/questions.md"
        fi
    fi
    echo "$summary. Run /speckit-agentic-status for details or /speckit-agentic-start to continue."
    exit 0
fi

if [ "$JSON" = true ]; then
    printf '{"FEATURE_DIR":"%s","FEATURE_ID":"%s","ISSUE":"%s","BRANCH":"%s","SOURCE":"%s"}\n' \
        "$FEATURE_DIR" "$FEATURE_ID" "$ISSUE" "$BRANCH" "$SOURCE"
elif [ "$QUIET" = false ]; then
    echo "FEATURE_DIR: $FEATURE_DIR"
    echo "FEATURE_ID:  $FEATURE_ID"
    echo "ISSUE:       ${ISSUE:-none}"
    echo "BRANCH:      $BRANCH"
    echo "SOURCE:      $SOURCE"
fi
