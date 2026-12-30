"""Authentication and student profile API routes."""

import os
from functools import wraps
from flask import Blueprint, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from mysql.connector import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db_connection
from models import (
    VALID_DAYS,
    VALID_LEVELS,
    VALID_MODES,
    AuthError,
    SkillSwapError,
    Student,
    ValidationError,
    validate_email,
    validate_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api")

TOKEN_MAX_AGE_SECONDS = 60 * 60 * 24 * 7  # 7 days


def _get_serializer() -> URLSafeTimedSerializer:
    secret = os.getenv("SECRET_KEY", "dev-secret-change-me")
    return URLSafeTimedSerializer(secret, salt="skillswap-auth")


def create_auth_token(student_id: int) -> str:
    """Generate a signed, time-limited bearer token for a student."""
    return _get_serializer().dumps({"student_id": student_id})


def decode_auth_token(token: str) -> int:
    """Verify and decode a bearer token into student_id."""
    try:
        payload = _get_serializer().loads(token, max_age=TOKEN_MAX_AGE_SECONDS)
        return int(payload["student_id"])
    except SignatureExpired as exc:
        raise AuthError("Session expired. Please log in again.") from exc
    except (BadSignature, KeyError, ValueError) as exc:
        raise AuthError("Invalid authentication token.") from exc


def login_required(fn):
    """Decorator that enforces a valid Bearer token and sets g.student_id."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise AuthError("Missing Authorization Bearer token.")
        token = header.split(" ", 1)[1].strip()
        g.student_id = decode_auth_token(token)
        return fn(*args, **kwargs)

    return wrapper


@auth_bp.errorhandler(SkillSwapError)
def handle_skillswap_error(err: SkillSwapError):
    return jsonify({"error": err.message}), err.status_code


@auth_bp.post("/auth/register")
def register():
    """Register a new student account and return an auth token."""
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    if len(full_name) < 2:
        raise ValidationError("Full name must be at least 2 characters.")

    email = validate_email(data.get("email", ""))
    password = validate_password(data.get("password", ""))
    languages = (data.get("languages") or "English").strip() or "English"
    preferred_mode = (data.get("preferred_mode") or "online").strip().lower()
    if preferred_mode not in VALID_MODES:
        raise ValidationError("preferred_mode must be online, offline, or both.")

    password_hash = generate_password_hash(password)

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """
            INSERT INTO Students (full_name, email, password_hash, languages, preferred_mode)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (full_name, email, password_hash, languages, preferred_mode),
        )
        conn.commit()
        student_id = cur.lastrowid
        cur.execute("SELECT * FROM Students WHERE student_id = %s", (student_id,))
        row = cur.fetchone()
        cur.close()
    except IntegrityError as exc:
        conn.rollback()
        raise ValidationError("An account with this email already exists.") from exc
    finally:
        conn.close()

    student = Student.from_db_row(row)
    token = create_auth_token(student.student_id)
    return jsonify({"token": token, "student": student.to_public_dict()}), 201


@auth_bp.post("/auth/login")
def login():
    """Authenticate student credentials and return an auth token."""
    data = request.get_json(silent=True) or {}
    email = validate_email(data.get("email", ""))
    password = data.get("password") or ""
    if not password:
        raise ValidationError("Password is required.")

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM Students WHERE email = %s", (email,))
        row = cur.fetchone()
        cur.close()
    finally:
        conn.close()

    if not row or not check_password_hash(row["password_hash"], password):
        raise AuthError("Invalid email or password.")

    student = Student.from_db_row(row)
    token = create_auth_token(student.student_id)
    return jsonify({"token": token, "student": student.to_public_dict()}), 200


@auth_bp.get("/skills")
def list_skills():
    """Return all available skills grouped/joined with their category."""
    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT s.skill_id, s.name, c.category_id, c.name AS category_name
            FROM Skills s
            JOIN Categories c ON s.category_id = c.category_id
            ORDER BY c.name, s.name
            """
        )
        skills = cur.fetchall()
        cur.close()
    finally:
        conn.close()
    return jsonify({"skills": skills}), 200


@auth_bp.get("/profile/me")
@login_required
def get_my_profile():
    """Return authenticated student's profile, skills, learning interests, and availability."""
    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM Students WHERE student_id = %s", (g.student_id,))
        row = cur.fetchone()
        if not row:
            raise AuthError("Student account not found.")

        cur.execute(
            """
            SELECT ss.skill_id, s.name AS skill_name, c.name AS category_name, ss.proficiency
            FROM Student_Skills ss
            JOIN Skills s ON ss.skill_id = s.skill_id
            JOIN Categories c ON s.category_id = c.category_id
            WHERE ss.student_id = %s AND ss.can_teach = TRUE
            ORDER BY s.name
            """,
            (g.student_id,),
        )
        teach_skills = cur.fetchall()

        cur.execute(
            """
            SELECT li.skill_id, s.name AS skill_name, c.name AS category_name, li.target_level, li.goal
            FROM Learning_Interests li
            JOIN Skills s ON li.skill_id = s.skill_id
            JOIN Categories c ON s.category_id = c.category_id
            WHERE li.student_id = %s
            ORDER BY s.name
            """,
            (g.student_id,),
        )
        learn_interests = cur.fetchall()

        cur.execute(
            """
            SELECT availability_id, day_of_week,
                   TIME_FORMAT(start_time, '%H:%i') AS start_time,
                   TIME_FORMAT(end_time, '%H:%i') AS end_time,
                   timezone
            FROM Availability
            WHERE student_id = %s
            ORDER BY FIELD(day_of_week, 'Mon','Tue','Wed','Thu','Fri','Sat','Sun'), start_time
            """,
            (g.student_id,),
        )
        availability = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    student = Student.from_db_row(row)
    return jsonify({
        "student": student.to_public_dict(),
        "teach_skills": teach_skills,
        "learn_interests": learn_interests,
        "availability": availability,
    }), 200


