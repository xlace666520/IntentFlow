---
description: "Create a machine-readable Engineering Intent after specification and before planning"
---

# Create Engineering Intent

Read the Field Case, Change Proposal, `spec.md`, and current repository. Use
`$ARGUMENTS` only as additional context. Describe permitted software evolution,
not implementation steps.

Run the engine's `intent` subcommand. Repeat list options as needed and pass the
acceptance test as separate `--test-command` array elements:

```text
python .specify/extensions/intentflow/scripts/python/intentflow.py intent --id <EI-NNN> --field-case <FE-NNN> --change-proposal <CP-NNN> --spec specs/<feature>/spec.md --goal <goal> --change-boundary <boundary> --allowed-scope <glob> --protected-scope <glob> --protected-behavior <behavior> --invariant <invariant> --acceptance <criterion> --test-command "{python}" --test-command -m --test-command pytest --field-target "metric == value"
```

`{python}` resolves to the interpreter running the IntentFlow engine. The
resulting `intent.yaml` is the single source of truth. Then continue with
`__SPECKIT_COMMAND_CLARIFY__` and `__SPECKIT_COMMAND_PLAN__`.
