import logging
import threading
from typing import Optional

from app.config import settings
from app.database import process_due_auto_approvals

logger = logging.getLogger(__name__)


class AutoApprovalWorker:
    """
    Background worker that atomically approves eligible pending captures
    once their server-side countdown (AUTO_APPROVAL_DELAY_SECONDS) elapses.
    """

    def __init__(self, poll_interval_seconds: float = 0.5):
        self.poll_interval_seconds = poll_interval_seconds
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def start(self) -> None:
        if not settings.AUTO_APPROVAL_ENABLED:
            logger.info("AutoApprovalWorker disabled (AUTO_APPROVAL_ENABLED=false).")
            return
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                name="AutoApprovalWorker",
                daemon=True,
            )
            self._thread.start()
            logger.info(
                f"AutoApprovalWorker started (delay={settings.AUTO_APPROVAL_DELAY_SECONDS}s)."
            )

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                if settings.AUTO_APPROVAL_ENABLED:
                    approved = process_due_auto_approvals(
                        delay_seconds=settings.AUTO_APPROVAL_DELAY_SECONDS,
                        db_path=settings.DB_PATH,
                    )
                    if approved:
                        logger.info(f"Auto-approved capture(s): {approved}")
            except Exception as exc:
                logger.warning(f"AutoApprovalWorker error: {exc}")
            self._stop_event.wait(self.poll_interval_seconds)


auto_approval_worker = AutoApprovalWorker()
