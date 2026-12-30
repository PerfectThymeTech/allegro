# Quickstart: verify the default voice texts

Run the commands from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic
data.

1. The regression. Before the fix it fails, because the default texts still have the old
   language rule:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_prompts.py -k keeps_the_callers_language
   ```

2. All rules of the default texts, and the equal copies:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_prompts.py tests/unit/test_default_voice_rules.py
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py
   ```

3. Size and unchanged parts, compared with `main` before the merge. Each growth is at most
   25 percent, and the last line says `unchanged: True`:

   ```bash
   git show origin/main:code/backend/src/caller_runtime/services/modality_defaults.py > /tmp/old_defaults.py
   python3 - <<'PY'
   import runpy

   old = runpy.run_path("/tmp/old_defaults.py")
   new = runpy.run_path("code/backend/src/caller_runtime/services/modality_defaults.py")
   for name in ("VOICE_INSTRUCTIONS", "VOICE_PLATFORM_RULES"):
       before, after = (len(texts[name].encode()) for texts in (old, new))
       print(f"{name}: {before} -> {after} bytes, {after / before - 1:+.1%}")


   def kept(texts):
       voice, text_rules = texts["VOICE_INSTRUCTIONS"], texts["TEXT_PLATFORM_RULES"]
       return (
           voice.partition("Personality and speaking style:")[0],
           voice.partition("Delegation policy:")[2],
           text_rules.replace(texts["LANGUAGE_RULE"], ""),
           texts["PROGRESS_RULES"],
           texts["HANDOVER_RULES"],
       )


   print("unchanged:", kept(old) == kept(new))
   PY
   ```

4. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

5. After the deployment to `int`, and before the release: repeat the 20 calls of runs 20 and
   21 and compare them with SC-003 of the [spec](spec.md). Link the result in the pull
   request or the release record, and note whether the change of issue #582 was deployed too.
