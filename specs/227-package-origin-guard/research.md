# Package origin guard: design decisions

Baseline: `8fdd950e`. Scope follows the [five answers](spec.md#clarifications).
These are design decisions, not evidence that the proposed checks already run.

## Publication boundaries

- **Keep the full guard, add focused checks.** `check_publication.py:71–93`
  already checks the index and runs a bounded `git log --all` search.
  `code/.pre-commit-config.yaml` invokes it unconditionally when that suite
  runs, but does not install hooks. `ci.py:305–360` can run it repeatedly
  in Windows batches, not necessarily at a commit. A clean worktree, cached
  check or tip diff cannot vouch for staged bytes or an intermediate commit.
  Use the active index and actual [pre-push updates](https://git-scm.com/docs/githooks#_pre_push),
  not filenames supplied by a caller or an assumed current branch.
- **Check committed content, not just matching diff lines.** Enumerate
  reachable commits in the relevant range, including side parents. Inspect
  new or changed blob contents relative to the first parent, including merge
  resolutions and roots. A removal is not the introducing commit. Do not
  replace the existing all-ref search with this narrower check.
- **Verify the active hook chain.** The current cloud checkout selects
  `.git/copilot-hooks` with only `prepare-commit-msg`. Setup prepares tools
  before the agent starts; a normal hooks-directory install alone is not
  proof. Check again at session start after redirection. Preserve existing
  hooks; don't replace the agent's hook directory or run the entire lint
  suite as a new checkpoint requirement. A hosted checkpoint that does not
  invoke Git hooks is a blocking integration gap, not a successful trial.

## Generation boundary

- **Change the project working directory.** The locked Reflex implementation
  (`reflex/utils/frontend_skeleton.py`, persisted lockfile path) uses the
  current directory for `reflex.lock` even with a separate web workdir.
  `ci.py:164–211` saves, deletes and rewrites files, then reserializes Bun
  data. The test at `test_static_checks.py:526` only checks the result.
  `smoke.py` restores on both host shutdown paths; management's `conftest.py`
  loads those helpers directly. Neither a later restore nor a lock around
  cooperating writers protects a concurrent reader or contributor.
- **Copy working inputs, not HEAD or a whole checkout.** HEAD misses local
  edits. Copying environments, ignored settings and build caches leaks local
  state and increases path lengths. Preserve relative paths to contracts,
  tools and backend fixtures. Use prepared project interpreters, not linked
  source directories or hard-linked locks. `tests/editor_app.py` starts the
  owned runtime using a sibling backend interpreter; resolve that dependency
  explicitly. Keep port-specific editor builds separate.
- **Keep resolution unchanged.** `ci.py:110–163,214–255` separates local
  hashed installs from offline lock validation. Do not change public lock
  metadata, TLS, CI defaults, local mirror precedence or audit inputs.

## CI scope

- **Isolate refs by checkout, not by filtering findings.** `ci.yml` uses a
  shallow checkout for native checks. A depth-one merge alone misses a
  revert; checkout's ordinary `fetch-depth: 0` fetches all branches and tags
  ([checkout documentation](https://github.com/actions/checkout#fetch-all-history-for-all-tags-and-branches)).
  Use a fresh single-ref, no-tag checkout with complete ancestry for the
  candidate; prove completeness and parent identities before scanning.
  Keep all branches and tags for a separate repository scan. Never delete
  refs in a contributor checkout to manufacture a clean result.
- **Aggregate only the candidate job.** `ci.yml:281–296` rejects any
  non-successful dependency. `test_static_checks.py:854–907` asserts that
  exact set and a Node toolchain for current application jobs. Extend the
  expected set explicitly, without making a Git-only check install Node or
  letting draft selection (#226) or source reuse (#225) skip it.
