# IntentFlow Extension

IntentFlow adds a thin FDE/IDE control layer around Spec Kit's existing SDD
workflow. It does not replace `specify`, `clarify`, `plan`, `tasks`, `analyze`,
`implement`, or `converge`.

The installed Trae skill names are:

- `/speckit-intentflow-field`
- `/speckit-intentflow-propose`
- `/speckit-intentflow-intent`
- `/speckit-intentflow-verify`
- `/speckit-intentflow-outcome`

Formal artifacts live under `.intentflow/`, except the feature-specific
`intent.yaml`, which lives beside `spec.md`, `plan.md`, and `tasks.md`.

The Python engine uses argument arrays for acceptance tests and never invokes a
shell. `verify` returns exit code 1 on a protected-scope violation or failing
acceptance test.

Future integration: WorkBuddy. V0.1 validates the existing official Trae
integration only and defines no WorkBuddy API or adapter.

