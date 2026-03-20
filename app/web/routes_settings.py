from flask import Blueprint, render_template, request, redirect, url_for, flash

from app.models import Setting
from app.database import db

settings_bp = Blueprint("settings", __name__, url_prefix="/settings")

SETTING_KEYS = [
    ("max_connections_per_day", "Max connections/day", "number"),
    ("max_messages_per_day", "Max messages/day", "number"),
    ("max_visits_per_day", "Max visits/day", "number"),
    ("min_action_delay", "Min delay between actions (s)", "number"),
    ("max_action_delay", "Max delay between actions (s)", "number"),
    ("min_profile_delay", "Min delay between profiles (s)", "number"),
    ("max_profile_delay", "Max delay between profiles (s)", "number"),
    ("quiet_hours_start", "Quiet hours start (0-23)", "number"),
    ("quiet_hours_end", "Quiet hours end (0-23)", "number"),
    ("warmup_weeks", "Warmup period (weeks)", "number"),
]


@settings_bp.route("/")
def index():
    settings = []
    for key, label, input_type in SETTING_KEYS:
        value = Setting.get(key, "")
        settings.append({"key": key, "label": label, "value": value, "type": input_type})
    return render_template("settings.html", settings=settings)


@settings_bp.route("/save", methods=["POST"])
def save():
    for key, _, _ in SETTING_KEYS:
        value = request.form.get(key)
        if value is not None:
            Setting.set(key, value.strip())
    flash("Settings saved", "success")
    return redirect(url_for("settings.index"))
