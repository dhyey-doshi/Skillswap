# Feature 3: Session Requests, Scheduling & Reviews

**Files Covered:**
- [backend/routes_sessions.py](../backend/routes_sessions.py)
- [frontend/sessions.html](../frontend/sessions.html) & [frontend/js/sessions.js](../frontend/js/sessions.js)
- [frontend/marketplace.html](../frontend/marketplace.html) & [frontend/js/marketplace.js](../frontend/js/marketplace.js)

---

## 1. Object-Oriented Programming (OOP) Specifications

### A. Workflow & State Validation Class (`SessionWorkflow` in `backend/routes_sessions.py`)
`SessionWorkflow` encapsulates the state-transition rules for both `Matches` (requests) and `Sessions` as `@staticmethod` validators:

```python
class SessionWorkflow:
    """Encapsulates state-machine rules and authorization for matches and sessions."""

    @staticmethod
    def validate_match_transition(current_status: str, next_status: str) -> None:
        allowed = MATCH_TRANSITIONS.get(current_status, set())
        if next_status not in allowed:
            raise ValidationError(
                f"Cannot transition request from '{current_status}' to '{next_status}'."
            )
```

* **Why OOP here?** Grouping workflow transitions inside `SessionWorkflow` keeps route handlers thin and ensures invalid transitions (e.g., completing an already-cancelled session or re-accepting a rejected request) raise a consistent `ValidationError` (`400`).

---

## 2. Data Structures & Algorithms (DSA) Specifications

### A. Finite State Machine (FSM) via `dict[str, set[str]]`
```python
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
```

* **Complexity:** Validating any state transition is **`O(1)`** (one dictionary lookup + one set membership check). Terminal states (`accepted`, `rejected`, `completed`, `cancelled`) map to an empty `set()`.

### B. FIFO Queue (`collections.deque`) for Pending Requests
In `list_requests` (`backend/routes_sessions.py`):

```python
incoming_queue: deque[dict] = deque()
for row in rows:
    if row["teacher_id"] == g.student_id and row["status"] == "pending":
        incoming_queue.append(row)
```

* **Why `deque`?** Directly implements the First-In-First-Out (FIFO) request queue (`O(1)` `append` / `popleft`) so teachers see older pending requests first.

### C. Set (`set`) for Participant Authorization
In `update_session_status` and `create_review`:

```python
participants = {ses["learner_id"], ses["teacher_id"]}
if g.student_id not in participants:
    raise SkillSwapError("You are not a participant in this session.", 403)
```

* **Why `set`?** Clean `O(1)` membership check ensuring only the session's learner or teacher can update status or leave a review.

---

## 3. DBMS & Transaction Specifications

* **Atomic Accept + Schedule Transaction (`respond_to_request`):**
  When a teacher accepts a request (`action == "accept"`), two writes happen inside one transaction:
  1. `UPDATE Matches SET status = 'accepted' WHERE match_id = %s`
  2. `INSERT INTO Sessions (...) VALUES (..., 'scheduled')`
  If either fails, `conn.rollback()` prevents a match from being marked `accepted` without a corresponding `Sessions` row.
* **Database-Level Integrity Constraints (`db/schema.sql`):**
  * `Reviews.rating` enforces `CHECK (rating BETWEEN 1 AND 5)`.
  * `UNIQUE KEY uq_session_reviewer (session_id, reviewer_id)` guarantees each participant can submit at most one review per session.
* **Correlated `EXISTS(...)` Subquery (`GET /api/sessions`):**
  Computes `has_reviewed` directly in MySQL so the frontend knows whether to show the **Leave Review** button or `Reviewed ✓`.

---

## 4. FSD-I (Frontend) Specifications

* **Bootstrap 5 Modals (`frontend/js/marketplace.js`, `frontend/js/sessions.js`):** Uses `bootstrap.Modal` instances for sending learning requests, scheduling accepted sessions, and submitting reviews without extra page reloads.
* **RESTful HTTP Methods (`POST`, `GET`, `PATCH`):** Uses `PATCH /api/sessions/<id>/status` for partial state updates and `POST` for creating requests/reviews.
* **Event Delegation (`document.addEventListener("click", ...)`):** Handles dynamic buttons (`data-accept`, `data-reject`, `data-complete-ses`, `data-review-ses`) cleanly without re-attaching listeners after each render.
