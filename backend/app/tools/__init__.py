"""
Deterministic tool/service modules package for AgriSense AI.

All modules in this package are deterministic functions — calculations or lookups
with no LLM judgment involved. They are called by the LLM-driven reasoning agents
but never call each other, as defined in the agent/tool separation in Section 2
(Reasoning Agents vs. Tool/Service Modules) of the architecture document.
"""
