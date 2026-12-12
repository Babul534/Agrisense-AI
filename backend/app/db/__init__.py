"""
Database connectivity package for AgriSense AI.

Provides the PostgreSQL connection (via SQLAlchemy async engine + asyncpg
driver) and the repository layer for CRUD operations on FarmProfile,
FieldProfile, DecisionRecord, and QASession, as referenced in Section 10
(Tech Stack: DB — PostgreSQL via Supabase).
"""
