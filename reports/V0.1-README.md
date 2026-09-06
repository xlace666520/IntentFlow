# IntentFlow

## Evidence → Intent → Change → Evidence

IntentFlow is an FDE (Forward Deployed Engineering) and IDE
(Intent-Driven Engineering) control and verification layer for software
development agents.

IntentFlow is based on and extends the official
[GitHub Spec Kit](https://github.com/github/spec-kit). It preserves Spec Kit's
Spec-Driven Development workflow and upstream Git history; it does not create a
parallel software-engineering platform.

## The three layers

- **FDE decides why software should change and whether the field outcome really improved.**
  It owns Field Evidence, Field Cases, Change Proposals, Runtime Evidence,
  Outcome Reviews, and the next change.
- **Spec-Driven Development defines what the software should do.** IntentFlow
  reuses Spec Kit's `specify → clarify → plan → tasks → analyze → implement →
  converge` workflow and its `spec.md`, `plan.md`, and `tasks.md` artifacts.
- **IDE controls how an agent may evolve the software for the current spec.**
  Its source of truth is `intent.yaml`: allowed and protected scope, protected
  behavior, invariants, acceptance evidence, and field targets.

```text
Field Evidence → Change Proposal → Specification → Engineering Intent
      → Plan → Tasks → Agent Implementation → Intent Verification
      → Runtime Evidence → Outcome Review → Next Change
```

## What V0.1 adds

The `extensions/intentflow` Extension contributes exactly five workflow
commands and a deterministic Python engine:

1. `field` creates `.intentflow/field-cases/<FE-ID>/field-case.md`.
2. `propose` creates a `GO | OBSERVE | REJECT` Change Proposal and an explicit
   handoff to the original Spec Kit `specify` command.
3. `intent` creates machine-readable `specs/<feature>/intent.yaml`.
4. `verify` checks the Git diff, protected scope, acceptance-test return code,
   and artifact traceability, producing `PASS | PASS_WITH_WARNING | REJECT`.
5. `outcome` separates Implementation Result from Field Outcome, evaluates the
   effect gap, and creates the next Change Proposal when runtime evidence finds
   a new issue.

The `presets/intentflow` Preset uses Spec Kit's `append` composition strategy to
add traceability references to the existing spec, plan, and tasks templates.
It does not copy the full Engineering Intent into those artifacts.

## Quick Start with Trae

On Windows, double-click `start-intentflow.cmd`. It creates a Python virtual
environment, installs this checkout, prepares `Desktop\IntentFlowWorkspace`,
installs the Extension and Preset, validates all five Trae skills, and opens
Trae when the application can be found. To choose another workspace or only
prepare it without opening Trae:

```powershell
.\start-intentflow.cmd -ProjectPath C:\work\my-project
.\start-intentflow.cmd -ProjectPath C:\work\my-project -NoLaunch
.\start-intentflow.cmd -ProjectPath C:\work\my-project -TraePath "C:\path\to\Trae.exe"
```

The equivalent manual setup is:

Use a checkout of this repository and its installed `specify` CLI:

```powershell
# 1. Initialize the project using Spec Kit's official Trae integration
specify init --here --integration trae --ignore-agent-tools --script py

# 2. Install the IntentFlow Extension from this checkout
specify extension add --dev C:\path\to\intentflow\extensions\intentflow

# 3. Install the IntentFlow Preset
specify preset add --dev C:\path\to\intentflow\presets\intentflow
```

Trae uses skills, so dotted command names are rendered with hyphens:

```text
1.  /speckit-intentflow-field
2.  /speckit-intentflow-propose
3.  /speckit-specify
4.  /speckit-intentflow-intent
5.  /speckit-clarify            (optional)
6.  /speckit-plan
7.  /speckit-tasks
8.  /speckit-analyze            (optional)
9.  /speckit-implement
10. /speckit-converge
11. /speckit-intentflow-verify
12. /speckit-intentflow-outcome
```

The equivalent canonical Extension command names are
`speckit.intentflow.field`, `.propose`, `.intent`, `.verify`, and `.outcome`.

## Deterministic verification

`intentflow.py verify` uses `git diff --name-only <baseline>` and glob rules
from `intent.yaml`. A changed file matching `backend/auth/**`, for example,
produces `PROTECTED_SCOPE_VIOLATION`, a `REJECT` report, and exit code 1 without
asking a language model to interpret the violation. Acceptance commands are
stored as an argument list and run with `shell=False`.

## Executable demo

[`examples/intentflow-campus-activity`](examples/intentflow-campus-activity)
contains a tested campus enrollment service, FE-001, CP-001, a normal Spec Kit
artifact set, EI-001, runtime evidence, an outcome review path, and CP-002.
Its capacity is 30; concurrent requests are proven not to exceed 30, while auth
and cancellation behavior remain protected.

## Development

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\specify.exe --help
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m pytest tests\extensions\intentflow -v
```

See the original [DEVELOPMENT.md](DEVELOPMENT.md), [AGENTS.md](AGENTS.md), and
Spec Kit documentation in [`docs/`](docs/). Future integration: WorkBuddy.
V0.1 intentionally defines no WorkBuddy API or adapter.

## Upstream and license

The official remote is retained as `upstream`; IntentFlow changes live on the
`intentflow-v0.1` development branch. Core Spec Kit CLI, parser, templates, and
integration infrastructure are not modified by V0.1.

The original Spec Kit [MIT License](LICENSE), notices, contribution documents,
and upstream history are preserved.
