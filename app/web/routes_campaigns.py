from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify

from app.database import db
from app.models import (
    Campaign, CampaignStep, CampaignProspect,
    ProspectList, Prospect, MessageTemplate,
)

campaigns_bp = Blueprint("campaigns", __name__, url_prefix="/campaigns")


@campaigns_bp.route("/")
def index():
    campaigns = Campaign.query.order_by(Campaign.created_at.desc()).all()
    return render_template("campaigns.html", campaigns=campaigns)


@campaigns_bp.route("/new")
def new():
    lists = ProspectList.query.order_by(ProspectList.created_at.desc()).all()
    templates = MessageTemplate.query.order_by(MessageTemplate.created_at.desc()).all()
    templates_json = [{"id": t.id, "name": t.name, "type": t.type} for t in templates]
    return render_template("campaign_editor.html", campaign=None, lists=lists, templates=templates, templates_json=templates_json)


@campaigns_bp.route("/create", methods=["POST"])
def create():
    name = request.form.get("name", "").strip()
    list_id = request.form.get("list_id")

    if not name:
        flash("Campaign name is required", "error")
        return redirect(url_for("campaigns.new"))

    campaign = Campaign(
        name=name,
        list_id=int(list_id) if list_id else None,
    )
    db.session.add(campaign)
    db.session.commit()

    # Parse steps from form
    _save_steps(campaign)

    flash(f"Campaign '{name}' created", "success")
    return redirect(url_for("campaigns.detail", campaign_id=campaign.id))


