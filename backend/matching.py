"""Rule-based explainable matching engine for SkillSwap MVP."""

import heapq

DEFAULT_WEIGHTS = {
    "skill_match": 45,
    "availability_overlap": 20,
    "language_match": 15,
    "mode_match": 10,
    "level_fit": 5,
    "mutual_swap": 5,
}


class MatchResult:
    """Encapsulates a scored peer match and its human-readable explanations."""

    def __init__(
        self,
        teacher_id: int,
        full_name: str,
        bio: str,
        languages: str,
        preferred_mode: str,
        skill_id: int,
        skill_name: str,
        proficiency: str,
        score: int,
        reasons: list[str],
    ):
        self.teacher_id = teacher_id
        self.full_name = full_name
        self.bio = bio
        self.languages = languages
        self.preferred_mode = preferred_mode
        self.skill_id = skill_id
        self.skill_name = skill_name
        self.proficiency = proficiency
        self.score = score
        self.reasons = reasons

    def to_dict(self) -> dict:
        return {
            "teacher_id": self.teacher_id,
            "full_name": self.full_name,
            "bio": self.bio,
            "languages": self.languages,
            "preferred_mode": self.preferred_mode,
            "skill_id": self.skill_id,
            "skill_name": self.skill_name,
            "proficiency": self.proficiency,
            "score": self.score,
            "reasons": self.reasons,
        }


def _to_minutes(hhmm: str) -> int:
    """Convert 'HH:MM' string to minutes since midnight."""
    parts = hhmm.split(":")
    return int(parts[0]) * 60 + int(parts[1])


def count_overlapping_slots(learner_slots: list[dict], teacher_slots: list[dict]) -> int:
    """Count overlapping (day_of_week, time_range) pairs between learner and teacher.

    Groups slots by day_of_week using a dict (hash map) for O(L + T) average lookup.
    """
    by_day: dict[str, list[tuple[int, int]]] = {}
    for slot in learner_slots:
        day = slot["day_of_week"]
        by_day.setdefault(day, []).append(
            (_to_minutes(slot["start_time"]), _to_minutes(slot["end_time"]))
        )

    overlaps = 0
    for slot in teacher_slots:
        day = slot["day_of_week"]
        if day not in by_day:
            continue
        t_start = _to_minutes(slot["start_time"])
        t_end = _to_minutes(slot["end_time"])
        for l_start, l_end in by_day[day]:
            if max(l_start, t_start) < min(l_end, t_end):
                overlaps += 1
                break
    return overlaps


class RuleBasedMatcher:
    """Transparent, configurable rule-based matcher using sets, dicts, and a heap."""

    def __init__(self, weights: dict[str, int] | None = None):
        self.weights = dict(weights or DEFAULT_WEIGHTS)

    def score_candidate(self, learner: dict, teacher: dict, requested_skill_id: int) -> MatchResult | None:
        """Compute a 0-100 compatibility score and visible match reasons."""
        if teacher["student_id"] == learner["student_id"]:
            return None

        teach_skills: dict[int, dict] = teacher.get("teach_skills", {})
        if requested_skill_id not in teach_skills:
            return None

        score = self.weights["skill_match"]
        skill_info = teach_skills[requested_skill_id]
        reasons = [f"Teaches {skill_info['skill_name']} ({skill_info['proficiency']})"]

        overlaps = count_overlapping_slots(
            learner.get("availability", []),
            teacher.get("availability", []),
        )
        if overlaps > 0:
            score += self.weights["availability_overlap"]
            reasons.append(f"{overlaps} overlapping availability slot(s)")

        shared_langs = set(learner.get("languages_set", ())) & set(teacher.get("languages_set", ()))
        if shared_langs:
            score += self.weights["language_match"]
            reasons.append(f"Shared language: {', '.join(sorted(shared_langs)).title()}")

        l_mode = learner.get("preferred_mode", "online")
        t_mode = teacher.get("preferred_mode", "online")
        if l_mode == t_mode or "both" in (l_mode, t_mode):
            score += self.weights["mode_match"]
            reasons.append(f"Compatible mode ({t_mode})")

        if skill_info["proficiency"] in ("intermediate", "advanced"):
            score += self.weights["level_fit"]
            reasons.append(f"Strong proficiency ({skill_info['proficiency']})")

        # Graph-like complementary skill check: does teacher want to learn something learner teaches?
        mutual_ids = set(teacher.get("learn_skill_ids", ())) & set(learner.get("teach_skill_ids", ()))
        if mutual_ids:
            score += self.weights["mutual_swap"]
            reasons.append("Mutual skill swap possible")

        return MatchResult(
            teacher_id=teacher["student_id"],
            full_name=teacher["full_name"],
            bio=teacher.get("bio") or "",
            languages=teacher.get("languages") or "English",
            preferred_mode=t_mode,
            skill_id=requested_skill_id,
            skill_name=skill_info["skill_name"],
            proficiency=skill_info["proficiency"],
            score=min(100, score),
            reasons=reasons,
        )

    def rank_candidates(
        self,
        learner: dict,
        teachers: list[dict],
        requested_skill_id: int,
        limit: int = 20,
    ) -> list[MatchResult]:
        """Build an inverted skill index and return top-k MatchResults using heapq."""
        # Inverted index: skill_id -> list of teacher dicts
        skill_index: dict[int, list[dict]] = {}
        for teacher in teachers:
            for sid in teacher.get("teach_skills", {}):
                skill_index.setdefault(sid, []).append(teacher)

        candidates = skill_index.get(requested_skill_id, [])
        scored: list[MatchResult] = []
        for teacher in candidates:
            result = self.score_candidate(learner, teacher, requested_skill_id)
            if result is not None:
                scored.append(result)

        return heapq.nlargest(limit, scored, key=lambda r: (r.score, r.full_name))
