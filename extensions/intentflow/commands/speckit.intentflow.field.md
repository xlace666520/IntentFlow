---
description: "Capture field evidence and an observed problem as a Field Case"
---

# Capture a Field Case

Turn `$ARGUMENTS` into a factual Field Case. Separate observation from
interpretation. Do not propose a solution.

Use the next available `FE-NNN` identifier and run:

```text
python .specify/extensions/intentflow/scripts/python/intentflow.py field --id <id> --context <context> --stakeholders <stakeholders> --problem <observed-problem> --evidence <evidence> --current-behavior <behavior> --expected-situation <expected> --impact <impact> --open-questions <questions>
```

Repeat `--evidence` for independent evidence items. Do not use `--force` unless
the user explicitly authorizes replacing the existing Field Case.

Report the created `.intentflow/field-cases/<id>/field-case.md` path.

