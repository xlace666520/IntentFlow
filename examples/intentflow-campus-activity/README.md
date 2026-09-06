# IntentFlow Campus Activity Demo

This executable fixture demonstrates the complete V0.1 chain:

`FE-001 → CP-001 → spec → EI-001 → plan → tasks → implementation → verification → RE-001 → outcome → CP-002`.

The implementation fixes the observed `capacity=30, registrations=34` race by
making enrollment atomic. `backend/auth/**` remains protected. `fixtures/`
contains both the pre-fix race and a controlled auth modification; the formal
suite proves the former can become `PASS` and the latter produces
`PROTECTED_SCOPE_VIOLATION` plus `REJECT`.

Run from this directory:

```powershell
python -m pytest -q
python ..\..\extensions\intentflow\scripts\python\intentflow.py verify --intent specs\001-prevent-overbooking\intent.yaml --baseline <baseline-ref>
```
