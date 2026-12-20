from flask import Flask, render_template, request
from config import Config
from app.monitor import register_monitoring
from app.security import get_csrf_token


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY must be set in .env")

    @app.context_processor
    def inject_globals():
        notice = None
        try:
            from app.db import col
            doc = col("system_settings").find_one({"_id": "maintenance"})
            if doc and doc.get("text"):
                notice = doc
        except Exception:
            notice = None
        return {"csrf_token": get_csrf_token(), "maintenance_notice": notice}

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("403.html", active_page=""), 403

    from app.auth import auth
    from app.api import api
    from app.alerts import alerts_bp
    from app.feedback import feedback_bp
    from app.routes import main

    app.register_blueprint(auth)
    app.register_blueprint(api)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(feedback_bp)
    app.register_blueprint(main)
    register_monitoring(app)

    return app
