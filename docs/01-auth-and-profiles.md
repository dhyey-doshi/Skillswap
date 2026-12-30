# Feature 1: Authentication & Student Profiles

**Files Covered:**
- [backend/models.py](../backend/models.py)
- [backend/routes_auth.py](../backend/routes_auth.py)
- [frontend/auth.html](../frontend/auth.html) & [frontend/js/auth.js](../frontend/js/auth.js)
- [frontend/profile.html](../frontend/profile.html) & [frontend/js/profile.js](../frontend/js/profile.js)
- [frontend/js/api.js](../frontend/js/api.js)
- [db/schema.sql](../db/schema.sql)

---

## 1. Object-Oriented Programming (OOP) Specifications

### A. Inheritance & Custom Exception Hierarchy (`backend/models.py`)
We define a base exception `SkillSwapError` inheriting from Python's built-in `Exception`, and specialize it into `ValidationError` (`400`) and `AuthError` (`401`).

```python
class SkillSwapError(Exception):
    """Base application exception carrying an HTTP status code."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ValidationError(SkillSwapError):
    def __init__(self, message: str):
        super().__init__(message, status_code=400)


class AuthError(SkillSwapError):
    def __init__(self, message: str = "Authentication required", status_code: int = 401):
        super().__init__(message, status_code=status_code)
```

* **Why OOP here?** Polymorphism lets a single Flask error handler (`@auth_bp.errorhandler(SkillSwapError)`) catch any subclass and automatically return the right HTTP status code and JSON body without duplicating `try/except` blocks in every route.

### B. Encapsulation, `@classmethod` Factory & Public Serialization (`backend/models.py`)
The `Student` class encapsulates a student's state and controls how sensitive fields are exposed.

```python
class Student:
    def __init__(self, student_id: int, full_name: str, email: str, ...):
        self.student_id = student_id
        ...

    @classmethod
    def from_db_row(cls, row: dict) -> "Student":
        """Construct a Student instance from a MySQL dictionary cursor row."""
        return cls(...)

    def to_public_dict(self) -> dict:
        """Serialize safe public fields (never exposes password_hash)."""
        return {
            "student_id": self.student_id,
            "full_name": self.full_name,
            ...
        }
```

* **Encapsulation:** `password_hash` is never stored on or returned by `to_public_dict()`, preventing accidental password-hash leaks in API responses.
* **`@classmethod` (`from_db_row`):** Acts as an alternative constructor converting raw MySQL dictionary rows into strongly-typed `Student` objects.

---

## 2. Data Structures & Algorithms (DSA) Specifications

### A. Sets (`set`) for `O(1)` Membership Validation & Deduplication
In `backend/models.py` and `backend/routes_auth.py`:

```python
VALID_MODES = {"online", "offline", "both"}
VALID_LEVELS = {"beginner", "intermediate", "advanced"}
VALID_DAYS = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}
```

* **Membership Lookup (`in`):** Checking `preferred_mode not in VALID_MODES` or `day not in VALID_DAYS` runs in **`O(1)` average time** via hash lookup.
* **Language Normalization (`Student.language_set`):** Splits comma-separated languages into a lowercase `set[str]`, enabling `O(min(len(A), len(B)))` set intersection later during peer matching.
* **Duplicate Slot Prevention (`update_my_availability`):** Uses `seen_slots: set[tuple[str, str, str]]` to filter duplicate `(day, start_time, end_time)` entries in **`O(N)`** total time before writing to MySQL.

### B. Dictionaries (`dict`) for `O(1)` Deduplication & Mapping
In `update_my_skills` (`backend/routes_auth.py`):

```python
teach_map: dict[int, str] = {}
for item in teach_list:
    skill_id = int(item.get("skill_id", 0))
    level = (item.get("proficiency") or "intermediate").lower()
    if skill_id <= 0 or level not in VALID_LEVELS:
        raise ValidationError("Invalid teach skill entry.")
    teach_map[skill_id] = level
```

* **Why `dict`?** Keying by `skill_id` automatically deduplicates repeated skills in **`O(1)`** per entry, preventing MySQL `UNIQUE KEY uq_student_skill (student_id, skill_id)` integrity errors.

### C. Lists (`list`) for Ordered Collections & `Array.prototype.find` on Frontend
* On the backend, `cleaned_slots: list[tuple[...]]` preserves the user's slot order for batch insertion.
* On the frontend (`frontend/js/profile.js`), `allSkills`, `teachSkills`, `learnInterests`, and `availability` are maintained as ES6 arrays and rendered declaratively via `.map(...).join("")`.

---

## 3. DBMS & Security Specifications

| Concept | Implementation |
| --- | --- |
| **Password Hashing** | `werkzeug.security.generate_password_hash` & `check_password_hash` (salted PBKDF2/scrypt; plaintext passwords are never stored). |
| **Stateless Signed Tokens** | `itsdangerous.URLSafeTimedSerializer` issues 7-day signed Bearer tokens (`Authorization: Bearer <token>`), compatible with serverless deployments like Vercel. |
| **Parameterized Queries** | All SQL queries use `%s` placeholders via `mysql-connector-python` to prevent SQL injection. |
| **Atomic Transactions** | `update_my_skills` and `update_my_availability` wrap `DELETE` + `INSERT` statements in a single `conn.commit()` with `conn.rollback()` on failure. |
| **Relational Constraints** | `Students.email` is `UNIQUE`; `Student_Skills` and `Learning_Interests` enforce composite `UNIQUE` keys and `ON DELETE CASCADE` foreign keys. |

---

## 4. FSD-I (Frontend) Specifications

* **Regex Validation (`frontend/js/auth.js`):** Client-side `EMAIL_REGEX` validates email format before issuing network requests (mirrored on the backend for defense-in-depth).
* **ES6 Modules & `async/await` (`frontend/js/api.js`):** Centralizes `fetch()` calls, injects the `Bearer` token from `localStorage`, and surfaces server error messages cleanly.
* **Parallel Loading (`Promise.all` in `frontend/js/profile.js`):** Fetches `/api/skills` and `/api/profile/me` concurrently on page load to minimize wait time.
