"""Idempotent demo seed script creating complementary sample students for testing."""

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

from db import get_db_connection

load_dotenv()

DEMO_STUDENTS = [
    {
        "full_name": "Aarav Mehta",
        "email": "aarav@skillswap.demo",
        "password": "password123",
        "bio": "CS undergrad who loves Python automation and wants to learn UI/Graphic Design.",
        "languages": "English, Hindi",
        "preferred_mode": "online",
        "teach": [("Python Programming", "advanced")],
        "learn": [("Graphic Design", "beginner", "Design posters and UI mockups")],
        "availability": [("Sat", "10:00", "12:00"), ("Wed", "18:00", "20:00")],
    },
    {
        "full_name": "Diya Sharma",
        "email": "diya@skillswap.demo",
        "password": "password123",
        "bio": "Design student experienced in Figma & Illustrator; eager to learn Python.",
        "languages": "English, Hindi",
        "preferred_mode": "both",
        "teach": [("Graphic Design", "advanced")],
        "learn": [("Python Programming", "beginner", "Build small Python scripts")],
        "availability": [("Sat", "10:30", "12:30"), ("Sun", "16:00", "18:00")],
    },
    {
        "full_name": "Kabir Patel",
        "email": "kabir@skillswap.demo",
        "password": "password123",
        "bio": "Backend enthusiast and debate club lead.",
        "languages": "English, Gujarati",
        "preferred_mode": "online",
        "teach": [("SQL & Databases", "advanced"), ("Public Speaking", "intermediate")],
        "learn": [("Python Programming", "intermediate", "Flask APIs")],
        "availability": [("Fri", "19:00", "21:00")],
    },
]


def seed_demo_students():
    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT skill_id, name FROM Skills")
        skill_id_by_name = {row["name"]: row["skill_id"] for row in cur.fetchall()}

        for st in DEMO_STUDENTS:
            cur.execute("SELECT student_id FROM Students WHERE email = %s", (st["email"],))
            existing = cur.fetchone()
            if existing:
                student_id = existing["student_id"]
            else:
                cur.execute(
                    """
                    INSERT INTO Students (full_name, email, password_hash, bio, languages, preferred_mode)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        st["full_name"],
                        st["email"],
                        generate_password_hash(st["password"]),
                        st["bio"],
                        st["languages"],
                        st["preferred_mode"],
                    ),
                )
                student_id = cur.lastrowid

            for skill_name, prof in st["teach"]:
                sid = skill_id_by_name.get(skill_name)
                if sid:
                    cur.execute(
                        """
                        INSERT IGNORE INTO Student_Skills (student_id, skill_id, proficiency, can_teach)
                        VALUES (%s, %s, %s, TRUE)
                        """,
                        (student_id, sid, prof),
                    )

            for skill_name, target_lvl, goal in st["learn"]:
                sid = skill_id_by_name.get(skill_name)
                if sid:
                    cur.execute(
                        """
                        INSERT IGNORE INTO Learning_Interests (student_id, skill_id, target_level, goal)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (student_id, sid, target_lvl, goal),
                    )

            cur.execute("SELECT COUNT(*) AS cnt FROM Availability WHERE student_id = %s", (student_id,))
            if cur.fetchone()["cnt"] == 0:
                for day, start_t, end_t in st["availability"]:
                    cur.execute(
                        """
                        INSERT INTO Availability (student_id, day_of_week, start_time, end_time)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (student_id, day, start_t, end_t),
                    )

        conn.commit()
        cur.close()
        print("Demo students seeded successfully.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_demo_students()
