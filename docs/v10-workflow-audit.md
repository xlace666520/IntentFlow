# IntentFlow V1.0 workflow audit

Audit baseline: `465d4e6f` (V0.2). This audit precedes the V1.0 UI changes.

| V0.2 page/action | Input | Output | Gate | Trace gap |
| --- | --- | --- | --- | --- |
| Project | Form, optional repository | Project, optional raw Evidence | Repository validated when present | Source mode, branch/base and benchmark identity were not modeled |
| Project Understanding | Manually selected context | Context artifact | Schema + human checklist | Repository/material input was captured, but sources were user-selected |
| Problem & Evidence | Manually selected Evidence | Problem | At least one Evidence + schema + checklist | Supporting Evidence was only an artifact edge, with no workflow contract |
| Requirements & Specification | Manually selected Problem | ChangeProposal, Requirement, Specification | Confirmed Problem; proposal `GO` for specification | Project Context and supporting evidence were not auto-assembled |
| Engineering Intent | Manually selected Specification | EngineeringIntent | Specification + schema + checklist | Repository Context and related Evidence were not auto-assembled |
| Manual Change | Manually selected EngineeringIntent | ChangeRecord | Repository + intent | No unified workflow readiness response |
| Verification | ChangeRecord + final ref | Verification | Immutable commits, Git diff and real tests | Three displayed levels; no clause-to-evidence matrix |
| Runtime & Outcome | Manually selected Verification and After evidence | EngineeringEvaluation, optional CandidateProblem | Numeric Core comparison + checklist | Inputs were repeatedly selected; next action was not a first-class step |

Cross-cutting findings:

- `SkillRun.suggestion` mixed an AI candidate with workflow execution state.
- Project-level AI settings and secret references did not exist.
- There was no `BenchmarkProjectManifest` or visible/evaluation-only split.
- V0.2 stored valid provenance edges, but readiness and transitions were implicit in UI buttons.
- Manual mode completed the lifecycle; optional LLM configuration existed only through process environment variables.

V1.0 migration direction:

1. Define eight workflow contracts and compute readiness in Core.
2. Build each skill input from confirmed predecessors and their evidence graph.
3. Add explicit `AI_SUGGESTION` persistence and lifecycle states.
4. Store safe project AI metadata separately from local secret material.
5. Split benchmark manifests into visible context and research-only storage.
6. Emit a four-level deterministic verification evidence matrix.
7. Present the same contract, gates, inputs and outputs in one Workflow Workspace.
