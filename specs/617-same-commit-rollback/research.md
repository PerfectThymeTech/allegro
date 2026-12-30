# Research: Going back always means both apps, to the same commit

- **Decision**: state the rule once in *Roll back* and link to it. **Rationale**: a rule in one place can't contradict itself. **Alternatives considered**: repeating it in each guide, rejected because copies can drift apart; making the runtime accept unknown fields, rejected because it is a product change and doesn't help with older images.
- **Decision**: check the text in `code/tools/tests/test_static_checks.py`. **Rationale**: this file already checks *Roll back*. **Alternatives considered**: a test file of its own, rejected because one test doesn't need it.
- **Fact**: the last 12 versions of `code/infra/environments/int/int.tfvars.json` set both apps to the same commit.
