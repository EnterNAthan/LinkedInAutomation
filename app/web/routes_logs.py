from flask import Blueprint, render_template, request, jsonify

from app.models import ActivityLog

logs_bp = Blueprint("logs", __name__, url_prefix="/logs")


@logs_bp.route("/")
def index():
    page = request.args.get("page", 1, type=int)
    action_filter = request.args.get("action", "")
    status_filter = request.args.get("status", "")

    query = ActivityLog.query

    if action_filter:
        query = query.filter_by(action=action_filter)
    if status_filter:
        query = query.filter_by(status=status_filter)

    logs = query.order_by(ActivityLog.created_at.desc()).paginate(
        page=page, per_page=50, error_out=False
    )

    return render_template(
        "logs.html",
        logs=logs,
        action_filter=action_filter,
        status_filter=status_filter,
    )


@logs_bp.route("/api")
def api_logs():
    page = request.args.get("page", 1, type=int)
    action_filter = request.args.get("action", "")

    query = ActivityLog.query
    if action_filter:
        query = query.filter_by(action=action_filter)

    logs = query.order_by(ActivityLog.created_at.desc()).paginate(
        page=page, per_page=50, error_out=False
    )

    return jsonify({
        "logs": [
            {
                "id": l.id,
                "action": l.action,
                "target_url": l.target_url,
                "target_name": l.target_name,
                "status": l.status,
                "detail": l.detail,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs.items
        ],
        "total": logs.total,
        "pages": logs.pages,
        "current_page": logs.page,
    })
