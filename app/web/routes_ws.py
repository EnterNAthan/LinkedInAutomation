import json
import logging
import threading

from flask import Blueprint
from flask_sock import Sock

logger = logging.getLogger(__name__)

ws_bp = Blueprint("ws", __name__)
sock = Sock()

# Shared state: the active WebSocket connection to the extension
_ext_ws = None
_ext_lock = threading.Lock()

# Pending tasks: task_id -> {"event": Event, "data": None}
_pending = {}
_pending_lock = threading.Lock()


def init_sock(app):
    sock.init_app(app)


@sock.route("/ws/extension")
def extension_ws(ws):
    global _ext_ws
    with _ext_lock:
        _ext_ws = ws
    logger.info("Extension connected via WebSocket")

    try:
        while True:
            raw = ws.receive(timeout=None)
            if raw is None:
                break
            msg = json.loads(raw)
            _handle_extension_message(msg)
    except Exception as e:
        logger.info("Extension WebSocket closed: %s", e)
    finally:
        with _ext_lock:
            if _ext_ws is ws:
                _ext_ws = None
        logger.info("Extension disconnected")


def _handle_extension_message(msg):
    msg_type = msg.get("type")

    if msg_type == "hello":
        logger.info("Extension says hello: %s", msg.get("status"))
    elif msg_type == "task_result":
        task_id = msg.get("task_id")
        with _pending_lock:
            entry = _pending.get(task_id)
        if entry:
            entry["data"] = msg
            entry["event"].set()
        else:
            logger.warning("Received result for unknown task_id: %s", task_id)
    elif msg_type == "pong":
        pass
    else:
        logger.debug("Unknown extension message: %s", msg_type)


def is_extension_connected():
    with _ext_lock:
        return _ext_ws is not None


def send_task_to_extension(task_dict, timeout=300):
    """Send a task to the extension and wait for the result.
    Returns the result dict or None on timeout.
    Thread-safe: multiple callers can wait on different task_ids concurrently.
    """
    task_id = task_dict.get("id", "unknown")

    with _ext_lock:
        ws = _ext_ws

    if not ws:
        return {"status": "error", "detail": "Extension not connected"}

    # Register pending slot for this task
    entry = {"event": threading.Event(), "data": None}
    with _pending_lock:
        _pending[task_id] = entry

    try:
        ws.send(json.dumps({"type": "execute_task", "task": task_dict}))
    except Exception as e:
        with _pending_lock:
            _pending.pop(task_id, None)
        return {"status": "error", "detail": f"Failed to send to extension: {e}"}

    # Wait for response routed back by task_id
    if entry["event"].wait(timeout=timeout):
        result = entry["data"]
    else:
        result = {"status": "error", "detail": "Extension task timed out"}

    # Cleanup
    with _pending_lock:
        _pending.pop(task_id, None)

    return result
