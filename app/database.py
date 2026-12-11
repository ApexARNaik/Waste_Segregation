import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, Union, Dict, Any, List, Callable
from app.config import settings

_approval_listeners: List[Callable[[Dict[str, Any]], None]] = []


def register_approval_listener(listener: Callable[[Dict[str, Any]], None]) -> None:
    """Register a callback invoked when a pending capture transitions to approved."""
    if listener not in _approval_listeners:
        _approval_listeners.append(listener)


def clear_approval_listeners() -> None:
    """Remove all registered approval listeners."""
    _approval_listeners.clear()

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS captures (
    id TEXT PRIMARY KEY,
    image_path TEXT NOT NULL,
    prediction_image_path TEXT,
    source TEXT NOT NULL DEFAULT 'esp32_cam',
    model_id TEXT,
    captured_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending', 'approved', 'rejected')) DEFAULT 'pending',
    reviewed_at TEXT,
    reviewed_by TEXT,
    admin_note TEXT,
    left_result TEXT DEFAULT 'empty',
    right_result TEXT DEFAULT 'empty',
    left_final_class TEXT,
    right_final_class TEXT,
    inference_state TEXT DEFAULT 'detected',
    review_required INTEGER NOT NULL DEFAULT 0,
    review_reason TEXT,
    decision_source TEXT DEFAULT 'vision_only',
    sensor_snapshot_json TEXT,
    segregation_status TEXT NOT NULL DEFAULT 'not_started',
    event_group_id TEXT,
    approval_mode TEXT,
    auto_approve_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS detections (
    id TEXT PRIMARY KEY,
    capture_id TEXT NOT NULL REFERENCES captures(id) ON DELETE CASCADE,
    item_index INTEGER NOT NULL,
    ai_class TEXT NOT NULL CHECK(ai_class IN ('wet', 'dry', 'metal')),
    ai_confidence REAL NOT NULL CHECK(ai_confidence >= 0.0 AND ai_confidence <= 1.0),
    final_class TEXT CHECK(final_class IS NULL OR final_class IN ('wet', 'dry', 'metal')),
    bbox_x REAL NOT NULL,
    bbox_y REAL NOT NULL,
    bbox_width REAL NOT NULL,
    bbox_height REAL NOT NULL,
    raw_model_class TEXT,
    compartment TEXT DEFAULT 'unknown',
    compartment_conflict INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS review_events (
    id TEXT PRIMARY KEY,
    capture_id TEXT NOT NULL REFERENCES captures(id) ON DELETE CASCADE,
    detection_id TEXT REFERENCES detections(id) ON DELETE SET NULL,
    action TEXT NOT NULL CHECK(action IN ('approved', 'rejected', 'classification_changed')),
    previous_class TEXT,
    new_class TEXT,
    reviewer TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS app_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_captures_status ON captures(status);
CREATE INDEX IF NOT EXISTS idx_captures_captured_at ON captures(captured_at);
CREATE INDEX IF NOT EXISTS idx_detections_capture_id ON detections(capture_id);
CREATE INDEX IF NOT EXISTS idx_review_events_capture_id ON review_events(capture_id);
"""


def get_connection(db_path: Optional[Union[Path, str]] = None) -> sqlite3.Connection:
    """Establish and configure a SQLite connection with foreign keys and WAL mode."""
    target_path = Path(db_path) if db_path else settings.DB_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(target_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row

    # Enforce foreign key constraints and WAL journaling mode
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")

    return conn


def migrate_db(conn: sqlite3.Connection) -> None:
    """Safe versioned migration to preserve existing records while adding V2 columns."""
    cursor = conn.cursor()

    # 1. Migrate detections if final_class was NOT NULL
    cursor.execute("PRAGMA table_info(detections);")
    det_cols = cursor.fetchall()
    if det_cols:
        final_class_col = next((col for col in det_cols if col["name"] == "final_class"), None)
        if final_class_col and final_class_col["notnull"] == 1:
            conn.execute("PRAGMA foreign_keys = OFF;")
            conn.execute("""
                CREATE TABLE detections_migration (
                    id TEXT PRIMARY KEY,
                    capture_id TEXT NOT NULL REFERENCES captures(id) ON DELETE CASCADE,
                    item_index INTEGER NOT NULL,
                    ai_class TEXT NOT NULL CHECK(ai_class IN ('wet', 'dry', 'metal')),
                    ai_confidence REAL NOT NULL CHECK(ai_confidence >= 0.0 AND ai_confidence <= 1.0),
                    final_class TEXT CHECK(final_class IS NULL OR final_class IN ('wet', 'dry', 'metal')),
                    bbox_x REAL NOT NULL,
                    bbox_y REAL NOT NULL,
                    bbox_width REAL NOT NULL,
                    bbox_height REAL NOT NULL,
                    raw_model_class TEXT,
                    compartment TEXT DEFAULT 'unknown',
                    compartment_conflict INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
                );
            """)
            conn.execute("""
                INSERT INTO detections_migration (
                    id, capture_id, item_index, ai_class, ai_confidence, final_class,
                    bbox_x, bbox_y, bbox_width, bbox_height, created_at
                )
                SELECT id, capture_id, item_index, ai_class, ai_confidence, final_class,
                       bbox_x, bbox_y, bbox_width, bbox_height, created_at
                FROM detections;
            """)
            conn.execute("DROP TABLE detections;")
            conn.execute("ALTER TABLE detections_migration RENAME TO detections;")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_detections_capture_id ON detections(capture_id);")
            conn.execute("PRAGMA foreign_keys = ON;")

    # 2. Add V2 columns to detections if missing
    cursor.execute("PRAGMA table_info(detections);")
    existing_det_cols = {col["name"] for col in cursor.fetchall()}
    det_v2_cols = [
        ("raw_model_class", "TEXT"),
        ("compartment", "TEXT DEFAULT 'unknown'"),
        ("compartment_conflict", "INTEGER NOT NULL DEFAULT 0"),
    ]
    for col_name, col_def in det_v2_cols:
        if col_name not in existing_det_cols:
            conn.execute(f"ALTER TABLE detections ADD COLUMN {col_name} {col_def};")

    # 3. Add V2 columns to captures if missing
    cursor.execute("PRAGMA table_info(captures);")
    existing_cap_cols = {col["name"] for col in cursor.fetchall()}
    cap_v2_cols = [
        ("left_result", "TEXT DEFAULT 'empty'"),
        ("right_result", "TEXT DEFAULT 'empty'"),
        ("left_final_class", "TEXT"),
        ("right_final_class", "TEXT"),
        ("inference_state", "TEXT DEFAULT 'detected'"),
        ("review_required", "INTEGER NOT NULL DEFAULT 0"),
        ("review_reason", "TEXT"),
        ("decision_source", "TEXT DEFAULT 'vision_only'"),
        ("sensor_snapshot_json", "TEXT"),
        ("segregation_status", "TEXT NOT NULL DEFAULT 'not_started'"),
        ("event_group_id", "TEXT"),
        ("approval_mode", "TEXT"),
        ("auto_approve_at", "TEXT"),
    ]
    for col_name, col_def in cap_v2_cols:
        if col_name not in existing_cap_cols:
            conn.execute(f"ALTER TABLE captures ADD COLUMN {col_name} {col_def};")


def init_db(db_path: Optional[Union[Path, str]] = None) -> None:
    """Initialize database schema safely and apply migrations without losing existing records."""
    conn = get_connection(db_path)
    try:
        with conn:
            conn.executescript(SCHEMA_SQL)
            migrate_db(conn)
    finally:
        conn.close()


def create_capture_with_detections(
    image_path: str,
    prediction_image_path: Optional[str],
    model_id: Optional[str],
    captured_at: Optional[str] = None,
    source: str = "esp32_cam",
    detections: Optional[List[Dict[str, Any]]] = None,
    capture_id: Optional[str] = None,
    db_path: Optional[Union[Path, str]] = None,
    left_result: str = "empty",
    right_result: str = "empty",
    inference_state: str = "detected",
    review_required: bool = False,
    review_reason: Optional[str] = None,
    decision_source: str = "vision_only",
    sensor_snapshot: Optional[Dict[str, Any]] = None,
    segregation_status: str = "not_started",
    event_group_id: Optional[str] = None,
    auto_approve_at: Optional[str] = None,
) -> str:
    """Atomically record a new capture and its detections with pending status."""
    cid = capture_id if capture_id else str(uuid.uuid4())
    now_dt = datetime.now(timezone.utc)
    now_iso = captured_at or now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    sensor_json = json.dumps(sensor_snapshot) if sensor_snapshot is not None else None

    computed_auto_approve_at = auto_approve_at
    if (
        computed_auto_approve_at is None
        and settings.AUTO_APPROVAL_ENABLED
        and inference_state not in ("inference_failed", "model_unavailable")
    ):
        computed_auto_approve_at = (
            now_dt + timedelta(seconds=settings.AUTO_APPROVAL_DELAY_SECONDS)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")

    conn = get_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO captures (
                    id, image_path, prediction_image_path, source, model_id, captured_at, status,
                    left_result, right_result, inference_state, review_required, review_reason,
                    decision_source, sensor_snapshot_json, segregation_status, event_group_id,
                    auto_approve_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    cid,
                    image_path,
                    prediction_image_path,
                    source,
                    model_id,
                    now_iso,
                    left_result,
                    right_result,
                    inference_state,
                    1 if review_required else 0,
                    review_reason,
                    decision_source,
                    sensor_json,
                    segregation_status,
                    event_group_id,
                    computed_auto_approve_at,
                ),
            )

            if detections:
                for idx, det in enumerate(detections):
                    det_id = str(uuid.uuid4())
                    conn.execute(
                        """
                        INSERT INTO detections (
                            id, capture_id, item_index, ai_class, ai_confidence,
                            final_class, bbox_x, bbox_y, bbox_width, bbox_height,
                            raw_model_class, compartment, compartment_conflict
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            det_id,
                            cid,
                            idx,
                            det["ai_class"],
                            float(det["ai_confidence"]),
                            det.get("final_class", None),  # None until admin review
                            float(det["bbox_x"]),
                            float(det["bbox_y"]),
                            float(det["bbox_width"]),
                            float(det["bbox_height"]),
                            det.get("raw_model_class", det["ai_class"]),
                            det.get("compartment", "unknown"),
                            1 if det.get("compartment_conflict", False) else 0,
                        ),
                    )
        return cid
    finally:
        conn.close()


def approve_capture(
    capture_id: str,
    reviewer: str = "admin",
    note: Optional[str] = None,
    db_path: Optional[Union[Path, str]] = None,
    approval_mode: str = "manual",
) -> Dict[str, Any]:
    """
    Atomically and idempotently approve a pending capture.
    - Preserves any corrections made during the countdown.
    - Never overwrites an already approved or rejected record when called automatically.
    - Never auto-approves failed inference or model-unavailable records.
    - Records approval_mode ('manual' or 'automatic') in captures and review_events.
    """
    if approval_mode not in ("manual", "automatic"):
        raise ValueError("approval_mode must be 'manual' or 'automatic'")

    conn = get_connection(db_path)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    transitioned = False
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM captures WHERE id = ?;", (capture_id,))
            cap = cursor.fetchone()
            if not cap:
                raise KeyError(f"Capture {capture_id} not found.")

            # Idempotency & race safety: do not overwrite already reviewed records
            if cap["status"] == "approved":
                return get_capture_by_id(capture_id, db_path=db_path)
            if cap["status"] == "rejected":
                return get_capture_by_id(capture_id, db_path=db_path)

            if approval_mode == "automatic" and cap["inference_state"] in ("inference_failed", "model_unavailable"):
                return get_capture_by_id(capture_id, db_path=db_path)

            # Update final_class ONLY for unreviewed detections (preserves admin corrections)
            cursor.execute(
                """
                UPDATE detections
                SET final_class = ai_class
                WHERE capture_id = ? AND final_class IS NULL;
                """,
                (capture_id,),
            )

            effective_reviewer = "auto_approval" if approval_mode == "automatic" else reviewer
            effective_note = note if note else (
                "Automatically approved after countdown" if approval_mode == "automatic" else "Manually approved"
            )

            # Atomic conditional update ensures only pending records transition to approved
            cursor.execute(
                """
                UPDATE captures
                SET status = 'approved',
                    approval_mode = ?,
                    reviewed_at = ?,
                    reviewed_by = ?,
                    admin_note = COALESCE(NULLIF(?, ''), admin_note),
                    left_final_class = COALESCE(left_final_class, left_result, 'empty'),
                    right_final_class = COALESCE(right_final_class, right_result, 'empty')
                WHERE id = ? AND status = 'pending';
                """,
                (approval_mode, now_iso, effective_reviewer, note or "", capture_id),
            )

            if cursor.rowcount > 0:
                transitioned = True
                event_id = str(uuid.uuid4())
                cursor.execute(
                    """
                    INSERT INTO review_events (id, capture_id, action, new_class, reviewer, note)
                    VALUES (?, ?, 'approved', ?, ?, ?);
                    """,
                    (event_id, capture_id, approval_mode, effective_reviewer, effective_note),
                )

        result = get_capture_by_id(capture_id, db_path=db_path)
        if transitioned and result:
            for listener in list(_approval_listeners):
                try:
                    listener(result)
                except Exception:
                    pass
        return result
    finally:
        conn.close()


def process_due_auto_approvals(
    delay_seconds: Optional[float] = None,
    db_path: Optional[Union[Path, str]] = None,
) -> List[str]:
    """
    Find all pending captures whose auto-approval countdown has elapsed and
    approve them atomically. Handles pending records across backend restarts.
    """
    delay = int(round(delay_seconds if delay_seconds is not None else settings.AUTO_APPROVAL_DELAY_SECONDS))
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id
            FROM captures
            WHERE status = 'pending'
              AND COALESCE(inference_state, 'detected') NOT IN ('inference_failed', 'model_unavailable')
              AND (
                (auto_approve_at IS NOT NULL AND auto_approve_at <= ?)
                OR (auto_approve_at IS NULL AND datetime(captured_at, '+' || ? || ' seconds') <= datetime(?))
              )
            ORDER BY captured_at ASC;
            """,
            (now_iso, delay, now_iso),
        )
        due_ids = [row["id"] for row in cursor.fetchall()]
    finally:
        conn.close()

    approved_ids: List[str] = []
    for cid in due_ids:
        updated = approve_capture(
            capture_id=cid,
            reviewer="auto_approval",
            note=f"Automatically approved after {delay}s countdown",
            db_path=db_path,
            approval_mode="automatic",
        )
        if updated and updated.get("status") == "approved" and updated.get("approval_mode") == "automatic":
            approved_ids.append(cid)
    return approved_ids


def reject_capture(
    capture_id: str,
    reviewer: str = "admin",
    note: Optional[str] = None,
    db_path: Optional[Union[Path, str]] = None,
) -> Dict[str, Any]:
    """
    Reject a capture in a transaction and log audit event.
    """
    conn = get_connection(db_path)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    transitioned = False
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM captures WHERE id = ?;", (capture_id,))
            cap = cursor.fetchone()
            if not cap:
                raise KeyError(f"Capture {capture_id} not found.")

            cursor.execute(
                """
                UPDATE captures
                SET status = 'rejected', reviewed_at = ?, reviewed_by = ?, admin_note = ?
                WHERE id = ?;
                """,
                (now_iso, reviewer, note, capture_id),
            )

            event_id = str(uuid.uuid4())
            cursor.execute(
                """
                INSERT INTO review_events (id, capture_id, action, reviewer, note)
                VALUES (?, ?, 'rejected', ?, ?);
                """,
                (event_id, capture_id, reviewer, note),
            )

        return get_capture_by_id(capture_id, db_path=db_path)
    finally:
        conn.close()


def correct_detection_class(
    detection_id: str,
    new_class: str,
    reviewer: str = "admin",
    note: Optional[str] = None,
    db_path: Optional[Union[Path, str]] = None,
) -> Dict[str, Any]:
    """
    Update final_class for a detection and log audit trail in review_events.
    Preserves original ai_class and ai_confidence.
    """
    if new_class not in ("wet", "dry", "metal"):
        raise ValueError(f"Invalid class: {new_class}. Allowed: 'wet', 'dry', 'metal'")

    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM detections WHERE id = ?;", (detection_id,))
            det = cursor.fetchone()
            if not det:
                raise KeyError(f"Detection {detection_id} not found.")

            prev_class = det["final_class"] if det["final_class"] is not None else det["ai_class"]
            capture_id = det["capture_id"]

            cursor.execute(
                """
                UPDATE detections
                SET final_class = ?
                WHERE id = ?;
                """,
                (new_class, detection_id),
            )

            event_id = str(uuid.uuid4())
            cursor.execute(
                """
                INSERT INTO review_events (
                    id, capture_id, detection_id, action, previous_class, new_class, reviewer, note
                )
                VALUES (?, ?, ?, 'classification_changed', ?, ?, ?, ?);
                """,
                (event_id, capture_id, detection_id, prev_class, new_class, reviewer, note),
            )

            cursor.execute("SELECT * FROM detections WHERE id = ?;", (detection_id,))
            updated_det = dict(cursor.fetchone())
            return updated_det
    finally:
        conn.close()


def get_capture_by_id(
    capture_id: str,
    db_path: Optional[Union[Path, str]] = None
) -> Optional[Dict[str, Any]]:
    """Retrieve full capture details with detections and review events."""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM captures WHERE id = ?;", (capture_id,))
        cap_row = cursor.fetchone()
        if not cap_row:
            return None

        cap_dict = dict(cap_row)

        cursor.execute("SELECT * FROM detections WHERE capture_id = ? ORDER BY item_index;", (capture_id,))
        cap_dict["detections"] = [dict(r) for r in cursor.fetchall()]

        cursor.execute("SELECT * FROM review_events WHERE capture_id = ? ORDER BY created_at DESC;", (capture_id,))
        cap_dict["review_events"] = [dict(r) for r in cursor.fetchall()]

        return cap_dict
    finally:
        conn.close()


def list_captures(
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db_path: Optional[Union[Path, str]] = None,
) -> List[Dict[str, Any]]:
    """Query captures with optional status filter and their associated detections."""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        if status:
            cursor.execute(
                """
                SELECT * FROM captures
                WHERE status = ?
                ORDER BY captured_at DESC
                LIMIT ? OFFSET ?;
                """,
                (status, limit, offset),
            )
        else:
            cursor.execute(
                """
                SELECT * FROM captures
                ORDER BY captured_at DESC
                LIMIT ? OFFSET ?;
                """,
                (limit, offset),
            )

        captures = [dict(r) for r in cursor.fetchall()]
        for cap in captures:
            cursor.execute(
                "SELECT * FROM detections WHERE capture_id = ? ORDER BY item_index;",
                (cap["id"],)
            )
            cap["detections"] = [dict(d) for d in cursor.fetchall()]

        return captures
    finally:
        conn.close()


def correct_capture_compartments(
    capture_id: str,
    left_final_class: Optional[str] = None,
    right_final_class: Optional[str] = None,
    reviewer: str = "admin",
    note: Optional[str] = None,
    db_path: Optional[Union[Path, str]] = None,
) -> Dict[str, Any]:
    """
    Independently update left and/or right compartment final classifications
    and record an audit trail in review_events.
    """
    valid_left = {"wet", "dry", "empty"}
    valid_right = {"metal", "empty"}

    if left_final_class is not None and left_final_class not in valid_left:
        raise ValueError(f"Invalid left compartment class: {left_final_class}. Allowed: {sorted(valid_left)}")
    if right_final_class is not None and right_final_class not in valid_right:
        raise ValueError(f"Invalid right compartment class: {right_final_class}. Allowed: {sorted(valid_right)}")

    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM captures WHERE id = ?;", (capture_id,))
            cap = cursor.fetchone()
            if not cap:
                raise KeyError(f"Capture {capture_id} not found.")

            if left_final_class is not None:
                prev_left = cap["left_final_class"] or cap["left_result"] or "empty"
                cursor.execute(
                    "UPDATE captures SET left_final_class = ? WHERE id = ?;",
                    (left_final_class, capture_id),
                )
                cursor.execute(
                    """
                    INSERT INTO review_events (
                        id, capture_id, action, previous_class, new_class, reviewer, note
                    )
                    VALUES (?, ?, 'classification_changed', ?, ?, ?, ?);
                    """,
                    (
                        str(uuid.uuid4()),
                        capture_id,
                        f"left:{prev_left}",
                        f"left:{left_final_class}",
                        reviewer,
                        note or f"Left compartment corrected to {left_final_class}",
                    ),
                )

            if right_final_class is not None:
                prev_right = cap["right_final_class"] or cap["right_result"] or "empty"
                cursor.execute(
                    "UPDATE captures SET right_final_class = ? WHERE id = ?;",
                    (right_final_class, capture_id),
                )
                cursor.execute(
                    """
                    INSERT INTO review_events (
                        id, capture_id, action, previous_class, new_class, reviewer, note
                    )
                    VALUES (?, ?, 'classification_changed', ?, ?, ?, ?);
                    """,
                    (
                        str(uuid.uuid4()),
                        capture_id,
                        f"right:{prev_right}",
                        f"right:{right_final_class}",
                        reviewer,
                        note or f"Right compartment corrected to {right_final_class}",
                    ),
                )

        return get_capture_by_id(capture_id, db_path=db_path)
    finally:
        conn.close()


def update_segregation_status(
    capture_id: str,
    segregation_status: str,
    reviewer: str = "admin",
    note: Optional[str] = None,
    db_path: Optional[Union[Path, str]] = None,
) -> Dict[str, Any]:
    """
    Explicitly update physical segregation status ('not_started', 'pending', 'completed', 'skipped').
    Keeps classification and physical sorting strictly separate.
    """
    allowed = ("not_started", "pending", "completed", "skipped")
    if segregation_status not in allowed:
        raise ValueError(f"Invalid segregation_status: {segregation_status}. Allowed: {allowed}")

    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM captures WHERE id = ?;", (capture_id,))
            if not cursor.fetchone():
                raise KeyError(f"Capture {capture_id} not found.")

            cursor.execute(
                "UPDATE captures SET segregation_status = ? WHERE id = ?;",
                (segregation_status, capture_id),
            )
            cursor.execute(
                """
                INSERT INTO review_events (id, capture_id, action, new_class, reviewer, note)
                VALUES (?, ?, 'classification_changed', ?, ?, ?);
                """,
                (
                    str(uuid.uuid4()),
                    capture_id,
                    f"segregation:{segregation_status}",
                    reviewer,
                    note or f"Physical segregation marked as {segregation_status}",
                ),
            )

        return get_capture_by_id(capture_id, db_path=db_path)
    finally:
        conn.close()


def get_runtime_config(db_path: Optional[Union[Path, str]] = None) -> Dict[str, Any]:
    """Return persisted runtime calibration and boundary config merged with settings defaults."""
    defaults: Dict[str, Any] = {
        "moisture_threshold_raw": settings.MOISTURE_THRESHOLD_RAW,
        "compartment_midpoint_x": settings.COMPARTMENT_MIDPOINT_X,
        "compartment_barrier_margin": settings.COMPARTMENT_BARRIER_MARGIN,
        "show_compartment_overlay": settings.SHOW_COMPARTMENT_OVERLAY,
        "model_confidence": settings.MODEL_CONFIDENCE,
        "uncertain_confidence_threshold": settings.UNCERTAIN_CONFIDENCE_THRESHOLD,
        "auto_segregation_enabled": False,
        "dry_zero_established": False,
        "dry_zero_offset_deg": 0,
        "left_open_angle": settings.SERVO_LEFT_OPEN_ANGLE,
        "right_open_angle": settings.SERVO_RIGHT_OPEN_ANGLE,
        "independent_discharge_confirmed": True,
    }
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM app_config;")
        for row in cursor.fetchall():
            k, v = row["key"], row["value"]
            if k in defaults:
                try:
                    defaults[k] = json.loads(v)
                except Exception:
                    defaults[k] = v
        return defaults
    except sqlite3.OperationalError:
        return defaults
    finally:
        conn.close()


def update_runtime_config(
    updates: Dict[str, Any],
    db_path: Optional[Union[Path, str]] = None,
) -> Dict[str, Any]:
    """Persist runtime calibration and boundary configuration updates in app_config."""
    allowed_keys = {
        "moisture_threshold_raw",
        "compartment_midpoint_x",
        "compartment_barrier_margin",
        "show_compartment_overlay",
        "model_confidence",
        "uncertain_confidence_threshold",
        "auto_segregation_enabled",
        "dry_zero_established",
        "dry_zero_offset_deg",
        "left_open_angle",
        "right_open_angle",
        "independent_discharge_confirmed",
    }
    conn = get_connection(db_path)
    try:
        with conn:
            for k, v in updates.items():
                if k in allowed_keys:
                    conn.execute(
                        """
                        INSERT INTO app_config (key, value, updated_at)
                        VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at;
                        """,
                        (k, json.dumps(v)),
                    )
        return get_runtime_config(db_path=db_path)
    finally:
        conn.close()


def list_public_captures(
    limit: int = 20,
    offset: int = 0,
    db_path: Optional[Union[Path, str]] = None,
) -> List[Dict[str, Any]]:
    """
    Query strictly approved captures for public viewing.
    Pending and rejected captures are completely omitted.
    """
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, captured_at, status, model_id, created_at,
                   COALESCE(left_final_class, left_result, 'empty') AS left_result,
                   COALESCE(right_final_class, right_result, 'empty') AS right_result,
                   inference_state, review_required, decision_source, segregation_status
            FROM captures
            WHERE status = 'approved'
            ORDER BY captured_at DESC
            LIMIT ? OFFSET ?;
            """,
            (limit, offset),
        )
        approved_caps = [dict(r) for r in cursor.fetchall()]

        for cap in approved_caps:
            cursor.execute(
                """
                SELECT id, item_index, final_class, ai_confidence, bbox_x, bbox_y, bbox_width, bbox_height,
                       compartment, compartment_conflict
                FROM detections
                WHERE capture_id = ?
                ORDER BY item_index;
                """,
                (cap["id"],),
            )
            cap["detections"] = [dict(d) for d in cursor.fetchall()]
            cap["image_url"] = f"/api/public/images/{cap['id']}"

        return approved_caps
    finally:
        conn.close()


def get_database_stats(
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Union[Path, str]] = None
) -> Dict[str, Any]:
    """Calculate internal admin database metrics."""
    should_close = False
    if conn is None:
        conn = get_connection(db_path)
        should_close = True

    try:
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM captures;")
        total_captures = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM detections;")
        total_detections = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM captures WHERE status = 'pending';")
        pending_captures = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM captures WHERE status = 'approved';")
        approved_captures = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM captures WHERE status = 'rejected';")
        rejected_captures = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COUNT(DISTINCT COALESCE(event_group_id, id))
            FROM captures
            WHERE status = 'approved' AND segregation_status = 'completed';
            """
        )
        completed_segregation_events = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT final_class, COUNT(*) as cnt
            FROM detections
            WHERE final_class IS NOT NULL
            GROUP BY final_class;
            """
        )
        class_counts = {"wet": 0, "dry": 0, "metal": 0}
        for row in cursor.fetchall():
            cls = row["final_class"]
            if cls in class_counts:
                class_counts[cls] = row["cnt"]

        return {
            "total_captures": total_captures,
            "total_detections": total_detections,
            "pending_captures": pending_captures,
            "approved_captures": approved_captures,
            "rejected_captures": rejected_captures,
            "completed_segregation_events": completed_segregation_events,
            "dry_detections": class_counts["dry"],
            "metal_detections": class_counts["metal"],
            "wet_detections": class_counts["wet"],
        }
    finally:
        if should_close:
            conn.close()


