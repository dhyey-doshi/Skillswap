# Feature 4: SkillCoin Ledger

**Files Covered:**
- [backend/routes_coins.py](../backend/routes_coins.py)
- [backend/routes_sessions.py](../backend/routes_sessions.py)
- [db/schema.sql](../db/schema.sql)
- [frontend/coins.html](../frontend/coins.html) & [frontend/js/coins.js](../frontend/js/coins.js)

---

## 1. Object-Oriented Programming (OOP) Specifications

### A. Domain Service Class (`SkillCoinLedger` in `backend/routes_coins.py`)
`SkillCoinLedger` encapsulates all credit-economy constants (`WELCOME_BONUS = 50`, `SESSION_EARN = 20`, `SESSION_COST = 20`) and ledger operations:
- `ensure_welcome_bonus(cur, student_id)` — idempotently grants the initial `50` SkillCoins once per student.
- `settle_completed_session(cur, session_row)` — atomically credits the teacher (`+20`) and debits the learner (`-20`) when a session is marked `completed`.
- `compute_ledger_summary(rows_asc)` — computes the current balance, per-type totals, and running balances.

* **Why OOP here?** Centralizing coin rules in `SkillCoinLedger` keeps `routes_sessions.py` decoupled from SQL ledger details and makes future rule changes (e.g., variable session rates) single-point edits.

---

## 2. Data Structures & Algorithms (DSA) Specifications

### A. Prefix Sum / Running Balance (`O(N)` Single Pass)
In `SkillCoinLedger.compute_ledger_summary`:

```python
running_balance = 0
for row in rows_asc:
    amt = int(row["amount"])
    running_balance += amt
    ...
```

* **Complexity:** `O(N)` time and `O(N)` space where `N` is the student's transaction count, computing `balance_after` for every historical row in one pass.

### B. Dictionary (`dict[str, int]`) Category Accumulator
```python
totals: dict[str, int] = {"bonus": 0, "earn": 0, "spend": 0, "refund": 0}
...
totals[tx_type] = totals.get(tx_type, 0) + abs(amt)
```

* **Complexity:** `O(1)` per transaction to aggregate earned, spent, bonus, and refund totals.

### C. Stack / LIFO Display Reversal (`enriched.reverse()`)
Transactions are fetched in chronological ascending order (`ORDER BY transaction_id ASC`) so the prefix sum is exact, then reversed in-place (`O(N)`) so the newest transactions appear at the top of the UI table.

---

## 3. DBMS & Anti-Abuse Specifications

* **Append-Only Ledger Table (`Coin_Transactions`):** Balances are derived from immutable transaction rows (`bonus`, `earn`, `spend`, `refund`) rather than a mutable `balance` column, ensuring full auditability.
* **Anti-Farming Composite Unique Key (`uq_session_tx`):**
  `UNIQUE KEY uq_session_tx (session_id, student_id, transaction_type)` combined with `INSERT IGNORE` guarantees a completed session can **never** double-credit or double-charge a student.
* **Atomic Settlement:** `SkillCoinLedger.settle_completed_session` runs inside the same MySQL transaction as `UPDATE Sessions SET status = 'completed'`, so coins are only awarded after confirmed completion.

---

## 4. FSD-I (Frontend) Specifications

* **Dynamic Ledger Table (`frontend/js/coins.js`):** Fetches `/api/coins/ledger` via `apiRequest("GET", ...)` and renders summary cards + a Bootstrap responsive table with positive (`text-success`) and negative (`text-danger`) amount styling.
