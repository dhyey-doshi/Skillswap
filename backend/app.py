"""Flask API entry point for SkillSwap."""

import os
from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_cors import CORS

from db import check_db_health
from routes_auth import auth_bp
from routes_coins import coins_bp
from routes_marketplace import marketplace_bp
from routes_sessions import sessions_bp

load_dotenv()

app = Flask(__name__, static_folder="../frontend", static_url_path="")
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-change-me")
CORS(app)
app.register_blueprint(auth_bp)
app.register_blueprint(marketplace_bp)
app.register_blueprint(sessions_bp)
app.register_blueprint(coins_bp)


@app.get("/")
def index():
    """Serve the SkillSwap landing page."""
    return app.send_static_file("index.html")


@app.get("/api/health")
def health():
    """Health check endpoint verifying API and MySQL status."""
    db_ok, db_detail = check_db_health()
    status_code = 200 if db_ok else 503
    return jsonify({
        "status": "ok" if db_ok else "degraded",
        "database": db_detail,
    }), status_code


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
