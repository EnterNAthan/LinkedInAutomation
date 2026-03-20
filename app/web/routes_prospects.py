import csv
import io

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify

from app.database import db
from app.models import ProspectList, Prospect
from app.worker.queue_manager import task_queue, Task, PRIORITY_SCRAPE

prospects_bp = Blueprint("prospects", __name__, url_prefix="/prospects")


@prospects_bp.route("/")
def index():
    lists = ProspectList.query.order_by(ProspectList.created_at.desc()).all()
    return render_template("prospects.html", lists=lists)


@prospects_bp.route("/create", methods=["POST"])
def create_list():
    name = request.form.get("name", "").strip()
    if not name:
        flash("List name is required", "error")
        return redirect(url_for("prospects.index"))

    pl = ProspectList(name=name, description=request.form.get("description", "").strip())
    db.session.add(pl)
    db.session.commit()
    flash(f"List '{name}' created", "success")
    return redirect(url_for("prospects.detail", list_id=pl.id))


@prospects_bp.route("/<int:list_id>")
def detail(list_id):
    pl = db.session.get(ProspectList, list_id)
    if not pl:
        flash("List not found", "error")
        return redirect(url_for("prospects.index"))

    page = request.args.get("page", 1, type=int)
    prospects = pl.prospects.order_by(Prospect.created_at.desc()).paginate(
        page=page, per_page=50, error_out=False
    )
    return render_template("prospect_list.html", list=pl, prospects=prospects)


@prospects_bp.route("/<int:list_id>/upload", methods=["POST"])
def upload_csv(list_id):
    pl = db.session.get(ProspectList, list_id)
    if not pl:
        flash("List not found", "error")
        return redirect(url_for("prospects.index"))

    file = request.files.get("csv_file")
    if not file or not file.filename.endswith(".csv"):
        flash("Please upload a CSV file", "error")
        return redirect(url_for("prospects.detail", list_id=list_id))

    content = file.stream.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))

    count = 0
    for row in reader:
        url = row.get("linkedin_url", "").strip()
        if not url:
            continue
        existing = Prospect.query.filter_by(list_id=list_id, linkedin_url=url).first()
        if existing:
            continue
        p = Prospect(
            list_id=list_id,
            linkedin_url=url,
            first_name=row.get("first_name", "").strip(),
            last_name=row.get("last_name", "").strip(),
            company=row.get("company", "").strip(),
            title=row.get("title", "").strip(),
            email=row.get("email", "").strip(),
        )
        db.session.add(p)
        count += 1

    db.session.commit()
    flash(f"{count} prospects imported", "success")
    return redirect(url_for("prospects.detail", list_id=list_id))


@prospects_bp.route("/<int:list_id>/scrape", methods=["POST"])
def scrape_from_url(list_id):
    search_url = request.form.get("search_url", "").strip()
    if not search_url:
        flash("LinkedIn search URL is required", "error")
        return redirect(url_for("prospects.detail", list_id=list_id))

    max_pages = int(request.form.get("max_pages", 5))
    task = Task(
        priority=PRIORITY_SCRAPE,
        action="scrape",
        payload={"search_url": search_url, "max_pages": max_pages, "list_id": list_id},
    )
    task_queue.put(task)
    flash("Scraping started — prospects will appear shortly", "success")
    return redirect(url_for("prospects.detail", list_id=list_id))


@prospects_bp.route("/<int:list_id>/add", methods=["POST"])
def add_prospect(list_id):
    url = request.form.get("linkedin_url", "").strip()
    if not url:
        flash("LinkedIn URL is required", "error")
        return redirect(url_for("prospects.detail", list_id=list_id))

    existing = Prospect.query.filter_by(list_id=list_id, linkedin_url=url).first()
    if existing:
        flash("Prospect already exists", "error")
        return redirect(url_for("prospects.detail", list_id=list_id))

    p = Prospect(
        list_id=list_id,
        linkedin_url=url,
        first_name=request.form.get("first_name", "").strip(),
        last_name=request.form.get("last_name", "").strip(),
        company=request.form.get("company", "").strip(),
        title=request.form.get("title", "").strip(),
    )
    db.session.add(p)
    db.session.commit()
    flash("Prospect added", "success")
    return redirect(url_for("prospects.detail", list_id=list_id))


@prospects_bp.route("/prospect/<int:prospect_id>/delete", methods=["POST"])
def delete_prospect(prospect_id):
    p = db.session.get(Prospect, prospect_id)
    list_id = p.list_id if p else None
    if p:
        db.session.delete(p)
        db.session.commit()
    return redirect(url_for("prospects.detail", list_id=list_id) if list_id else url_for("prospects.index"))


@prospects_bp.route("/<int:list_id>/delete", methods=["POST"])
def delete_list(list_id):
    pl = db.session.get(ProspectList, list_id)
    if pl:
        db.session.delete(pl)
        db.session.commit()
        flash("List deleted", "success")
    return redirect(url_for("prospects.index"))
