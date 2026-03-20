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
_response_event = threading.Event()
_response_data = None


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
    global _response_data
    msg_type = msg.get("type")

    if msg_type == "hello":
        logger.info("Extension says hello: %s", msg.get("status"))
    elif msg_type == "task_result":
        _response_data = msg
        _response_event.set()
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
    """
    global _response_data
    with _ext_lock:
        ws = _ext_ws

    if not ws:
        return {"status": "error", "detail": "Extension not connected"}

    _response_event.clear()
    _response_data = None

    try:
        ws.send(json.dumps({"type": "execute_task", "task": task_dict}))
    except Exception as e:
        return {"status": "error", "detail": f"Failed to send to extension: {e}"}

    # Wait for response
    if _response_event.wait(timeout=timeout):
        return _response_data
    else:
        return {"status": "error", "detail": "Extension task timed out"}
