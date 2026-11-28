from __future__ import annotations

import os
from typing import Any

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from ..engine import OPTION_KEYS, TYPE_ORDER, get_preset, improve_prompt
from ..history import read_history, save_prompt


def _payload() -> dict[str, Any]:
    if not request.is_json:
        raise ValueError("Send a JSON request body.")
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValueError("The JSON body must be an object.")
    return payload


def create_app() -> Flask:
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    app.json.ensure_ascii = False
    allowed_origins = [origin.strip() for origin in os.environ.get("PROMPTPILOT_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
    if allowed_origins:
        CORS(app, resources={r"/api/*": {"origins": allowed_origins}}, supports_credentials=False)

    @app.after_request
    def secure_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify(error="Request too large. Keep ideas under 20,000 characters."), 413

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", version="1.0.0")

    @app.get("/api/types")
    def prompt_types():
        types = []
        for prompt_type in TYPE_ORDER:
            preset = get_preset(prompt_type)
            types.append({
                "id": prompt_type,
                "label": preset.label,
                "description": preset.description,
                "questions": [
                    {"key": item.key, "label": item.label, "fallback": item.fallback, "hint": item.hint}
                    for item in preset.questions
                ],
            })
        return jsonify(types=types)

    @app.get("/api/history")
    def history():
        try:
            limit = int(request.args.get("limit", "30"))
        except ValueError as error:
            raise ValueError("History limit must be an integer.") from error
        if limit < 1 or limit > 100:
            raise ValueError("History limit must be between 1 and 100.")
        return jsonify(items=read_history(limit))

    @app.post("/api/improve")
    def improve():
        payload = _payload()
        raw_options = payload.get("options", {})
        if not isinstance(raw_options, dict):
            raise ValueError("Options must be an object.")

        prompt_type = str(payload.get("type") or raw_options.get("type") or "general").lower()
        if prompt_type not in TYPE_ORDER:
            raise ValueError(f"Unknown prompt type. Choose one of: {', '.join(TYPE_ORDER)}.")

        idea = payload.get("idea")
        if not isinstance(idea, str) or not idea.strip():
            raise ValueError("Describe what you want to create.")
        if len(idea) > 20_000:
            raise ValueError("The idea must be 20,000 characters or fewer.")

        options = {key: raw_options[key] for key in OPTION_KEYS if key in raw_options}
        details = raw_options.get("details", [])
        if isinstance(details, dict):
            details = [f"{key}={value}" for key, value in details.items()]
        if isinstance(details, list):
            if len(details) > 30:
                raise ValueError("Use no more than 30 custom details.")
            for detail in details:
                if not isinstance(detail, str) or len(detail) > 2_000:
                    raise ValueError("Each custom detail must be text under 2,000 characters.")
            options["details"] = details
        elif details:
            raise ValueError("Custom details must be a list or object.")
        options["type"] = prompt_type

        for key, value in options.items():
            if key != "details" and isinstance(value, str) and len(value) > 4_000:
                raise ValueError(f"Option '{key}' must be 4,000 characters or fewer.")

        result = improve_prompt(idea, options)
        saved_record = save_prompt(result) if payload.get("save") is True else None
        response = result.to_dict()
        response["historyId"] = saved_record["id"] if saved_record else None
        return jsonify(response)

    @app.errorhandler(ValueError)
    def bad_request(error):
        return jsonify(error=str(error)), 400

    return app
