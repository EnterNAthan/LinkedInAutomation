import logging
from flask_apscheduler import APScheduler

from app.models import Campaign, CampaignProspect
from app.database import db

logger = logging.getLogger(__name__)

scheduler = APScheduler()


def init_scheduler(app):
    scheduler.init_app(app)
    scheduler.start()

    # Check campaign completion every 60 seconds
    scheduler.add_job(
        id="campaign_checker",
        func=check_campaigns,
        trigger="interval",
        seconds=60,
        args=[app],
    )

    # Log running campaigns on startup
    with app.app_context():
        running = Campaign.query.filter_by(status="running").all()
        if running:
            logger.info("Resuming %d running campaigns", len(running))

    logger.info("Scheduler started")


def check_campaigns(app):
    """Mark campaigns as completed when all enrollments are done."""
    with app.app_context():
        campaigns = Campaign.query.filter_by(status="running").all()
        for campaign in campaigns:
            active = campaign.enrollments.filter(
                CampaignProspect.status.in_(["active", "waiting"])
            ).count()
            if active == 0 and campaign.enrollments.count() > 0:
                campaign.status = "completed"
                db.session.commit()
                logger.info("Campaign '%s' completed", campaign.name)
