import os

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'data', 'linkedin.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    LOG_DIR = os.path.join(BASE_DIR, "logs")

    # Daily limits
    MAX_CONNECTIONS_PER_DAY = 20
    MAX_MESSAGES_PER_DAY = 30
    MAX_VISITS_PER_DAY = 80

    # Delays (seconds)
    MIN_ACTION_DELAY = 3
    MAX_ACTION_DELAY = 8
    MIN_PROFILE_DELAY = 30
    MAX_PROFILE_DELAY = 120

    # Quiet hours (no activity)
    QUIET_HOURS_START = 1   # 1 AM
    QUIET_HOURS_END = 7     # 7 AM

    # Warmup (weeks to reach 100%)
    WARMUP_WEEKS = 4

    # APScheduler
    SCHEDULER_API_ENABLED = False
