# Optional Spec Kit compatibility

V0.1 Extension and Preset remain at extensions/intentflow and presets/intentflow.
They are installed only when users explicitly choose the legacy Spec Kit workflow.
The CLI's shared deterministic scope/metric rules delegate to intentflow_core when available.
Standalone copies of the V0.1 Extension retain their fallback implementation.
The Web workbench does not import specify_cli. V2 adds a bounded Markdown bridge
in this adapter, without changing the upstream CLI or its templates.

The bridge exports the current confirmed engineering objects in one
`INTENTFLOW MANAGED` JSON section. Text outside that section is preserved.
An edited managed section cannot be silently overwritten by export. Import
validates the source project and baseline and creates a candidate for human
review; it never immediately overwrites confirmed revisions.

Supported objects: finite business rules, Python code/test references and
architecture constraints. This is not a parser for all natural-language
Spec Kit specifications, plans or tasks, nor a hidden-evaluation export.
