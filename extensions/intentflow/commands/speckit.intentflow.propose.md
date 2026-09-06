---
description: "Gate a Field Case as GO, OBSERVE, or REJECT and prepare the specification handoff"
---

# Create a Change Proposal

Read the referenced Field Case and use `$ARGUMENTS` to make one explicit
decision: `GO`, `OBSERVE`, or `REJECT`. Preserve evidence boundaries.

Run the deterministic engine's `propose` subcommand with all required fields:

```text
python .specify/extensions/intentflow/scripts/python/intentflow.py propose --id <CP-NNN> --field-case <FE-NNN> --problem <problem> --why-change <reason> --expected-outcome <outcome> --in-scope <scope> --out-of-scope <non-scope> --field-success-metric <metric> --constraints <constraints> --decision <GO|OBSERVE|REJECT>
```

Only a `GO` proposal may proceed. For `GO`, give the generated Specification
Handoff to `__SPECKIT_COMMAND_SPECIFY__`; never create an IntentFlow duplicate
of the core specification command.

