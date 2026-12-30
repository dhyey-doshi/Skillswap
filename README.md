# SkillSwap

A Student-Powered Peer-to-Peer Learning Ecosystem (Semester III Project).

## Project Structure

```text
Skillswap/
├── backend/
│   ├── app.py              # Flask API entry point
│   ├── db.py               # MySQL connection helper
│   ├── matching.py         # Rule-based explainable matching
│   └── requirements.txt
├── frontend/               # HTML5, CSS3, Bootstrap 5, JS ES6 (Fetch API)
│   ├── index.html
│   ├── css/style.css
│   └── js/
├── db/
│   ├── schema.sql          # MVP MySQL schema
│   └── seed.sql            # Sample categories & skills
├── .env.example
└── .gitignore
```

## Quick Setup

1. **Create virtual environment & install dependencies**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r backend/requirements.txt
   ```

2. **Configure environment variables**
   ```powershell
   Copy-Item .env.example .env
   ```
   Fill in your MySQL credentials (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`) and `SECRET_KEY` in `.env`.

3. **Initialize MySQL database**
   Run `db/schema.sql` followed by `db/seed.sql` in your local or hosted MySQL client.

4. **Run the Flask backend**
   ```powershell
   python backend/app.py
   ```
   Open `frontend/index.html` via a local static server (e.g., `npx serve frontend` or VS Code Live Server) and check the API status badge in the navbar.