@campaigns_bp.route("/<int:campaign_id>")
def detail(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign:
        flash("Campaign not found", "error")
        return redirect(url_for("campaigns.index"))

    enrollments = campaign.enrollments.join(CampaignProspect.prospect).all()
    steps = campaign.steps.order_by(CampaignStep.order).all()
    lists = ProspectList.query.order_by(ProspectList.created_at.desc()).all()
    return render_template(
        "campaign_detail.html",
        campaign=campaign,
        enrollments=enrollments,
        steps=steps,
        lists=lists,
    )


@campaigns_bp.route("/<int:campaign_id>/edit")
def edit(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign:
        flash("Campaign not found", "error")
        return redirect(url_for("campaigns.index"))
    lists = ProspectList.query.order_by(ProspectList.created_at.desc()).all()
    templates = MessageTemplate.query.order_by(MessageTemplate.created_at.desc()).all()
    templates_json = [{"id": t.id, "name": t.name, "type": t.type} for t in templates]
    return render_template("campaign_editor.html", campaign=campaign, lists=lists, templates=templates, templates_json=templates_json)


@campaigns_bp.route("/<int:campaign_id>/update", methods=["POST"])
def update(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign:
        flash("Campaign not found", "error")
        return redirect(url_for("campaigns.index"))

    campaign.name = request.form.get("name", campaign.name).strip()
    list_id = request.form.get("list_id")
    campaign.list_id = int(list_id) if list_id else campaign.list_id

    # Clear old steps, save new
    CampaignStep.query.filter_by(campaign_id=campaign.id).delete()
    db.session.flush()
    _save_steps(campaign)

    flash("Campaign updated", "success")
    return redirect(url_for("campaigns.detail", campaign_id=campaign.id))


@campaigns_bp.route("/<int:campaign_id>/start", methods=["POST"])
def start(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign:
        return redirect(url_for("campaigns.index"))

    if campaign.steps.count() == 0:
        flash("Add at least one step before starting", "error")
        return redirect(url_for("campaigns.edit", campaign_id=campaign_id))

    if not campaign.list_id:
        flash("Assign a prospect list before starting", "error")
        return redirect(url_for("campaigns.edit", campaign_id=campaign_id))

    # Enroll all prospects from the list that aren't already enrolled
    prospect_list = db.session.get(ProspectList, campaign.list_id)
    if prospect_list:
        existing_ids = {cp.prospect_id for cp in campaign.enrollments.all()}
        for prospect in prospect_list.prospects.all():
            if prospect.id not in existing_ids:
                cp = CampaignProspect(
                    campaign_id=campaign.id,
                    prospect_id=prospect.id,
                    current_step=0,
                    status="active",
                    next_action_at=datetime.utcnow(),
                )
                db.session.add(cp)

    campaign.status = "running"
    db.session.commit()
    flash(f"Campaign '{campaign.name}' started with {campaign.enrollments.count()} prospects", "success")
    return redirect(url_for("campaigns.detail", campaign_id=campaign_id))


@campaigns_bp.route("/<int:campaign_id>/pause", methods=["POST"])
def pause(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if campaign:
        campaign.status = "paused"
        db.session.commit()
        flash("Campaign paused", "success")
    return redirect(url_for("campaigns.detail", campaign_id=campaign_id))


@campaigns_bp.route("/<int:campaign_id>/resume", methods=["POST"])
def resume(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if campaign:
        campaign.status = "running"
        db.session.commit()
        flash("Campaign resumed", "success")
    return redirect(url_for("campaigns.detail", campaign_id=campaign_id))


@campaigns_bp.route("/<int:campaign_id>/delete", methods=["POST"])
def delete(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if campaign:
        db.session.delete(campaign)
        db.session.commit()
        flash("Campaign deleted", "success")
    return redirect(url_for("campaigns.index"))


@campaigns_bp.route("/<int:campaign_id>/add-list", methods=["POST"])
def add_list(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign:
        flash("Campaign not found", "error")
        return redirect(url_for("campaigns.index"))

    list_id = request.form.get("list_id")
    if not list_id:
        flash("No list selected", "error")
        return redirect(url_for("campaigns.detail", campaign_id=campaign_id))

    prospect_list = db.session.get(ProspectList, int(list_id))
    if not prospect_list:
        flash("List not found", "error")
        return redirect(url_for("campaigns.detail", campaign_id=campaign_id))

    existing_ids = {cp.prospect_id for cp in campaign.enrollments.all()}
    added = 0
    for prospect in prospect_list.prospects.all():
        if prospect.id not in existing_ids:
            cp = CampaignProspect(
                campaign_id=campaign.id,
                prospect_id=prospect.id,
                current_step=0,
                status="active",
                next_action_at=datetime.utcnow(),
            )
            db.session.add(cp)
            added += 1

    db.session.commit()
    flash(f"{added} prospect(s) added from '{prospect_list.name}'", "success")
    return redirect(url_for("campaigns.detail", campaign_id=campaign_id))


@campaigns_bp.route("/<int:campaign_id>/reset-errors", methods=["POST"])
def reset_errors(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign:
        flash("Campaign not found", "error")
        return redirect(url_for("campaigns.index"))

    advance = request.form.get("advance") == "1"
    error_enrollments = CampaignProspect.query.filter_by(
        campaign_id=campaign.id, status="error"
    ).all()

    for e in error_enrollments:
        e.status = "active"
        e.next_action_at = datetime.utcnow()
        if advance:
            e.current_step += 1

    db.session.commit()
    action = "advanced to next step" if advance else "reset"
    flash(f"{len(error_enrollments)} prospect(s) {action}", "success")
    return redirect(url_for("campaigns.detail", campaign_id=campaign_id))


@campaigns_bp.route("/api/<int:campaign_id>/stats")
def api_stats(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign:
        return jsonify({}), 404
    return jsonify(campaign.stats)


def _save_steps(campaign):
    """Parse step data from form submission."""
    i = 0
    while True:
        step_type = request.form.get(f"step_{i}_type")
        if step_type is None:
            break

        step = CampaignStep(
            campaign_id=campaign.id,
            order=i,
            type=step_type,
            delay_days=int(request.form.get(f"step_{i}_delay_days", 0)),
            delay_hours=int(request.form.get(f"step_{i}_delay_hours", 0)),
        )
        template_id = request.form.get(f"step_{i}_template_id")
        if template_id:
            step.template_id = int(template_id)

        db.session.add(step)
        i += 1

    db.session.commit()
