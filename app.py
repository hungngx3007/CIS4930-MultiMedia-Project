"""Module 1: User Interface (Flask routes) and the pipeline that connects all modules.

GET  /         the upload form (templates/index.html)
POST /analyze  runs the pipeline (docs/contracts.md §3.4) and returns the report as JSON

Owner: Hung (System Architecture). Run with:  python app.py  (http://127.0.0.1:5000)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from misinfo.analyzer import MultimediaAnalyzer
from misinfo.evidence import EvidenceManager
from misinfo.inference import InferenceEngine
from misinfo.knowledge_base import DEFAULT_RULES_PATH, KnowledgeBase
from misinfo.post import MAX_IMAGE_BYTES, SocialMediaPost
from misinfo.report import ReportGenerator


def run_pipeline(post: SocialMediaPost, rules_path: str | Path | None = None) -> dict[str, Any]:
    """Run Modules 3-6 on a validated post and return the report (docs/contracts.md §3.4)."""
    facts = EvidenceManager()                                   # fact base
    for f in MultimediaAnalyzer(post).generate_facts():
        facts.add_fact(f)                                       # Module 3 writes
    facts.check_consistency()                                   # adds derived facts
    engine = InferenceEngine(KnowledgeBase(rules_path), facts)  # Modules 4 + 5
    triggered = engine.evaluate_rules()
    score = engine.calculate_risk_score()
    return ReportGenerator(triggered, score, facts.get_facts()).generate_report()  # Module 6


def create_app(rules_path: str | Path | None = None) -> Flask:
    """Create the Flask app. ``rules_path`` overrides the default rules/rules.json (used by tests)."""
    app = Flask(__name__)
    # Whole-request limit: the 10 MB image plus room for the form fields. The exact
    # 10 MB image limit is checked by SocialMediaPost.validate().
    app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGE_BYTES + 1024 * 1024
    app.config["RULES_PATH"] = Path(rules_path) if rules_path is not None else DEFAULT_RULES_PATH

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.post("/analyze")
    def analyze() -> Any:
        post = SocialMediaPost(request.form, request.files.get("image"))  # Module 2
        errors = post.validate()
        if errors:
            return jsonify({"errors": errors}), 400
        return jsonify(run_pipeline(post, app.config["RULES_PATH"]))

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error: RequestEntityTooLarge) -> Any:
        return jsonify({"errors": ["The upload must be 10 MB or smaller."]}), 413

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
