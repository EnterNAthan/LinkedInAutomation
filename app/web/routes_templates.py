from flask import Blueprint, render_template, request, redirect, url_for, flash

from app.database import db
from app.models import MessageTemplate

templates_bp = Blueprint("templates", __name__, url_prefix="/templates")


@templates_bp.route("/")
def index():
    templates = MessageTemplate.query.order_by(MessageTemplate.created_at.desc()).all()
    return render_template("templates.html", templates=templates)


@templates_bp.route("/create", methods=["POST"])
def create():
    name = request.form.get("name", "").strip()
    content = request.form.get("content", "").strip()
    tpl_type = request.form.get("type", "connection_note")

    if not name or not content:
        flash("Name and content are required", "error")
        return redirect(url_for("templates.index"))

    template = MessageTemplate(name=name, content=content, type=tpl_type)
    db.session.add(template)
    db.session.commit()

    flash(f"Template '{name}' created", "success")
    return redirect(url_for("templates.index"))


@templates_bp.route("/<int:template_id>/edit", methods=["POST"])
def edit(template_id):
    template = db.session.get(MessageTemplate, template_id)
    if not template:
        flash("Template not found", "error")
        return redirect(url_for("templates.index"))

    template.name = request.form.get("name", template.name).strip()
    template.content = request.form.get("content", template.content).strip()
    template.type = request.form.get("type", template.type)
    db.session.commit()

    flash(f"Template updated", "success")
    return redirect(url_for("templates.index"))


@templates_bp.route("/<int:template_id>/delete", methods=["POST"])
def delete(template_id):
    template = db.session.get(MessageTemplate, template_id)
    if template:
        db.session.delete(template)
        db.session.commit()
        flash("Template deleted", "success")
    return redirect(url_for("templates.index"))
