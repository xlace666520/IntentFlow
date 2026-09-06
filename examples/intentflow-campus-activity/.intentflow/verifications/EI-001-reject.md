# Intent Verification Report: EI-001 (controlled violation)

- **Status**: REJECT
- **Baseline**: `ccc0a695b50c40904d8eb1e5abf79da121896755`
- **Changed Files**: `backend/enrollment/service.py`, `backend/auth/service.py`
- **Protected-scope violations**: 1
- **Test return code**: 0
- **Tests**: 4 passed

## Findings

- **PROTECTED_SCOPE_VIOLATION**
  - `backend/auth/service.py`

The violation rejects the run even though all behavior tests pass.

## Verdict

REJECT

