"""Domain models and custom exceptions for SkillSwap."""

import re

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
VALID_MODES = {"online", "offline", "both"}
VALID_LEVELS = {"beginner", "intermediate", "advanced"}
VALID_DAYS = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}


class SkillSwapError(Exception):
    """Base application exception carrying an HTTP status code."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ValidationError(SkillSwapError):
    """Raised when user input fails validation rules."""

    def __init__(self, message: str):
        super().__init__(message, status_code=400)


class AuthError(SkillSwapError):
    """Raised on invalid credentials or missing/expired auth tokens."""

    def __init__(self, message: str = "Authentication required", status_code: int = 401):
        super().__init__(message, status_code=status_code)


class Student:
    """Represents a SkillSwap student profile with encapsulated public serialization."""

    def __init__(
        self,
        student_id: int,
        full_name: str,
        email: str,
        bio: str = "",
        languages: str = "English",
        preferred_mode: str = "online",
        is_active: bool = True,
    ):
        self.student_id = student_id
        self.full_name = full_name
        self.email = email
        self.bio = bio or ""
        self.languages = languages or "English"
        self.preferred_mode = preferred_mode if preferred_mode in VALID_MODES else "online"
        self.is_active = bool(is_active)

    @classmethod
    def from_db_row(cls, row: dict) -> "Student":
        """Construct a Student instance from a MySQL dictionary cursor row."""
        return cls(
            student_id=row["student_id"],
            full_name=row["full_name"],
            email=row["email"],
            bio=row.get("bio") or "",
            languages=row.get("languages") or "English",
            preferred_mode=row.get("preferred_mode") or "online",
            is_active=row.get("is_active", True),
        )

    def language_set(self) -> set[str]:
        """Return normalized set of spoken languages for O(1) intersection checks."""
        return {lang.strip().lower() for lang in self.languages.split(",") if lang.strip()}

    def to_public_dict(self) -> dict:
        """Serialize safe public fields (never exposes password_hash)."""
        return {
            "student_id": self.student_id,
            "full_name": self.full_name,
            "email": self.email,
            "bio": self.bio,
            "languages": self.languages,
            "preferred_mode": self.preferred_mode,
            "is_active": self.is_active,
        }


def validate_email(email: str) -> str:
    """Normalize and validate an email address using regex."""
    cleaned = (email or "").strip().lower()
    if not EMAIL_REGEX.match(cleaned):
        raise ValidationError("Please enter a valid email address.")
    return cleaned


def validate_password(password: str) -> str:
    """Ensure password meets minimum length requirement."""
    if not password or len(password) < 6:
        raise ValidationError("Password must be at least 6 characters long.")
    return password
