# Feature 2: Skill Marketplace & Explainable Rule-Based Matching

**Files Covered:**
- [backend/matching.py](../backend/matching.py)
- [backend/routes_marketplace.py](../backend/routes_marketplace.py)
- [backend/seed_demo.py](../backend/seed_demo.py)
- [frontend/marketplace.html](../frontend/marketplace.html) & [frontend/js/marketplace.js](../frontend/js/marketplace.js)

---

## 1. Object-Oriented Programming (OOP) Specifications

### A. Value Object / Data Encapsulation (`MatchResult` in `backend/matching.py`)
`MatchResult` encapsulates a single scored candidate along with the human-readable `reasons` explaining *why* that teacher was recommended.

```python
class MatchResult:
    def __init__(self, teacher_id: int, full_name: str, ..., score: int, reasons: list[str]):
        self.teacher_id = teacher_id
        ...
        self.score = score
        self.reasons = reasons

    def to_dict(self) -> dict:
        return {
            "teacher_id": self.teacher_id,
            ...
            "score": self.score,
            "reasons": self.reasons,
        }
```

### B. Configurable Strategy / Engine Class (`RuleBasedMatcher` in `backend/matching.py`)
`RuleBasedMatcher` accepts a `weights` dictionary (defaulting to `DEFAULT_WEIGHTS`), decoupling scoring weights from the algorithm itself.

```python
DEFAULT_WEIGHTS = {
    "skill_match": 45,
    "availability_overlap": 20,
    "language_match": 15,
    "mode_match": 10,
    "level_fit": 5,
    "mutual_swap": 5,
}

class RuleBasedMatcher:
    def __init__(self, weights: dict[str, int] | None = None):
        self.weights = dict(weights or DEFAULT_WEIGHTS)
```

* **Single Responsibility:** `score_candidate()` scores one `(learner, teacher)` pair, while `rank_candidates()` indexes all teachers and returns the top-$k$ `MatchResult` objects.

---

## 2. Data Structures & Algorithms (DSA) Specifications

### A. Inverted Index (`dict[int, list[dict]]`) for `O(1)` Candidate Lookup
In `RuleBasedMatcher.rank_candidates`:

```python
skill_index: dict[int, list[dict]] = {}
for teacher in teachers:
    for sid in teacher.get("teach_skills", {}):
        skill_index.setdefault(sid, []).append(teacher)

candidates = skill_index.get(requested_skill_id, [])
```

* **Complexity:** Building the index is `O(T * S_avg)` where `T` is teachers and `S_avg` is average teachable skills per teacher. Looking up all teachers for `requested_skill_id` is **`O(1)`**, avoiding scanning teachers who don't teach that skill.

### B. Hash Map Grouping (`by_day`) for Time-Interval Overlap (`count_overlapping_slots`)
Instead of an `O(L * T)` nested loop across all availability slots, slots are grouped by `day_of_week` in a `dict`:

```python
by_day: dict[str, list[tuple[int, int]]] = {}
for slot in learner_slots:
    day = slot["day_of_week"]
    by_day.setdefault(day, []).append(
        (_to_minutes(slot["start_time"]), _to_minutes(slot["end_time"]))
    )
```

* **Interval Intersection Formula:** Two intervals `[l_start, l_end)` and `[t_start, t_end)` overlap if and only if `max(l_start, t_start) < min(l_end, t_end)`.

### C. Set Intersections (`set`) for Languages & Complementary Skill Graph
In `RuleBasedMatcher.score_candidate`:

```python
shared_langs = set(learner.get("languages_set", ())) & set(teacher.get("languages_set", ()))
...
mutual_ids = set(teacher.get("learn_skill_ids", ())) & set(learner.get("teach_skill_ids", ()))
```

* **Graph-Like Complementary Check:** `teacher.learn_skill_ids & learner.teach_skill_ids` detects a **2-cycle (mutual swap)** in the student–skill bipartite graph in `O(min(|A|, |B|))` time.

### D. Top-K Selection with a Heap (`heapq.nlargest`)
```python
return heapq.nlargest(limit, scored, key=lambda r: (r.score, r.full_name))
```

* **Complexity:** `O(N log k)` where `N` is the number of matching candidates and `k = limit` (default `20`), more memory- and time-efficient than sorting all `N` elements when `k << N`.

---

## 3. DBMS Specifications (`backend/routes_marketplace.py`)

* **Multi-Table `JOIN` + `LEFT JOIN` Aggregation (`GET /api/marketplace/listings`):**
  Joins `Student_Skills`, `Students`, `Skills`, `Categories`, and `LEFT JOIN Reviews` with `AVG(r.rating)` and `COUNT(r.review_id)` so teachers with zero reviews still appear (`avg_rating = 0`).
* **Parameterized Dynamic Filtering:** Optional `q` (`LIKE %s`), `category_id`, and `mode` filters are appended safely with `%s` placeholders—never string-interpolating user input into SQL.
* **Batch Profile Loading (`_load_student_profiles`):** Loads students, teach skills, learning interests, and availability in 4 flat queries and assembles them in Python memory (`O(N)`), avoiding the `N + 1` query problem.

---

## 4. FSD-I (Frontend) Specifications

* **Query-String Filtering (`frontend/js/marketplace.js`):** Encodes search terms and filter dropdowns with `encodeURIComponent()` and fetches `/api/marketplace/listings`.
* **Explainable UI Rendering:** Renders each `MatchResult` card with a `score/100` badge and bulleted `reasons` list so users see *why* a peer was recommended.
