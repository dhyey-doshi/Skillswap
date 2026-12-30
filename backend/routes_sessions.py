"""Session requests, scheduling, completion, and review API routes."""

from collections import deque
from flask import Blueprint, g, jsonify, request
from mysql.connector import IntegrityError

from db import get_db_connection
from models import SkillSwapError, ValidationError
from routes_auth import login_required
from routes_coins import SkillCoinLedger

sessions_bp = Blueprint("sessions", __name__, url_prefix="/api")

# Finite-state-machine transition tables (dict -> set for O(1) lookup)
MATCH_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"accepted", "rejected", "cancelled"},
    "accepted": set(),
    "rejected": set(),
    "cancelled": set(),
}

SESSION_TRANSITIONS: dict[str, set[str]] = {
    "scheduled": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


class SessionWorkflow:
    """Encapsulates state-machine rules and authorization for matches and sessions."""

    @staticmethod
    def validate_match_transition(current_status: str, next_status: str) -> None:
        allowed = MATCH_TRANSITIONS.get(current_status, set())
        if next_status not in allowed:
            raise ValidationError(
                f"Cannot transition request from '{current_status}' to '{next_status}'."
            )

    @staticmethod
    def validate_session_transition(current_status: str, next_status: str) -> None:
        allowed = SESSION_TRANSITIONS.get(current_status, set())
        if next_status not in allowed:
            raise ValidationError(
                f"Cannot transition session from '{current_status}' to '{next_status}'."
            )


@sessions_bp.errorhandler(SkillSwapError)
def handle_sessions_error(err: SkillSwapError):
    return jsonify({"error": err.message}), err.status_code


@sessions_bp.post("/requests")
@login_required
def create_request():
    """Create a pending learning request from the logged-in learner to a teacher."""
    data = request.get_json(silent=True) or {}
    teacher_id = int(data.get("teacher_id") or 0)
    skill_id = int(data.get("skill_id") or 0)
    match_score = max(0, min(100, int(data.get("match_score") or 0)))
    match_reasons = (data.get("match_reasons") or "").strip()[:500]
    proposed_message = (data.get("proposed_message") or "").strip()[:500]

    if teacher_id <= 0 or skill_id <= 0:
        raise ValidationError("Valid teacher_id and skill_id are required.")
    if teacher_id == g.student_id:
        raise ValidationError("You cannot send a learning request to yourself.")

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT 1 FROM Student_Skills
            WHERE student_id = %s AND skill_id = %s AND can_teach = TRUE
            """,
            (teacher_id, skill_id),
        )
        if not cur.fetchone():
            raise ValidationError("Selected teacher does not teach this skill.")

        cur.execute(
            """
            INSERT INTO Matches (learner_id, teacher_id, skill_id, match_score, match_reasons, status, proposed_message)
            VALUES (%s, %s, %s, %s, %s, 'pending', %s)
            """,
            (g.student_id, teacher_id, skill_id, match_score, match_reasons, proposed_message),
        )
        conn.commit()
        match_id = cur.lastrowid
        cur.close()
    finally:
        conn.close()

    return jsonify({"match_id": match_id, "status": "pending"}), 201


@sessions_bp.get("/requests")
@login_required
def list_requests():
    """List incoming (FIFO queued) and outgoing learning requests for the logged-in student."""
    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT m.match_id, m.learner_id, m.teacher_id, m.skill_id, m.match_score,
                   m.match_reasons, m.status, m.proposed_message, m.created_at,
                   s.name AS skill_name,
                   l.full_name AS learner_name,
                   t.full_name AS teacher_name
            FROM Matches m
            JOIN Skills s ON m.skill_id = s.skill_id
            JOIN Students l ON m.learner_id = l.student_id
            JOIN Students t ON m.teacher_id = t.student_id
            WHERE m.learner_id = %s OR m.teacher_id = %s
            ORDER BY m.created_at ASC
            """,
            (g.student_id, g.student_id),
        )
        rows = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    # Use a FIFO deque for incoming pending requests
    incoming_queue: deque[dict] = deque()
    incoming_history: list[dict] = []
    outgoing: list[dict] = []

    for row in rows:
        row["created_at"] = row["created_at"].isoformat() if row["created_at"] else None
        if row["teacher_id"] == g.student_id:
            if row["status"] == "pending":
                incoming_queue.append(row)
            else:
                incoming_history.append(row)
        else:
            outgoing.append(row)

    return jsonify({
        "incoming_pending": list(incoming_queue),
        "incoming_history": incoming_history,
        "outgoing": outgoing,
    }), 200


