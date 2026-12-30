"""SkillCoin ledger business logic and API routes."""

from flask import Blueprint, g, jsonify

from db import get_db_connection
from models import SkillSwapError
from routes_auth import login_required

coins_bp = Blueprint("coins", __name__, url_prefix="/api/coins")

WELCOME_BONUS = 50
SESSION_EARN = 20
SESSION_COST = 20


class SkillCoinLedger:
    """Encapsulates SkillCoin rules, running-balance computation, and atomic settlement."""

    @staticmethod
    def ensure_welcome_bonus(cur, student_id: int) -> None:
        """Grant one-time welcome bonus if the student has no transactions yet."""
        cur.execute(
            "SELECT COUNT(*) AS cnt FROM Coin_Transactions WHERE student_id = %s",
            (student_id,),
        )
        if cur.fetchone()["cnt"] == 0:
            cur.execute(
                """
                INSERT INTO Coin_Transactions (student_id, amount, transaction_type, description)
                VALUES (%s, %s, 'bonus', 'Welcome bonus for joining SkillSwap')
                """,
                (student_id, WELCOME_BONUS),
            )

    @staticmethod
    def settle_completed_session(cur, session_row: dict) -> dict:
        """Award teacher and deduct learner atomically upon confirmed session completion."""
        session_id = session_row["session_id"]
        teacher_id = session_row["teacher_id"]
        learner_id = session_row["learner_id"]

        SkillCoinLedger.ensure_welcome_bonus(cur, teacher_id)
        SkillCoinLedger.ensure_welcome_bonus(cur, learner_id)

        # INSERT IGNORE + UNIQUE KEY uq_session_tx prevents double-crediting
        cur.execute(
            """
            INSERT IGNORE INTO Coin_Transactions
                (student_id, amount, transaction_type, session_id, description)
            VALUES (%s, %s, 'earn', %s, %s)
            """,
            (teacher_id, SESSION_EARN, session_id, f"Completed teaching session #{session_id}"),
        )
        cur.execute(
            """
            INSERT IGNORE INTO Coin_Transactions
                (student_id, amount, transaction_type, session_id, description)
            VALUES (%s, %s, 'spend', %s, %s)
            """,
            (learner_id, -SESSION_COST, session_id, f"Completed learning session #{session_id}"),
        )
        return {"earned": SESSION_EARN, "spent": SESSION_COST}

    @staticmethod
    def compute_ledger_summary(rows_asc: list[dict]) -> dict:
        """Compute running balance (prefix sum) and category totals in O(N) time."""
        running_balance = 0
        totals: dict[str, int] = {"bonus": 0, "earn": 0, "spend": 0, "refund": 0}
        enriched: list[dict] = []

        for row in rows_asc:
            amt = int(row["amount"])
            tx_type = row["transaction_type"]
            running_balance += amt
            totals[tx_type] = totals.get(tx_type, 0) + abs(amt)

            enriched.append({
                "transaction_id": row["transaction_id"],
                "amount": amt,
                "transaction_type": tx_type,
                "session_id": row["session_id"],
                "description": row["description"],
                "balance_after": running_balance,
                "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            })

        # Reverse so newest transactions appear first (stack/LIFO display order)
        enriched.reverse()
        return {
            "balance": running_balance,
            "summary": totals,
            "transactions": enriched,
        }


@coins_bp.errorhandler(SkillSwapError)
def handle_coins_error(err: SkillSwapError):
    return jsonify({"error": err.message}), err.status_code


@coins_bp.get("/ledger")
@login_required
def get_ledger():
    """Return the logged-in student's SkillCoin balance, summary, and transaction history."""
    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        SkillCoinLedger.ensure_welcome_bonus(cur, g.student_id)
        conn.commit()

        cur.execute(
            """
            SELECT transaction_id, amount, transaction_type, session_id, description, created_at
            FROM Coin_Transactions
            WHERE student_id = %s
            ORDER BY transaction_id ASC
            """,
            (g.student_id,),
        )
        rows = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    return jsonify(SkillCoinLedger.compute_ledger_summary(rows)), 200