@auth_bp.put("/profile/me")
@login_required
def update_my_profile():
    """Update basic profile fields for the authenticated student."""
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    if len(full_name) < 2:
        raise ValidationError("Full name must be at least 2 characters.")

    bio = (data.get("bio") or "").strip()
    languages = (data.get("languages") or "English").strip() or "English"
    preferred_mode = (data.get("preferred_mode") or "online").strip().lower()
    if preferred_mode not in VALID_MODES:
        raise ValidationError("preferred_mode must be online, offline, or both.")

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """
            UPDATE Students
            SET full_name = %s, bio = %s, languages = %s, preferred_mode = %s
            WHERE student_id = %s
            """,
            (full_name, bio, languages, preferred_mode, g.student_id),
        )
        conn.commit()
        cur.execute("SELECT * FROM Students WHERE student_id = %s", (g.student_id,))
        row = cur.fetchone()
        cur.close()
    finally:
        conn.close()

    return jsonify({"student": Student.from_db_row(row).to_public_dict()}), 200


@auth_bp.put("/profile/skills")
@login_required
def update_my_skills():
    """Replace teach skills and learning interests in a single atomic transaction."""
    data = request.get_json(silent=True) or {}
    teach_list = data.get("teach_skills") or []
    learn_list = data.get("learn_interests") or []

    # Deduplicate by skill_id using dicts (O(1) lookup, prevents duplicate-key DB errors)
    teach_map: dict[int, str] = {}
    for item in teach_list:
        skill_id = int(item.get("skill_id", 0))
        level = (item.get("proficiency") or "intermediate").lower()
        if skill_id <= 0 or level not in VALID_LEVELS:
            raise ValidationError("Invalid teach skill entry.")
        teach_map[skill_id] = level

    learn_map: dict[int, tuple[str, str]] = {}
    for item in learn_list:
        skill_id = int(item.get("skill_id", 0))
        target_level = (item.get("target_level") or "beginner").lower()
        goal = (item.get("goal") or "").strip()[:255]
        if skill_id <= 0 or target_level not in VALID_LEVELS:
            raise ValidationError("Invalid learning interest entry.")
        learn_map[skill_id] = (target_level, goal)

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM Student_Skills WHERE student_id = %s", (g.student_id,))
        for skill_id, level in teach_map.items():
            cur.execute(
                """
                INSERT INTO Student_Skills (student_id, skill_id, proficiency, can_teach)
                VALUES (%s, %s, %s, TRUE)
                """,
                (g.student_id, skill_id, level),
            )

        cur.execute("DELETE FROM Learning_Interests WHERE student_id = %s", (g.student_id,))
        for skill_id, (target_level, goal) in learn_map.items():
            cur.execute(
                """
                INSERT INTO Learning_Interests (student_id, skill_id, target_level, goal)
                VALUES (%s, %s, %s, %s)
                """,
                (g.student_id, skill_id, target_level, goal),
            )
        conn.commit()
        cur.close()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return jsonify({"message": "Skills updated successfully."}), 200


@auth_bp.put("/profile/availability")
@login_required
def update_my_availability():
    """Replace weekly availability slots for the authenticated student."""
    data = request.get_json(silent=True) or {}
    slots = data.get("availability") or []

    cleaned_slots: list[tuple[str, str, str, str]] = []
    seen_slots: set[tuple[str, str, str]] = set()
    for slot in slots:
        day = slot.get("day_of_week")
        start_t = (slot.get("start_time") or "").strip()
        end_t = (slot.get("end_time") or "").strip()
        tz = (slot.get("timezone") or "Asia/Kolkata").strip()[:64]
        if day not in VALID_DAYS or not start_t or not end_t or start_t >= end_t:
            raise ValidationError("Each availability slot needs a valid day and start_time < end_time.")
        key = (day, start_t, end_t)
        if key not in seen_slots:
            seen_slots.add(key)
            cleaned_slots.append((day, start_t, end_t, tz))

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM Availability WHERE student_id = %s", (g.student_id,))
        for day, start_t, end_t, tz in cleaned_slots:
            cur.execute(
                """
                INSERT INTO Availability (student_id, day_of_week, start_time, end_time, timezone)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (g.student_id, day, start_t, end_t, tz),
            )
        conn.commit()
        cur.close()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return jsonify({"message": "Availability updated successfully."}), 200
