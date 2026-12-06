"""Context DNA — Supabase-backed per-user activity store.

Schema: db/migrations/2026-12-06_create_context_dna.sql

Mirrors the pattern in rag/pgvector_store.py: raw psycopg2,
vector literals as strings so the pure-Python pgvector package is not needed.
"""
import os
import json
import urllib.parse

import psycopg2
from psycopg2.extras import Json


def _connect():
    return psycopg2.connect(os.getenv("DATABASE_URL"))


def _norm(email: str) -> str:
    """Normalize URL-encoded emails — %40 → @ so both paths use the same key."""
    return urllib.parse.unquote(email or "").lower().strip()


def fix_encoded_emails() -> None:
    """One-time migration: rewrite any rows where @ was stored as %40."""
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE user_context_dna SET user_email = replace(user_email, %s, %s)"
                " WHERE position(%s IN user_email) > 0",
                ('%40', '@', '%40')
            )
            cur.execute(
                "UPDATE context_dna_events SET user_email = replace(user_email, %s, %s)"
                " WHERE position(%s IN user_email) > 0",
                ('%40', '@', '%40')
            )
        conn.commit()
    except Exception as e:
        print(f"⚠ Email migration skipped: {e}")
    finally:
        conn.close()


def _vector_literal(vec) -> str:
    return "[" + ",".join(f"{float(x):.8f}" for x in vec) + "]"


# ─── Profile ───────────────────────────────────────────────────────────────

def upsert_profile(user_email: str, data: dict) -> None:
    user_email = _norm(user_email)
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO user_context_dna
                    (user_email, display_name, role, goal, skill_level,
                     tech_stack, resume_text, personalization_on, updated_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s, NOW())
                ON CONFLICT (user_email) DO UPDATE SET
                    display_name       = COALESCE(EXCLUDED.display_name,      user_context_dna.display_name),
                    role               = COALESCE(EXCLUDED.role,               user_context_dna.role),
                    goal               = COALESCE(EXCLUDED.goal,               user_context_dna.goal),
                    skill_level        = COALESCE(EXCLUDED.skill_level,        user_context_dna.skill_level),
                    tech_stack         = COALESCE(EXCLUDED.tech_stack,         user_context_dna.tech_stack),
                    resume_text        = COALESCE(EXCLUDED.resume_text,        user_context_dna.resume_text),
                    personalization_on = EXCLUDED.personalization_on,
                    updated_at         = NOW()
            """, (
                user_email,
                data.get("display_name"),
                data.get("role"),
                data.get("goal"),
                data.get("skill_level"),
                data.get("tech_stack"),
                data.get("resume_text"),
                data.get("personalization_on", True),
            ))
        conn.commit()
    finally:
        conn.close()


def get_profile(user_email: str) -> dict | None:
    user_email = _norm(user_email)
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT display_name, role, goal, skill_level,
                       tech_stack, resume_text, personalization_on, updated_at
                FROM user_context_dna WHERE user_email = %s
            """, (user_email,))
            row = cur.fetchone()
        if not row:
            return None
        return {
            "display_name": row[0], "role": row[1], "goal": row[2],
            "skill_level": row[3], "tech_stack": row[4],
            "resume_text": row[5], "personalization_on": row[6],
            "updated_at": str(row[7]),
        }
    finally:
        conn.close()


# ─── Events ────────────────────────────────────────────────────────────────

def record_event(user_email: str, feature: str, event_type: str,
                 summary: str, metadata: dict, embedding=None) -> None:
    user_email = _norm(user_email)
    conn = _connect()
    try:
        with conn.cursor() as cur:
            if embedding is not None:
                cur.execute("""
                    INSERT INTO context_dna_events
                        (user_email, feature, event_type, summary, metadata, embedding)
                    VALUES (%s,%s,%s,%s,%s,%s::vector)
                """, (user_email, feature, event_type, summary[:500],
                      Json(metadata), _vector_literal(embedding)))
            else:
                cur.execute("""
                    INSERT INTO context_dna_events
                        (user_email, feature, event_type, summary, metadata)
                    VALUES (%s,%s,%s,%s,%s)
                """, (user_email, feature, event_type, summary[:500], Json(metadata)))
        conn.commit()
    finally:
        conn.close()


def get_recent_events(user_email: str, feature: str = None, limit: int = 20) -> list[dict]:
    user_email = _norm(user_email)
    conn = _connect()
    try:
        with conn.cursor() as cur:
            if feature:
                cur.execute("""
                    SELECT feature, event_type, summary, metadata, created_at
                    FROM context_dna_events
                    WHERE user_email = %s AND feature = %s
                    ORDER BY created_at DESC LIMIT %s
                """, (user_email, feature, limit))
            else:
                cur.execute("""
                    SELECT feature, event_type, summary, metadata, created_at
                    FROM context_dna_events
                    WHERE user_email = %s
                    ORDER BY created_at DESC LIMIT %s
                """, (user_email, limit))
            rows = cur.fetchall()
        return [{"feature": r[0], "event_type": r[1], "summary": r[2],
                 "metadata": r[3], "created_at": str(r[4])} for r in rows]
    finally:
        conn.close()


def retrieve_relevant_events(user_email: str, query_embedding, k: int = 8) -> list[dict]:
    """Semantic search over past events — most relevant experiences for the current query."""
    user_email = _norm(user_email)
    vec = _vector_literal(query_embedding)
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT feature, event_type, summary, metadata, created_at
                FROM context_dna_events
                WHERE user_email = %s AND embedding IS NOT NULL
                ORDER BY embedding <=> %s::vector ASC LIMIT %s
            """, (user_email, vec, k))
            rows = cur.fetchall()
        return [{"feature": r[0], "event_type": r[1], "summary": r[2],
                 "metadata": r[3], "created_at": str(r[4])} for r in rows]
    finally:
        conn.close()


def get_feature_stats(user_email: str) -> dict:
    """Count events per feature — used to build thinking steps."""
    user_email = _norm(user_email)
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT feature, COUNT(*) FROM context_dna_events
                WHERE user_email = %s GROUP BY feature
            """, (user_email,))
            return {r[0]: r[1] for r in cur.fetchall()}
    finally:
        conn.close()
