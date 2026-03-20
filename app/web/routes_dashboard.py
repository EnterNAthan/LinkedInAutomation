from datetime import date, timedelta

from flask import Blueprint, render_template, jsonify

from app.models import DailyStat, Campaign, ActivityLog
from app.web.routes_ws import is_extension_connected

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def index():
    today = DailyStat.get_today()
    active_campaigns = Campaign.query.filter_by(status="running").all()
    recent_logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(10).all()
    return render_template(
        "dashboard.html",
        stats=today,
        campaigns=active_campaigns,
        logs=recent_logs,
    )


@dashboard_bp.route("/api/stats/week")
def week_stats():
    today = date.today()
    days = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        stat = DailyStat.query.filter_by(date=d).first()
        days.append({
            "date": d.isoformat(),
            "visits": stat.visits if stat else 0,
            "connections": stat.connections if stat else 0,
            "messages": stat.messages if stat else 0,
            "accepts": stat.accepts if stat else 0,
        })
    return jsonify(days)


@dashboard_bp.route("/api/stats/today")
def today_stats():
    stat = DailyStat.get_today()
    return jsonify({
        "visits": stat.visits,
        "connections": stat.connections,
        "messages": stat.messages,
        "accepts": stat.accepts,
    })


@dashboard_bp.route("/api/extension/status")
def extension_status():
    return jsonify({"connected": is_extension_connected()})
