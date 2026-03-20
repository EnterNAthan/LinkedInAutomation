import os
import logging
from logging.handlers import RotatingFileHandler

from flask import Flask

from app.config import Config
from app.database import db, init_db


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config["LOG_DIR"], exist_ok=True)
    os.makedirs(os.path.dirname(app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", "")), exist_ok=True)

    _setup_logging(app)
    init_db(app)
    _seed_defaults(app)
    _register_blueprints(app)

    from app.web.routes_ws import init_sock
    init_sock(app)

    @app.context_processor
    def inject_globals():
        from app.web.routes_ws import is_extension_connected
        from app.worker.queue_manager import task_queue
        return {
            "extension_connected": is_extension_connected(),
            "queue_size": task_queue.size,
        }

    return app


def _setup_logging(app):
    handler = RotatingFileHandler(
        os.path.join(app.config["LOG_DIR"], "app.log"),
        maxBytes=5_000_000,
        backupCount=3,
    )
    handler.setLevel(logging.INFO)
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)


def _seed_defaults(app):
    from app.models import Setting

    with app.app_context():
        defaults = {
            "max_connections_per_day": str(Config.MAX_CONNECTIONS_PER_DAY),
            "max_messages_per_day": str(Config.MAX_MESSAGES_PER_DAY),
            "max_visits_per_day": str(Config.MAX_VISITS_PER_DAY),
            "min_action_delay": str(Config.MIN_ACTION_DELAY),
            "max_action_delay": str(Config.MAX_ACTION_DELAY),
            "min_profile_delay": str(Config.MIN_PROFILE_DELAY),
            "max_profile_delay": str(Config.MAX_PROFILE_DELAY),
            "quiet_hours_start": str(Config.QUIET_HOURS_START),
            "quiet_hours_end": str(Config.QUIET_HOURS_END),
            "warmup_weeks": str(Config.WARMUP_WEEKS),
        }
        for key, value in defaults.items():
            if Setting.get(key) is None:
                Setting.set(key, value)


def _register_blueprints(app):
    from app.web.routes_dashboard import dashboard_bp
    from app.web.routes_campaigns import campaigns_bp
    from app.web.routes_prospects import prospects_bp
    from app.web.routes_templates import templates_bp
    from app.web.routes_logs import logs_bp
    from app.web.routes_settings import settings_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(campaigns_bp)
    app.register_blueprint(prospects_bp)
    app.register_blueprint(templates_bp)
    app.register_blueprint(logs_bp)
    app.register_blueprint(settings_bp)
