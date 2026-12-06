"""Context DNA service — builds LLM injection strings and thinking step lists.

Called by api_server.py before every LLM request so the model knows who it
is talking to and what the user has already done across all features.
"""

from __future__ import annotations


# ─── LLM context injection ──────────────────────────────────────────────────

def build_dna_context(profile: dict | None, relevant_events: list[dict]) -> str:
    """Return a compact XML block to prepend to every LLM system prompt.
    Returns empty string when personalization is off or no data exists."""
    if not profile and not relevant_events:
        return ""
    # Treat NULL as enabled (only explicitly False means off)
    if profile and profile.get("personalization_on") is False:
        return ""

    lines = ["<context_dna>"]

    if profile:
        if profile.get("display_name"):
            lines.append(f"  User: {profile['display_name']}")
        if profile.get("role"):
            lines.append(f"  Role: {profile['role']}")
        if profile.get("goal"):
            lines.append(f"  Goal: {profile['goal']}")
        if profile.get("skill_level"):
            lines.append(f"  Skill level: {profile['skill_level']}")
        if profile.get("tech_stack"):
            lines.append(f"  Tech stack: {profile['tech_stack']}")
        if profile.get("resume_text"):
            snippet = profile["resume_text"][:600].replace("\n", " ")
            lines.append(f"  Resume: {snippet}")

    if relevant_events:
        lines.append("  Past activity (most relevant first):")
        for ev in relevant_events[:8]:
            lines.append(f"    [{ev['feature']}] {ev['summary']}")

    lines.append("</context_dna>")

    # Build a direct English instruction the LLM cannot misread
    identity_parts: list[str] = []
    if profile:
        name = profile.get("display_name") or ""
        role = profile.get("role") or ""
        if name:
            identity_parts.append(f"this user's name is \"{name}\"")
        if role:
            identity_parts.append(f"they study/work as \"{role}\"")

    identity_note = ""
    if identity_parts:
        identity_note = (
            f" You already know that {', and '.join(identity_parts)}."
            " Answer identity questions (name, field of study, role) directly from this profile."
            " Never say 'I don't have your name' or similar when this profile is present."
        )

    lines.append(
        "CRITICAL PERSONALIZATION: The <context_dna> above is this user's real stored profile."
        + identity_note
        + " Personalize every response using their background, goals, and activity history."
        " Never echo the raw XML back to the user."
    )
    return "\n".join(lines)


# ─── Thinking animation steps ───────────────────────────────────────────────

_FEATURE_LABELS: dict[str, str] = {
    "voidmain":     "VoidMain coding problems",
    "circuit":      "Circuit sessions",
    "secret_ai":    "Secret AI documents",
    "global_chat":  "Global AI conversations",
    "ignite":       "Ignite projects",
    "code_analyzer":"Code Analyzer runs",
}

_FEATURE_THOUGHTS: dict[str, str] = {
    "circuit":      "Mapping your roadmap gaps from past Circuit sessions...",
    "global_chat":  "Personalizing response from your activity history...",
    "secret_ai":    "Cross-referencing topics you've already researched...",
    "voidmain":     "Scanning your problem-solving patterns...",
    "code_analyzer":"Reviewing patterns from your past code submissions...",
    "ignite":       "Matching project scope to your current skill level...",
}


def build_thinking_steps(
    profile: dict | None,
    stats: dict,
    feature: str,
    query: str,
) -> list[str]:
    """Return a list of human-readable thinking step messages for the UI animation."""
    steps: list[str] = ["Accessing Context DNA..."]

    if profile:
        name = profile.get("display_name") or ""
        role = profile.get("role") or ""
        goal = profile.get("goal") or ""
        resume = profile.get("resume_text") or ""

        if name:
            steps.append(f"Found profile: {name}" + (f" — {role}" if role else ""))
        if goal:
            steps.append(f"Your stated goal: {goal[:60]}")
        if resume:
            steps.append("Scanning resume & skill set...")
    else:
        steps.append("No profile found — using activity history only")

    if stats:
        for feat, count in stats.items():
            label = _FEATURE_LABELS.get(feat, feat)
            steps.append(f"Found {count} {label} in your DNA")

    feature_thought = _FEATURE_THOUGHTS.get(feature)
    if feature_thought:
        steps.append(feature_thought)

    q_snippet = (query or "")[:50].strip()
    if q_snippet:
        steps.append(f'Matching "{q_snippet}..." to your background...')

    steps.append("Building personalized answer...")
    return steps
