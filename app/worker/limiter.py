import logging
from app.models import DailyStat, Setting

logger = logging.getLogger(__name__)


def can_perform(action):
    """Check if the action is within daily limits."""
    stat = DailyStat.get_today()

    limits = {
        "visit": ("max_visits_per_day", stat.visits),
        "connect": ("max_connections_per_day", stat.connections),
        "message": ("max_messages_per_day", stat.messages),
    }

    if action not in limits:
        return True

    setting_key, current = limits[action]
    max_val = int(Setting.get(setting_key, "999"))

    if current >= max_val:
        logger.warning("Daily limit reached for %s: %d/%d", action, current, max_val)
        return False

    return True


def record_action(action):
    """Record that an action was performed."""
    DailyStat.increment(action)
