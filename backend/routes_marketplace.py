"""Skill Marketplace and Explainable Matching API routes."""

from flask import Blueprint, g, jsonify, request

from db import get_db_connection
from matching import RuleBasedMatcher
from models import AuthError, SkillSwapError, ValidationError
from routes_auth import login_required

marketplace_bp = Blueprint("marketplace", __name__, url_prefix="/api/marketplace")


@marketplace_bp.errorhandler(SkillSwapError)
def handle_marketplace_error(err: SkillSwapError):
    return jsonify({"error": err.message}), err.status_code


def _lang_set(languages_str: str) -> set[str]:
    return {x.strip().lower() for x in (languages_str or "").split(",") if x.strip()}


def _load_student_profiles(cur, student_ids: list[int] | None = None) -> dict[int, dict]:
    """Load active students along with their teach skills, learn IDs, and availability."""
    if student_ids is not None and not student_ids:
        return {}

    if student_ids is None:
        cur.execute("SELECT * FROM Students WHERE is_active = TRUE")
    else:
        placeholders = ",".join(["%s"] * len(student_ids))
        cur.execute(
            f"SELECT * FROM Students WHERE is_active = TRUE AND student_id IN ({placeholders})",
            tuple(student_ids),
        )

    students_map: dict[int, dict] = {}
    for row in cur.fetchall():
        sid = row["student_id"]
        students_map[sid] = {
            "student_id": sid,
            "full_name": row["full_name"],
            "bio": row.get("bio") or "",
            "languages": row.get("languages") or "English",
            "languages_set": _lang_set(row.get("languages") or "English"),
            "preferred_mode": row.get("preferred_mode") or "online",
            "teach_skills": {},
            "teach_skill_ids": set(),
            "learn_skill_ids": set(),
            "availability": [],
        }

    if not students_map:
        return students_map

    cur.execute(
        """
        SELECT ss.student_id, ss.skill_id, s.name AS skill_name, ss.proficiency
        FROM Student_Skills ss
        JOIN Skills s ON ss.skill_id = s.skill_id
        WHERE ss.can_teach = TRUE
        """
    )
    for row in cur.fetchall():
        st = students_map.get(row["student_id"])
        if st:
            st["teach_skills"][row["skill_id"]] = {
                "skill_name": row["skill_name"],
                "proficiency": row["proficiency"],
            }
            st["teach_skill_ids"].add(row["skill_id"])

    cur.execute("SELECT student_id, skill_id FROM Learning_Interests")
    for row in cur.fetchall():
        st = students_map.get(row["student_id"])
        if st:
            st["learn_skill_ids"].add(row["skill_id"])

    cur.execute(
        """
        SELECT student_id, day_of_week,
               TIME_FORMAT(start_time, '%H:%i') AS start_time,
               TIME_FORMAT(end_time, '%H:%i') AS end_time
        FROM Availability
        """
    )
    for row in cur.fetchall():
        st = students_map.get(row["student_id"])
        if st:
            st["availability"].append(row)

    return students_map


@marketplace_bp.get("/listings")
def list_marketplace():
    """Search and filter teachable skill listings with teacher details and ratings."""
    query_text = (request.args.get("q") or "").strip()
    category_id = request.args.get("category_id", type=int)
    mode = (request.args.get("mode") or "").strip().lower()

    sql = """
        SELECT st.student_id AS teacher_id, st.full_name, st.bio, st.languages, st.preferred_mode,
               s.skill_id, s.name AS skill_name, c.category_id, c.name AS category_name,
               ss.proficiency,
               COALESCE(ROUND(AVG(r.rating), 1), 0) AS avg_rating,
               COUNT(r.review_id) AS review_count
        FROM Student_Skills ss
        JOIN Students st ON ss.student_id = st.student_id
        JOIN Skills s ON ss.skill_id = s.skill_id
        JOIN Categories c ON s.category_id = c.category_id
        LEFT JOIN Reviews r ON r.reviewee_id = st.student_id
        WHERE ss.can_teach = TRUE AND st.is_active = TRUE
    """
    params: list = []

    if query_text:
        like_val = f"%{query_text}%"
        sql += " AND (s.name LIKE %s OR st.full_name LIKE %s OR c.name LIKE %s)"
        params.extend([like_val, like_val, like_val])

    if category_id:
        sql += " AND c.category_id = %s"
        params.append(category_id)

    if mode in ("online", "offline", "both"):
        sql += " AND (st.preferred_mode = %s OR st.preferred_mode = 'both')"
        params.append(mode)

    sql += """
        GROUP BY st.student_id, st.full_name, st.bio, st.languages, st.preferred_mode,
                 s.skill_id, s.name, c.category_id, c.name, ss.proficiency
        ORDER BY avg_rating DESC, st.full_name ASC
    """

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, tuple(params))
        listings = cur.fetchall()
        cur.execute("SELECT category_id, name FROM Categories ORDER BY name")
        categories = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    return jsonify({"listings": listings, "categories": categories}), 200


@marketplace_bp.get("/matches")
@login_required
def find_matches():
    """Return explainable rule-based matches for the logged-in learner and requested skill_id."""
    skill_id = request.args.get("skill_id", type=int)
    if not skill_id or skill_id <= 0:
        raise ValidationError("A valid skill_id query parameter is required.")

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        profiles = _load_student_profiles(cur)
        cur.close()
    finally:
        conn.close()

    learner = profiles.get(g.student_id)
    if not learner:
        raise AuthError("Logged-in student profile not found.")

    matcher = RuleBasedMatcher()
    results = matcher.rank_candidates(
        learner=learner,
        teachers=list(profiles.values()),
        requested_skill_id=skill_id,
    )
    return jsonify({"matches": [r.to_dict() for r in results]}), 200