@sessions_bp.post("/requests/<int:match_id>/respond")
@login_required
def respond_to_request(match_id: int):
    """Accept (and schedule), reject, or cancel a pending learning request."""
    data = request.get_json(silent=True) or {}
    action = (data.get("action") or "").strip().lower()
    action_to_status = {"accept": "accepted", "reject": "rejected", "cancel": "cancelled"}
    if action not in action_to_status:
        raise ValidationError("action must be 'accept', 'reject', or 'cancel'.")

    next_status = action_to_status[action]

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM Matches WHERE match_id = %s", (match_id,))
        match_row = cur.fetchone()
        if not match_row:
            raise ValidationError("Request not found.")

        SessionWorkflow.validate_match_transition(match_row["status"], next_status)

        if next_status in ("accepted", "rejected") and match_row["teacher_id"] != g.student_id:
            raise SkillSwapError("Only the teacher can accept or reject this request.", 403)
        if next_status == "cancelled" and match_row["learner_id"] != g.student_id:
            raise SkillSwapError("Only the learner can cancel this request.", 403)

        session_id = None
        if next_status == "accepted":
            scheduled_start = (data.get("scheduled_start") or "").strip().replace("T", " ")
            duration_minutes = int(data.get("duration_minutes") or 60)
            mode = (data.get("mode") or "online").strip().lower()
            meeting_link = (data.get("meeting_link") or "").strip()[:500]
            if not scheduled_start or mode not in ("online", "offline") or duration_minutes <= 0:
                raise ValidationError(
                    "Accepting a request requires scheduled_start, valid mode, and positive duration_minutes."
                )

            cur.execute(
                "UPDATE Matches SET status = 'accepted' WHERE match_id = %s",
                (match_id,),
            )
            cur.execute(
                """
                INSERT INTO Sessions
                    (match_id, learner_id, teacher_id, skill_id, scheduled_start, duration_minutes, mode, meeting_link, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'scheduled')
                """,
                (
                    match_id,
                    match_row["learner_id"],
                    match_row["teacher_id"],
                    match_row["skill_id"],
                    scheduled_start,
                    duration_minutes,
                    mode,
                    meeting_link,
                ),
            )
            session_id = cur.lastrowid
        else:
            cur.execute(
                "UPDATE Matches SET status = %s WHERE match_id = %s",
                (next_status, match_id),
            )

        conn.commit()
        cur.close()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return jsonify({"match_id": match_id, "status": next_status, "session_id": session_id}), 200


@sessions_bp.get("/sessions")
@login_required
def list_sessions():
    """List scheduled, completed, and cancelled sessions for the logged-in student."""
    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT ses.session_id, ses.match_id, ses.learner_id, ses.teacher_id, ses.skill_id,
                   ses.scheduled_start, ses.duration_minutes, ses.mode, ses.meeting_link, ses.status,
                   s.name AS skill_name,
                   l.full_name AS learner_name,
                   t.full_name AS teacher_name,
                   EXISTS(
                       SELECT 1 FROM Reviews r
                       WHERE r.session_id = ses.session_id AND r.reviewer_id = %s
                   ) AS has_reviewed
            FROM Sessions ses
            JOIN Skills s ON ses.skill_id = s.skill_id
            JOIN Students l ON ses.learner_id = l.student_id
            JOIN Students t ON ses.teacher_id = t.student_id
            WHERE ses.learner_id = %s OR ses.teacher_id = %s
            ORDER BY ses.scheduled_start DESC
            """,
            (g.student_id, g.student_id, g.student_id),
        )
        sessions = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    for ses in sessions:
        ses["scheduled_start"] = ses["scheduled_start"].isoformat() if ses["scheduled_start"] else None
        ses["has_reviewed"] = bool(ses["has_reviewed"])

    return jsonify({"sessions": sessions}), 200


@sessions_bp.patch("/sessions/<int:session_id>/status")
@login_required
def update_session_status(session_id: int):
    """Allow a session participant to mark a scheduled session completed or cancelled."""
    data = request.get_json(silent=True) or {}
    next_status = (data.get("status") or "").strip().lower()

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM Sessions WHERE session_id = %s", (session_id,))
        ses = cur.fetchone()
        if not ses:
            raise ValidationError("Session not found.")

        participants = {ses["learner_id"], ses["teacher_id"]}
        if g.student_id not in participants:
            raise SkillSwapError("You are not a participant in this session.", 403)

        SessionWorkflow.validate_session_transition(ses["status"], next_status)
        cur.execute(
            "UPDATE Sessions SET status = %s WHERE session_id = %s",
            (next_status, session_id),
        )
        coins_settled = None
        if next_status == "completed":
            coins_settled = SkillCoinLedger.settle_completed_session(cur, ses)

        conn.commit()
        cur.close()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return jsonify({"session_id": session_id, "status": next_status, "coins_settled": coins_settled}), 200


@sessions_bp.post("/sessions/<int:session_id>/review")
@login_required
def create_review(session_id: int):
    """Submit a 1-5 rating and comment for a completed session."""
    data = request.get_json(silent=True) or {}
    rating = int(data.get("rating") or 0)
    comment = (data.get("comment") or "").strip()
    if rating < 1 or rating > 5:
        raise ValidationError("Rating must be an integer between 1 and 5.")

    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM Sessions WHERE session_id = %s", (session_id,))
        ses = cur.fetchone()
        if not ses:
            raise ValidationError("Session not found.")

        participants = {ses["learner_id"], ses["teacher_id"]}
        if g.student_id not in participants:
            raise SkillSwapError("You are not a participant in this session.", 403)
        if ses["status"] != "completed":
            raise ValidationError("You can only review a completed session.")

        reviewee_id = ses["teacher_id"] if g.student_id == ses["learner_id"] else ses["learner_id"]

        cur.execute(
            """
            INSERT INTO Reviews (session_id, reviewer_id, reviewee_id, rating, comment)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (session_id, g.student_id, reviewee_id, rating, comment),
        )
        conn.commit()
        review_id = cur.lastrowid
        cur.close()
    except IntegrityError as exc:
        conn.rollback()
        raise ValidationError("You have already reviewed this session.") from exc
    finally:
        conn.close()

    return jsonify({"review_id": review_id, "session_id": session_id, "rating": rating}), 201
