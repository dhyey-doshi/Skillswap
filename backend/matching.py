"""Rule-based explainable matching logic for SkillSwap MVP."""

DEFAULT_WEIGHTS = {
    "skill_match": 45,
    "availability_overlap": 25,
    "language_match": 15,
    "mode_match": 10,
    "level_fit": 5,
}


def score_candidate(learner: dict, teacher: dict, requested_skill_id: int, weights: dict | None = None) -> dict:
    """Compute a 0-100 compatibility score and human-readable match reasons.

    Args:
        learner: Dict with keys `student_id`, `languages` (set), `availability` (set), `preferred_mode`.
        teacher: Dict with keys `student_id`, `teach_skills` (dict skill_id -> level),
                 `languages` (set), `availability` (set), `preferred_mode`.
        requested_skill_id: Target skill ID the learner wants to learn.
        weights: Optional weight overrides summing to 100.

    Returns:
        Dict containing `score` (int, 0-100) and `reasons` (list of str).
    """
    w = weights or DEFAULT_WEIGHTS
    score = 0
    reasons = []

    if teacher["student_id"] == learner["student_id"]:
        return {"score": 0, "reasons": []}

    if requested_skill_id in teacher.get("teach_skills", {}):
        score += w["skill_match"]
        reasons.append("Teaches the requested skill")
    else:
        return {"score": 0, "reasons": []}

    shared_slots = set(learner.get("availability", ())) & set(teacher.get("availability", ()))
    if shared_slots:
        score += w["availability_overlap"]
        reasons.append(f"{len(shared_slots)} overlapping availability slot(s)")

    shared_langs = set(learner.get("languages", ())) & set(teacher.get("languages", ()))
    if shared_langs:
        score += w["language_match"]
        reasons.append(f"Shared language: {', '.join(sorted(shared_langs))}")

    if learner.get("preferred_mode") == teacher.get("preferred_mode") or "both" in (
        learner.get("preferred_mode"),
        teacher.get("preferred_mode"),
    ):
        score += w["mode_match"]
        reasons.append("Compatible learning mode")

    # Baseline level fit if teacher lists proficiency
    if teacher["teach_skills"][requested_skill_id] in ("intermediate", "advanced"):
        score += w["level_fit"]
        reasons.append(f"Teacher level: {teacher['teach_skills'][requested_skill_id]}")

    return {"score": min(100, score), "reasons": reasons}
