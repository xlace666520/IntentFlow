---
description: "Verify the Git diff and tests against Engineering Intent"
---

# Verify Engineering Intent

Run after implementation and convergence. This is not a general code review.
It answers whether the actual change conforms to `intent.yaml`.

Identify the correct pre-implementation Git baseline, then run:

```text
python .specify/extensions/intentflow/scripts/python/intentflow.py verify --intent specs/<feature>/intent.yaml --baseline <git-ref>
```

Never suppress a `PROTECTED_SCOPE_VIOLATION`. The command writes
`.intentflow/verifications/<EI-NNN>.md` and returns non-zero for `REJECT`.
Evidence must include changed files, the test return code, and traceability.