def get_public_stats(
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Union[Path, str]] = None
) -> Dict[str, Any]:
    """
    Calculate public waste segregation statistics (strictly approved items only).
    Avoids double-counting multiple frames belonging to the same event_group_id
    by selecting the latest approved capture per event_group_id.
    """
    should_close = False
    if conn is None:
        conn = get_connection(db_path)
        should_close = True

    try:
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM captures WHERE status = 'approved';")
        approved_captures = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM captures WHERE status = 'pending';")
        pending_captures = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COUNT(DISTINCT COALESCE(event_group_id, id))
            FROM captures
            WHERE status = 'approved' AND segregation_status = 'completed';
            """
        )
        completed_segregation_events = cursor.fetchone()[0]

        # Deduplicate frames sharing the same event_group_id (take latest approved capture per group)
        cursor.execute(
            """
            WITH deduplicated_captures AS (
                SELECT id
                FROM captures c1
                WHERE c1.status = 'approved'
                  AND (
                    c1.event_group_id IS NULL
                    OR c1.id = (
                        SELECT c2.id
                        FROM captures c2
                        WHERE c2.status = 'approved'
                          AND c2.event_group_id = c1.event_group_id
                        ORDER BY c2.captured_at DESC, c2.rowid DESC
                        LIMIT 1
                    )
                  )
            )
            SELECT d.final_class, COUNT(*) as cnt
            FROM detections d
            JOIN deduplicated_captures dc ON d.capture_id = dc.id
            GROUP BY d.final_class;
            """
        )
        counts = {"wet": 0, "dry": 0, "metal": 0}
        for row in cursor.fetchall():
            cls = row["final_class"]
            if cls in counts:
                counts[cls] = row["cnt"]

        total_waste_items = counts["wet"] + counts["dry"] + counts["metal"]

        return {
            "approved_captures": approved_captures,
            "pending_captures": pending_captures,
            "completed_segregation_events": completed_segregation_events,
            "total_waste_items": total_waste_items,
            "approved_wet_detections": counts["wet"],
            "approved_dry_detections": counts["dry"],
            "approved_metal_detections": counts["metal"],
            "waste_distribution": {
                "dry": counts["dry"],
                "wet": counts["wet"],
                "metal": counts["metal"],
            },
        }
    finally:
        if should_close:
            conn.close()
