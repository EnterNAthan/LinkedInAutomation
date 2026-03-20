from datetime import datetime, date

from app.database import db


class ProspectList(db.Model):
    __tablename__ = "prospect_lists"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    prospects = db.relationship("Prospect", backref="list", lazy="dynamic", cascade="all, delete-orphan")

    @property
    def count(self):
        return self.prospects.count()


class Prospect(db.Model):
    __tablename__ = "prospects"

    id = db.Column(db.Integer, primary_key=True)
    list_id = db.Column(db.Integer, db.ForeignKey("prospect_lists.id"), nullable=False)
    linkedin_url = db.Column(db.String(500), nullable=False)
    first_name = db.Column(db.String(100), default="")
    last_name = db.Column(db.String(100), default="")
    company = db.Column(db.String(200), default="")
    title = db.Column(db.String(200), default="")
    email = db.Column(db.String(200), default="")
    status = db.Column(db.String(30), default="new")  # new, connected, messaged, replied
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or "Unknown"


class Campaign(db.Model):
    __tablename__ = "campaigns"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(20), default="draft")  # draft, running, paused, completed
    list_id = db.Column(db.Integer, db.ForeignKey("prospect_lists.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    prospect_list = db.relationship("ProspectList", backref="campaigns")
    steps = db.relationship("CampaignStep", backref="campaign", lazy="dynamic",
                            cascade="all, delete-orphan", order_by="CampaignStep.order")
    enrollments = db.relationship("CampaignProspect", backref="campaign", lazy="dynamic",
                                  cascade="all, delete-orphan")

    @property
    def stats(self):
        total = self.enrollments.count()
        completed = self.enrollments.filter_by(status="completed").count()
        active = self.enrollments.filter_by(status="active").count()
        error = self.enrollments.filter_by(status="error").count()
        waiting = self.enrollments.filter_by(status="waiting").count()
        return {
            "total": total,
            "completed": completed,
            "active": active,
            "error": error,
            "waiting": waiting,
        }

    @property
    def progress(self):
        total = self.enrollments.count()
        if total == 0:
            return 0
        completed = self.enrollments.filter_by(status="completed").count()
        return round(completed / total * 100)


class CampaignStep(db.Model):
    __tablename__ = "campaign_steps"

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey("campaigns.id"), nullable=False)
    order = db.Column(db.Integer, nullable=False, default=0)
    type = db.Column(db.String(30), nullable=False)  # visit, connect, message, wait
    delay_days = db.Column(db.Integer, default=0)  # for wait steps
    delay_hours = db.Column(db.Integer, default=0)
    template_id = db.Column(db.Integer, db.ForeignKey("message_templates.id"), nullable=True)

    template = db.relationship("MessageTemplate")

    @property
    def label(self):
        labels = {
            "visit": "Visit Profile",
            "connect": "Send Connection",
            "message": "Send Message",
            "wait": f"Wait {self.delay_days}d {self.delay_hours}h",
        }
        return labels.get(self.type, self.type)

    @property
    def icon(self):
        icons = {"visit": "eye", "connect": "user-plus", "message": "mail", "wait": "clock"}
        return icons.get(self.type, "circle")


class CampaignProspect(db.Model):
    __tablename__ = "campaign_prospects"

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey("campaigns.id"), nullable=False)
    prospect_id = db.Column(db.Integer, db.ForeignKey("prospects.id"), nullable=False)
    current_step = db.Column(db.Integer, default=0)  # index into campaign steps
    status = db.Column(db.String(20), default="active")  # active, waiting, completed, error
    next_action_at = db.Column(db.DateTime, default=datetime.utcnow)
    error_message = db.Column(db.Text)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)

    prospect = db.relationship("Prospect")

    __table_args__ = (
        db.UniqueConstraint("campaign_id", "prospect_id", name="uq_campaign_prospect"),
    )


class MessageTemplate(db.Model):
    __tablename__ = "message_templates"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(50), default="connection_note")  # connection_note, message
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def render(self, prospect):
        return self.content.format(
            first_name=prospect.first_name or "",
            last_name=prospect.last_name or "",
            company=prospect.company or "",
            title=prospect.title or "",
        )


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(50), nullable=False)
    target_url = db.Column(db.String(500))
    target_name = db.Column(db.String(200))
    campaign_id = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), default="success")
    detail = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class DailyStat(db.Model):
    __tablename__ = "daily_stats"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, default=date.today, nullable=False)
    visits = db.Column(db.Integer, default=0)
    connections = db.Column(db.Integer, default=0)
    messages = db.Column(db.Integer, default=0)
    accepts = db.Column(db.Integer, default=0)

    @classmethod
    def get_today(cls):
        today = date.today()
        stat = cls.query.filter_by(date=today).first()
        if not stat:
            stat = cls(date=today)
            db.session.add(stat)
            db.session.commit()
        return stat

    @classmethod
    def increment(cls, action):
        stat = cls.get_today()
        field_map = {
            "visit": "visits",
            "connect": "connections",
            "message": "messages",
            "accept": "accepts",
        }
        field = field_map.get(action)
        if field:
            setattr(stat, field, getattr(stat, field) + 1)
            db.session.commit()
        return stat


class Setting(db.Model):
    __tablename__ = "settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text, nullable=False)

    @classmethod
    def get(cls, key, default=None):
        s = cls.query.filter_by(key=key).first()
        return s.value if s else default

    @classmethod
    def set(cls, key, value):
        s = cls.query.filter_by(key=key).first()
        if s:
            s.value = str(value)
        else:
            s = cls(key=key, value=str(value))
            db.session.add(s)
        db.session.commit()
