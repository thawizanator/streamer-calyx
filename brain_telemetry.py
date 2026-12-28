"""
Local, thread-safe Agent Brain learning telemetry engine for Streamer Calyx.
Stores all rules, learning events, and goal state locally in SQLite (adaptive_tuning.db).
"""
from __future__ import annotations

import contextlib
import datetime
import json
import os
import sqlite3
import threading
from typing import Any, Dict, List, Optional, Tuple

VALID_TRIGGERS = (
    "USER_CORRECTION",
    "ITEM_REJECTED",
    "OUTCOME_FEEDBACK",
    "EXPERIMENT",
    "USER_OVERRIDE",
)

VALID_POSTURES = ("EXPLORE", "BALANCED", "EXPLOIT")

# Seeded defaults directly matching Calyx's codebase heuristics.
SEED_RULES: List[Dict[str, Any]] = [
    {
        "category": "Auto-Clip",
        "rule_key": "autoclip.trigger_offset",
        "display_name": "Trigger Offset (+ baseline)",
        "default_value": "0.30",
    },
    {
        "category": "Auto-Clip",
        "rule_key": "autoclip.manual_threshold",
        "display_name": "Manual Peak Threshold",
        "default_value": "0.75",
    },
    {
        "category": "Auto-Clip",
        "rule_key": "autoclip.desk_thump_sensitivity",
        "display_name": "Desk-Thump Rejection",
        "default_value": "0.55",
    },
    {
        "category": "Auto-Clip",
        "rule_key": "autoclip.cooldown_duration_sec",
        "display_name": "Clip Cooldown (s)",
        "default_value": "60",
    },
    {
        "category": "Auto-Clip",
        "rule_key": "autoclip.weight_pitch",
        "display_name": "Pitch / Hype Weight",
        "default_value": "0.20",
    },
    {
        "category": "Broadcast",
        "rule_key": "deorbit.countdown_seconds",
        "display_name": "De-Orbit Countdown (s)",
        "default_value": "60",
    },
]

DEFAULT_GOAL = {
    "goal_name": "Auto-Clip Precision Rate",
    "current_value": 0.0,
    "target_value": 90.0,
    "unit_label": "%",
    "posture_mode": "BALANCED",
    "exploration_rate": 0.15,
}


def _now_iso() -> str:
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def _clamp_confidence(score: float) -> float:
    return max(0.05, min(0.99, round(float(score), 4)))


def _serialize_val(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, (dict, list)):
        return json.dumps(val, ensure_ascii=False)
    return str(val)


def default_brain_db_path(app_dir: Optional[str] = None) -> str:
    base = app_dir or os.path.join(
        os.environ.get("APPDATA", os.path.expanduser("~")),
        "StreamerCalyx",
    )
    os.makedirs(base, exist_ok=True)
    new_path = os.path.join(base, "adaptive_tuning.db")
    old_path = os.path.join(base, "agent_memory.db")
    if os.path.isfile(old_path) and not os.path.exists(new_path):
        try:
            os.replace(old_path, new_path)
        except OSError:
            pass
    return new_path


