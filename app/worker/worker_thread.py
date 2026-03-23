import logging
import random
import threading
import time
from datetime import datetime, timedelta

from app.worker.queue_manager import task_queue
from app.worker.limiter import can_perform, record_action
from app.models import (
    Campaign, CampaignStep, CampaignProspect,
    Prospect, ProspectList, ActivityLog, DailyStat, Setting, MessageTemplate,
)
from app.database import db

logger = logging.getLogger(__name__)


class AutomationWorker:
    def __init__(self, app):
        self.app = app
        self._pipeline_thread = None
        self._queue_thread = None
        self._stop_event = threading.Event()
        self._action_count = 0

    def start(self):
        if self._pipeline_thread and self._pipeline_thread.is_alive():
            logger.warning("Worker already running")
            return
        self._stop_event.clear()

        self._pipeline_thread = threading.Thread(
            target=self._run_pipeline, daemon=True, name="PipelineWorker"
        )
        self._queue_thread = threading.Thread(
            target=self._run_queue, daemon=True, name="QueueWorker"
        )
        self._pipeline_thread.start()
        self._queue_thread.start()
        logger.info("Automation worker started (pipeline + queue threads)")

    def stop(self):
        self._stop_event.set()
        logger.info("Automation worker stop requested")

    @property
    def is_running(self):
        return (
            (self._pipeline_thread is not None and self._pipeline_thread.is_alive())
            or (self._queue_thread is not None and self._queue_thread.is_alive())
        )

    def _run_pipeline(self):
        """Thread 1: processes pipeline campaigns only."""
        with self.app.app_context():
            while not self._stop_event.is_set():
                # Quiet hours
                quiet_start = int(Setting.get("quiet_hours_start", "1"))
                quiet_end = int(Setting.get("quiet_hours_end", "7"))
                h = time.localtime().tm_hour
                in_quiet = (quiet_start <= h < quiet_end) if quiet_start < quiet_end else (h >= quiet_start or h < quiet_end)
                if in_quiet:
                    time.sleep(60)
                    continue

                processed = self._process_next_pipeline_action()
                if not processed:
                    time.sleep(5)

    def _run_queue(self):
        """Thread 2: processes manual tasks (scrape, accept) from the queue."""
        with self.app.app_context():
            while not self._stop_event.is_set():
                task = task_queue.get(timeout=1)
                if task:
                    self._handle_queue_task(task)
                    task_queue.task_done()

    def _handle_queue_task(self, task):
        """Handle manually enqueued tasks (scrape, accept)."""
        from app.web.routes_ws import is_extension_connected, send_task_to_extension

        if not is_extension_connected():
            logger.warning("Extension not connected, re-queueing")
            task_queue.put(task)
            time.sleep(5)
            return

        task_dict = {
            "id": f"manual_{task.action}_{id(task)}",
            "action": task.action,
            "payload": task.payload,
        }

        result = send_task_to_extension(task_dict, timeout=300)

        if task.action == "scrape":
            profiles = result.get("profiles", [])
            list_id = task.payload.get("list_id")
            if list_id and profiles:
                for p in profiles:
                    existing = Prospect.query.filter_by(list_id=list_id, linkedin_url=p["linkedin_url"]).first()
                    if not existing:
                        prospect = Prospect(
                            list_id=list_id,
                            linkedin_url=p["linkedin_url"],
                            first_name=p.get("first_name", ""),
                            last_name=p.get("last_name", ""),
                            title=p.get("title", ""),
                            company=p.get("company", ""),
                        )
                        db.session.add(prospect)
                db.session.commit()
            self._log("scrape", task.payload.get("search_url", ""), f"{len(profiles)} profiles")

        elif task.action == "accept":
            accepted = result.get("accepted", [])
            for name in accepted:
                record_action("accept")
                self._log("accept", "", name)

    def _process_next_pipeline_action(self):
        """Find the next pipeline action to execute across all running campaigns."""
        from app.web.routes_ws import is_extension_connected, send_task_to_extension

        if not is_extension_connected():
            return False

        now = datetime.utcnow()

        # Find next ready enrollment
        enrollment = (
            CampaignProspect.query
            .join(Campaign)
            .filter(
                Campaign.status == "running",
                CampaignProspect.status == "active",
                CampaignProspect.next_action_at <= now,
            )
            .order_by(CampaignProspect.next_action_at)
            .first()
        )

        if not enrollment:
            return False

        campaign = db.session.get(Campaign, enrollment.campaign_id)
        prospect = db.session.get(Prospect, enrollment.prospect_id)
        steps = campaign.steps.order_by(CampaignStep.order).all()

        if enrollment.current_step >= len(steps):
            enrollment.status = "completed"
            enrollment.completed_at = now
            db.session.commit()
            self._check_campaign_complete(campaign)
            return True

        step = steps[enrollment.current_step]

        # Handle wait step (no extension needed)
        if step.type == "wait":
            enrollment.current_step += 1
            enrollment.next_action_at = now + timedelta(days=step.delay_days, hours=step.delay_hours)
            enrollment.status = "active"
            db.session.commit()
            logger.info("Prospect %s waiting %dd %dh", prospect.full_name, step.delay_days, step.delay_hours)
            return True

        # Check limits
        if step.type in ("visit", "connect", "message") and not can_perform(step.type):
            return False

        # Build and send task
        payload = {"url": prospect.linkedin_url, "prospect_id": prospect.id}
        if step.type == "connect" and step.template_id:
            template = db.session.get(MessageTemplate, step.template_id)
            if template:
                payload["note"] = template.render(prospect)
        elif step.type == "message" and step.template_id:
            template = db.session.get(MessageTemplate, step.template_id)
            if template:
                payload["message"] = template.render(prospect)

        task_dict = {
            "id": f"pipeline_{campaign.id}_{enrollment.id}_{step.order}",
            "action": step.type,
            "payload": payload,
        }

        result = send_task_to_extension(task_dict, timeout=120)
        status = result.get("status", "error")

        if status == "success":
            record_action(step.type)
            self._log(step.type, prospect.linkedin_url, prospect.full_name, campaign.id)

            enrollment.current_step += 1
            if enrollment.current_step >= len(steps):
                enrollment.status = "completed"
                enrollment.completed_at = datetime.utcnow()
            else:
                next_step = steps[enrollment.current_step]
                if next_step.type == "wait":
                    enrollment.next_action_at = datetime.utcnow() + timedelta(
                        days=next_step.delay_days, hours=next_step.delay_hours
                    )
                    enrollment.current_step += 1
                else:
                    enrollment.next_action_at = datetime.utcnow()
            db.session.commit()
            self._check_campaign_complete(campaign)
        else:
            detail = result.get("detail", "")
            enrollment.status = "error"
            enrollment.error_message = detail
            db.session.commit()
            self._log(step.type, prospect.linkedin_url, prospect.full_name, campaign.id, "error", detail)

        # Human delay between profiles
        self._action_count += 1
        self._inter_profile_delay()

        return True

    def _inter_profile_delay(self):
        min_d = int(Setting.get("min_profile_delay", "30"))
        max_d = int(Setting.get("max_profile_delay", "120"))
        delay = random.uniform(min_d, max_d)

        # Long pause every N actions
        if self._action_count % 10 == 0:
            delay = random.uniform(300, 900)
            logger.info("Long pause: %.0fs after %d actions", delay, self._action_count)

        logger.debug("Inter-profile delay: %.0fs", delay)
        time.sleep(delay)

    def _check_campaign_complete(self, campaign):
        active = campaign.enrollments.filter(
            CampaignProspect.status.in_(["active", "waiting"])
        ).count()
        if active == 0:
            campaign.status = "completed"
            db.session.commit()

    def _log(self, action, url, name, campaign_id=None, status="success", detail=None):
        log = ActivityLog(
            action=action,
            target_url=url,
            target_name=name,
            campaign_id=campaign_id,
            status=status,
            detail=detail,
        )
        db.session.add(log)
        db.session.commit()
