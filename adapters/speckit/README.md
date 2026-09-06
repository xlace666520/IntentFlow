# Optional Spec Kit compatibility

V0.1 Extension and Preset remain at extensions/intentflow and presets/intentflow.
They are installed only when users explicitly choose the legacy Spec Kit workflow.
The CLI's shared deterministic scope/metric rules delegate to intentflow_core when available.
Standalone copies of the V0.1 Extension retain their fallback implementation.
V0.2 does not import specify_cli. Formal Spec Kit import/export is reserved for a later version.
