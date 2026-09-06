# Field Case: FE-001

- **ID**: FE-001
- **Context**: Campus activity registration during a high-demand opening.
- **Stakeholders**: Students, activity organizers, campus operations.

## Observed Problem

An activity with capacity 30 accepted 34 registrations under concurrent load.

## Evidence

- Configured capacity: 30
- Observed registrations after concurrent requests: 34
- Reproduced with concurrent enrollment requests

## Current Behavior

Capacity is checked separately from insertion, permitting a race.

## Expected Situation

At most 30 unique students may hold registrations.

## Impact

Organizers cannot honor all accepted registrations.

## Open Questions

Which user-facing message should be shown when capacity is reached?