class BrainTelemetry:
    """Thread-safe local SQLite learning engine for Streamer Calyx."""

    def __init__(self, db_path: Optional[str] = None, app_dir: Optional[str] = None):
        self.db_path = db_path or default_brain_db_path(app_dir)
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._lock = threading.RLock()
        self._init_db()

    @contextlib.contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS learned_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    rule_key TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    current_value TEXT NOT NULL,
                    default_value TEXT NOT NULL,
                    confidence_score REAL NOT NULL DEFAULT 0.5,
                    is_pinned INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS learning_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    trigger_type TEXT NOT NULL,
                    category TEXT NOT NULL,
                    rule_key TEXT,
                    observation TEXT NOT NULL,
                    lesson_learned TEXT NOT NULL,
                    action_taken TEXT NOT NULL,
                    old_value TEXT,
                    new_value TEXT,
                    impact_delta REAL NOT NULL DEFAULT 0.0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS goal_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    goal_name TEXT NOT NULL,
                    current_value REAL NOT NULL DEFAULT 0.0,
                    target_value REAL NOT NULL DEFAULT 90.0,
                    unit_label TEXT NOT NULL DEFAULT '%',
                    posture_mode TEXT NOT NULL DEFAULT 'BALANCED',
                    exploration_rate REAL NOT NULL DEFAULT 0.15,
                    updated_at TEXT NOT NULL
                )
                """
            )

            # Seed default rules idempotently
            for rule in SEED_RULES:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO learned_rules
                        (category, rule_key, display_name, current_value, default_value, confidence_score, is_pinned, updated_at)
                    VALUES (?, ?, ?, ?, ?, 0.5, 0, ?)
                    """,
                    (
                        rule["category"],
                        rule["rule_key"],
                        rule["display_name"],
                        rule["default_value"],
                        rule["default_value"],
                        now,
                    ),
                )

            # Seed single-row goal state
            conn.execute(
                """
                INSERT OR IGNORE INTO goal_state
                    (id, goal_name, current_value, target_value, unit_label, posture_mode, exploration_rate, updated_at)
                VALUES (1, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    DEFAULT_GOAL["goal_name"],
                    DEFAULT_GOAL["current_value"],
                    DEFAULT_GOAL["target_value"],
                    DEFAULT_GOAL["unit_label"],
                    DEFAULT_GOAL["posture_mode"],
                    DEFAULT_GOAL["exploration_rate"],
                    now,
                ),
            )
            conn.commit()

    def record_learning_event(
        self,
        trigger_type: str,
        category: str,
        observation: str,
        lesson_learned: str,
        rule_key: Optional[str] = None,
        new_value: Any = None,
        confidence_delta: float = 0.0,
        impact_delta: float = 0.0,
        action_taken: str = "",
    ) -> Dict[str, Any]:
        """Logs a learning event and updates the target rule unless pinned by the user."""
        trig = str(trigger_type or "USER_CORRECTION").strip().upper()
        if trig not in VALID_TRIGGERS:
            trig = "USER_CORRECTION"
        now = _now_iso()
        old_val_str = ""
        new_val_str = _serialize_val(new_value) if new_value is not None else ""
        final_action = str(action_taken or "").strip()

        with self._lock, self._connect() as conn:
            if rule_key:
                row = conn.execute(
                    "SELECT * FROM learned_rules WHERE rule_key = ?", (rule_key,)
                ).fetchone()
                if row is not None:
                    old_val_str = str(row["current_value"])
                    is_pinned = int(row["is_pinned"] or 0)
                    if is_pinned == 1:
                        final_action = (
                            f"{final_action} (Skipped rule update: Pinned by user)".strip()
                            if final_action
                            else "(Skipped rule update: Pinned by user)"
                        )
                        new_val_str = old_val_str
                    else:
                        updated_val = new_val_str if new_value is not None else old_val_str
                        new_conf = _clamp_confidence(float(row["confidence_score"]) + float(confidence_delta))
                        conn.execute(
                            """
                            UPDATE learned_rules
                               SET current_value = ?, confidence_score = ?, updated_at = ?
                             WHERE rule_key = ?
                            """,
                            (updated_val, new_conf, now, rule_key),
                        )
                        new_val_str = updated_val
                        if not final_action:
                            if updated_val != old_val_str:
                                final_action = f"Updated {rule_key}: {old_val_str} -> {updated_val}"
                            else:
                                final_action = f"Adjusted confidence for {rule_key} -> {new_conf:.2f}"
                else:
                    if not final_action:
                        final_action = "Logged observation (rule not registered)"
            else:
                if not final_action:
                    final_action = "Logged observation"

            cur = conn.execute(
                """
                INSERT INTO learning_events
                    (timestamp, trigger_type, category, rule_key, observation, lesson_learned, action_taken, old_value, new_value, impact_delta)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    trig,
                    str(category or "General"),
                    rule_key,
                    str(observation or ""),
                    str(lesson_learned or ""),
                    final_action,
                    old_val_str,
                    new_val_str,
                    round(float(impact_delta), 4),
                ),
            )
            event_id = int(cur.lastrowid or 0)
            conn.commit()

            ev = conn.execute(
                "SELECT * FROM learning_events WHERE id = ?", (event_id,)
            ).fetchone()
            return dict(ev) if ev else {}

    def process_feedback_diff(
        self,
        item_id: str,
        feedback_type: str,
        before_data: Optional[Dict[str, Any]] = None,
        after_data: Optional[Dict[str, Any]] = None,
        reason: str = "",
        category: str = "Auto-Clip",
    ) -> List[Dict[str, Any]]:
        """Compares before_data vs after_data and translates deltas into learned rules & lessons."""
        before = dict(before_data) if isinstance(before_data, dict) else {}
        after = dict(after_data) if isinstance(after_data, dict) else {}
        ft = str(feedback_type or "USER_CORRECTION").strip().upper()
        if ft not in VALID_TRIGGERS:
            ft = "USER_CORRECTION"

        events: List[Dict[str, Any]] = []
        changed_keys = [
            k for k in set(before.keys()) | set(after.keys())
            if before.get(k) != after.get(k)
        ]

        if not changed_keys:
            obs = f"Feedback on '{item_id or 'item'}'" + (f": {reason}" if reason else "")
            lesson = (
                "Item rejected by user; review threshold/sensitivity heuristics."
                if ft == "ITEM_REJECTED"
                else "User feedback recorded without direct parameter change."
            )
            conf_delta = -0.05 if ft == "ITEM_REJECTED" else 0.02
            ev = self.record_learning_event(
                trigger_type=ft,
                category=category,
                rule_key=None,
                observation=obs,
                lesson_learned=reason or lesson,
                confidence_delta=conf_delta,
                impact_delta=-1.0 if ft == "ITEM_REJECTED" else 0.0,
            )
            events.append(ev)
            return events

        for key in sorted(changed_keys):
            old_v = before.get(key)
            new_v = after.get(key)
            rule_key = key if "." in key else self._infer_rule_key(category, key)
            obs = f"Manual change on '{item_id or key}': {old_v} -> {new_v}"
            if reason:
                obs += f" ({reason})"
            lesson = self._derive_lesson(key, old_v, new_v, ft, reason)
            events.append(
                self.record_learning_event(
                    trigger_type=ft,
                    category=category,
                    rule_key=rule_key,
                    observation=obs,
                    lesson_learned=lesson,
                    new_value=new_v,
                    confidence_delta=0.06 if ft != "ITEM_REJECTED" else -0.06,
                    impact_delta=1.0 if ft != "ITEM_REJECTED" else -1.0,
                )
            )
        return events

    def process_outcome_metric(
        self,
        rule_key: str,
        metric_name: str,
        delta: float,
        success: bool = True,
        observation: str = "",
        category: str = "Auto-Clip",
    ) -> Dict[str, Any]:
        """Links real-world evaluation metrics back to a rule's confidence and goal_state."""
        conf_delta = 0.05 if success else -0.07
        obs = observation or f"Outcome metric '{metric_name}' recorded (delta={delta:+.2f})"
        lesson = (
            f"Positive outcome on '{metric_name}' reinforced rule confidence."
            if success
            else f"Negative outcome on '{metric_name}' reduced rule confidence."
        )
        ev = self.record_learning_event(
            trigger_type="OUTCOME_FEEDBACK",
            category=category,
            rule_key=rule_key,
            observation=obs,
            lesson_learned=lesson,
            confidence_delta=conf_delta,
            impact_delta=float(delta),
        )
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM goal_state WHERE id = 1").fetchone()
            if row:
                cur_val = float(row["current_value"])
                tgt_val = max(1.0, float(row["target_value"]))
                new_val = max(0.0, min(tgt_val, round(cur_val + float(delta), 2)))
                conn.execute(
                    "UPDATE goal_state SET current_value = ?, updated_at = ? WHERE id = 1",
                    (new_val, _now_iso()),
                )
                conn.commit()
        return ev

    def toggle_pin(self, rule_key: str) -> Optional[Dict[str, Any]]:
        """Toggles is_pinned (0/1) on a rule."""
        now = _now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM learned_rules WHERE rule_key = ?", (rule_key,)
            ).fetchone()
            if not row:
                return None
            new_pin = 0 if int(row["is_pinned"] or 0) == 1 else 1
            conn.execute(
                "UPDATE learned_rules SET is_pinned = ?, updated_at = ? WHERE rule_key = ?",
                (new_pin, now, rule_key),
            )
            conn.commit()
            updated = conn.execute(
                "SELECT * FROM learned_rules WHERE rule_key = ?", (rule_key,)
            ).fetchone()
            return dict(updated) if updated else None

    def reset_rule(self, rule_key: str) -> Optional[Dict[str, Any]]:
        """Restores a rule's default_value, resets confidence to 0.5, and logs USER_OVERRIDE."""
        now = _now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM learned_rules WHERE rule_key = ?", (rule_key,)
            ).fetchone()
            if not row:
                return None
            old_val = str(row["current_value"])
            def_val = str(row["default_value"])
            cat = str(row["category"])
            conn.execute(
                """
                UPDATE learned_rules
                   SET current_value = ?, confidence_score = 0.5, updated_at = ?
                 WHERE rule_key = ?
                """,
                (def_val, now, rule_key),
            )
            conn.execute(
                """
                INSERT INTO learning_events
                    (timestamp, trigger_type, category, rule_key, observation, lesson_learned, action_taken, old_value, new_value, impact_delta)
                VALUES (?, 'USER_OVERRIDE', ?, ?, ?, ?, ?, ?, ?, 0.0)
                """,
                (
                    now,
                    cat,
                    rule_key,
                    f"User reset '{row['display_name']}' to default.",
                    "Manual override restored baseline value and reset confidence to 50%.",
                    f"Reset {rule_key}: {old_val} -> {def_val} (confidence -> 0.50)",
                    old_val,
                    def_val,
                ),
            )
            conn.commit()
            updated = conn.execute(
                "SELECT * FROM learned_rules WHERE rule_key = ?", (rule_key,)
            ).fetchone()
            return dict(updated) if updated else None

    def get_overview(self, event_limit: int = 50, trigger_filter: Optional[str] = None) -> Dict[str, Any]:
        """Returns goal_state, summary stats, grouped learned_rules, and recent learning_events."""
        with self._lock, self._connect() as conn:
            g_row = conn.execute("SELECT * FROM goal_state WHERE id = 1").fetchone()
            goal = dict(g_row) if g_row else dict(DEFAULT_GOAL)

            r_rows = conn.execute(
                "SELECT * FROM learned_rules ORDER BY category ASC, display_name ASC"
            ).fetchall()
            grouped_rules: Dict[str, List[Dict[str, Any]]] = {}
            all_rules: List[Dict[str, Any]] = []
            pinned_count = 0
            conf_sum = 0.0
            for r in r_rows:
                rd = dict(r)
                all_rules.append(rd)
                grouped_rules.setdefault(rd["category"], []).append(rd)
                if int(rd.get("is_pinned") or 0) == 1:
                    pinned_count += 1
                conf_sum += float(rd.get("confidence_score") or 0.0)

            limit = max(1, min(200, int(event_limit or 50)))
            tf = (trigger_filter or "").strip().upper()
            if tf and tf in VALID_TRIGGERS:
                e_rows = conn.execute(
                    "SELECT * FROM learning_events WHERE trigger_type = ? ORDER BY id DESC LIMIT ?",
                    (tf, limit),
                ).fetchall()
            else:
                e_rows = conn.execute(
                    "SELECT * FROM learning_events ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            events = [dict(e) for e in e_rows]

            total_events = int(
                conn.execute("SELECT COUNT(*) FROM learning_events").fetchone()[0]
            )
            avg_conf = round(conf_sum / len(all_rules), 4) if all_rules else 0.0

            return {
                "goal_state": goal,
                "summary": {
                    "total_rules": len(all_rules),
                    "pinned_rules": pinned_count,
                    "total_events": total_events,
                    "avg_confidence": avg_conf,
                },
                "rules_by_category": grouped_rules,
                "learned_rules": all_rules,
                "learning_events": events,
            }

    @staticmethod
    def _infer_rule_key(category: str, key: str) -> str:
        prefix = "deorbit" if "deorbit" in (category or "").lower() or "countdown" in key.lower() else "autoclip"
        return f"{prefix}.{key}"

    @staticmethod
    def _derive_lesson(key: str, old_v: Any, new_v: Any, ft: str, reason: str) -> str:
        if reason:
            return reason
        try:
            ov = float(old_v)
            nv = float(new_v)
            direction = "increased" if nv > ov else "decreased"
            return f"User {direction} '{key}' from {old_v} to {new_v} to tune future behavior."
        except (TypeError, ValueError):
            if ft == "ITEM_REJECTED":
                return f"Rejected value for '{key}' ({old_v}); adjusted preference to {new_v}."
            return f"Adjusted '{key}' from '{old_v}' to '{new_v}'."
