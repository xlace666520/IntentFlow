---
description: "Evaluate runtime evidence, the effect gap, and the next change"
---

# Review Field Outcome

Run only after implementation, convergence, intent verification, and collection
of new runtime evidence. Keep Implementation Result separate from Field Outcome.

Store numeric runtime metrics in a YAML mapping, then run:

```text
python .specify/extensions/intentflow/scripts/python/intentflow.py outcome --intent specs/<feature>/intent.yaml --verification .intentflow/verifications/<EI-NNN>.md --runtime-evidence .intentflow/runtime-evidence/<file>.yaml --next-proposal-id <CP-NNN>
```

If runtime evidence contains a non-empty `new_issue`, the engine chooses
`ADJUST` and creates the next Change Proposal handoff. Otherwise it chooses
`CLOSE` when implementation and the original field target both pass, or
`OBSERVE` when more evidence is required.

