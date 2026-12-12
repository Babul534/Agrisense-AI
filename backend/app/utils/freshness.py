"""
Data freshness and staleness helper utilities for AgriSense AI.

Implements the TTL (time-to-live) and staleness checking logic specified in Section 7
(Data Freshness & Staleness Handling) of the architecture document. Every tool output
carries a data_freshness envelope:
  { value, fetched_at, ttl_seconds, is_stale }

This module provides helper functions to compute is_stale from fetched_at and
ttl_seconds, apply source-specific TTLs (e.g., weather = 3600s, Agmarknet = 86400s,
government schemes = 30 days, soil test = stale if tested_on > 60 days ago), and
attach freshness metadata to tool output dictionaries before they are passed to
reasoning agents and the Synthesizer.
"""
