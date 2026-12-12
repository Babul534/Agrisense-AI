"""
LLM-driven reasoning agents package for AgriSense AI.

All modules in this package are LLM-driven nodes that exercise judgment, synthesise
multiple inputs, or handle ambiguity. Each reasoning agent orchestrates 1–3 deterministic
tools from app/tools/. Agents call tools; tools never call each other. This distinction
is the core structural design described in Section 2 (Reasoning Agents vs. Tool/Service
Modules) of the architecture document.
"""
