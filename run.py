import os
import signal
import sys

from dotenv import load_dotenv

load_dotenv()

from app import create_app
from app.worker.worker_thread import AutomationWorker
from app.worker.scheduler import init_scheduler

app = create_app()
worker = AutomationWorker(app)


def graceful_shutdown(signum=None, frame=None):
    print("\nShutting down...")
    worker.stop()
    sys.exit(0)


signal.signal(signal.SIGINT, graceful_shutdown)
signal.signal(signal.SIGTERM, graceful_shutdown)


if __name__ == "__main__":
    worker.start()
    init_scheduler(app)

    print("=" * 50)
    print("  LinkedIn Automation running")
    print("  Dashboard: http://localhost:5000")
    print("  Load the extension in chrome://extensions")
    print("=" * 50)

    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
