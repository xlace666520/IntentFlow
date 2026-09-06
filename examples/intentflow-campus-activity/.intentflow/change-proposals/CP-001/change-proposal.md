# Change Proposal: CP-001

- **Proposal ID**: CP-001
- **Source Field Case**: FE-001
- **Decision**: GO

## Problem Statement

Concurrent enrollment can exceed activity capacity.

## Why Change

Accepted registrations must remain operationally fulfillable.

## Expected Outcome

Concurrent requests never produce more registrations than capacity.

## In Scope

Enrollment concurrency control and regression tests.

## Out of Scope

Authentication and user-facing full-capacity messaging.

## Field Success Metric

`overbooking_rate == 0`

## Specification Handoff

Implement atomic, unique, capacity-bounded enrollment without changing login or
cancellation behavior.

