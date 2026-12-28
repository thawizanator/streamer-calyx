"""
Agent Brain Transparency Dashboard tab (PyQt6) for Streamer Calyx.
Displays goal progress, strategy posture, filterable learning events feed,
and active knowledge base rules with confidence bars, pin/lock, and reset controls.
"""
from __future__ import annotations

from typing import Any, Dict, List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from brain_telemetry import VALID_TRIGGERS

_TRIGGER_COLORS = {
    "USER_CORRECTION": "#38bdf8",
    "ITEM_REJECTED": "#f87171",
    "OUTCOME_FEEDBACK": "#34d399",
    "EXPERIMENT": "#a78bfa",
    "USER_OVERRIDE": "#f59e0b",
}


class AgentBrainTab(QWidget):
    """Local transparency dashboard backed by BrainTelemetry (adaptive_tuning.db)."""

    def __init__(self, main_win: Any, brain: Any, parent=None):
        super().__init__(parent)
        self.main_win = main_win
        self.brain = brain

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(10)

        # ---- Top Banner: Goal Progress + Strategy Posture ----
        banner = QGroupBox("🎯 Adaptive Tuning Progress")
        b_lay = QVBoxLayout(banner)
        b_lay.setContentsMargins(10, 8, 10, 10)
        b_lay.setSpacing(6)

        top_row = QHBoxLayout()
        self.lbl_goal_title = QLabel("<b>Auto-Clip Precision Rate</b>")
        self.lbl_goal_title.setStyleSheet("font-size: 13px;")
        top_row.addWidget(self.lbl_goal_title, 1)

        self.lbl_posture = QLabel("BALANCED (ε=0.15)")
        self.lbl_posture.setStyleSheet(
            "font-size: 11px; font-weight: bold; padding: 3px 8px; border-radius: 4px; "
            "border: 1px solid rgba(167, 139, 250, 0.65); color: #a78bfa;"
        )
        top_row.addWidget(self.lbl_posture)

        self.btn_refresh = QPushButton("🔄 Refresh")
        self.btn_refresh.clicked.connect(self.refresh_dashboard)
        top_row.addWidget(self.btn_refresh)
        b_lay.addLayout(top_row)

        self.prog_goal = QProgressBar()
        self.prog_goal.setRange(0, 100)
        self.prog_goal.setValue(0)
        self.prog_goal.setTextVisible(True)
        b_lay.addWidget(self.prog_goal)

        self.lbl_summary = QLabel("0 rules • 0 pinned • 0 events • avg confidence 50%")
        self.lbl_summary.setStyleSheet("font-size: 11px; opacity: 0.85;")
        b_lay.addWidget(self.lbl_summary)
        root.addWidget(banner)

        # ---- Two-Column Body: How I Learned | Active Knowledge Base ----
        body = QHBoxLayout()
        body.setSpacing(10)

        # Main Column: Adjustment History
        grp_feed = QGroupBox("📝 Adjustment History (Local Only)")
        f_lay = QVBoxLayout(grp_feed)
        f_lay.setContentsMargins(8, 8, 8, 8)
        f_lay.setSpacing(6)

        flt_row = QHBoxLayout()
        flt_row.addWidget(QLabel("Filter:"))
        self.combo_trigger = QComboBox()
        self.combo_trigger.addItem("All Triggers", "")
        for t in VALID_TRIGGERS:
            self.combo_trigger.addItem(t, t)
        self.combo_trigger.currentIndexChanged.connect(self.refresh_dashboard)
        flt_row.addWidget(self.combo_trigger, 1)
        f_lay.addLayout(flt_row)

        feed_scroll = QScrollArea()
        feed_scroll.setWidgetResizable(True)
        feed_scroll.setFrameShape(QFrame.Shape.NoFrame)
        feed_container = QWidget()
        self.feed_layout = QVBoxLayout(feed_container)
        self.feed_layout.setContentsMargins(2, 2, 6, 2)
        self.feed_layout.setSpacing(6)
        self.feed_layout.addStretch()
        feed_scroll.setWidget(feed_container)
        f_lay.addWidget(feed_scroll, 1)
        body.addWidget(grp_feed, 3)

        # Side Column: Saved Tuning Preferences
        grp_kb = QGroupBox("🎚️ Saved Tuning Preferences")
        k_lay = QVBoxLayout(grp_kb)
        k_lay.setContentsMargins(8, 8, 8, 8)
        k_lay.setSpacing(6)

        kb_scroll = QScrollArea()
        kb_scroll.setWidgetResizable(True)
        kb_scroll.setFrameShape(QFrame.Shape.NoFrame)
        kb_container = QWidget()
        self.kb_layout = QVBoxLayout(kb_container)
        self.kb_layout.setContentsMargins(2, 2, 6, 2)
        self.kb_layout.setSpacing(8)
        self.kb_layout.addStretch()
        kb_scroll.setWidget(kb_container)
        k_lay.addWidget(kb_scroll, 1)
        body.addWidget(grp_kb, 2)

        root.addLayout(body, 1)
        self.refresh_dashboard()

    def _clear_layout(self, lay: QVBoxLayout) -> None:
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def refresh_dashboard(self) -> None:
        if not self.brain or not hasattr(self.brain, "get_overview"):
            return
        trig = str(self.combo_trigger.currentData() or "")
        ov = self.brain.get_overview(event_limit=50, trigger_filter=trig or None)

        goal = ov.get("goal_state") or {}
        cur = float(goal.get("current_value") or 0.0)
        tgt = max(1.0, float(goal.get("target_value") or 90.0))
        unit = str(goal.get("unit_label") or "%")
        posture = str(goal.get("posture_mode") or "BALANCED")
        eps = float(goal.get("exploration_rate") or 0.15)
        self.lbl_goal_title.setText(f"<b>{goal.get('goal_name', 'Primary Goal')}</b>")
        self.lbl_posture.setText(f"{posture} (ε={eps:.2f})")
        pct = int(round(max(0.0, min(100.0, (cur / tgt) * 100.0))))
        self.prog_goal.setValue(pct)
        self.prog_goal.setFormat(f"{cur:.1f} / {tgt:.1f} {unit} ({pct}%)")

        s = ov.get("summary") or {}
        avg_pct = int(round(float(s.get("avg_confidence") or 0.0) * 100))
        self.lbl_summary.setText(
            f"{s.get('total_rules', 0)} rules • {s.get('pinned_rules', 0)} pinned • "
            f"{s.get('total_events', 0)} events • avg confidence {avg_pct}%"
        )

        # Render Events Feed
        self._clear_layout(self.feed_layout)
        events: List[Dict[str, Any]] = ov.get("learning_events") or []
        if not events:
            lbl_empty = QLabel("<i>No local tuning adjustments recorded yet.</i>")
            lbl_empty.setStyleSheet("opacity: 0.75; padding: 8px;")
            self.feed_layout.addWidget(lbl_empty)
        else:
            for ev in events:
                card = QFrame()
                card.setObjectName("brainEventCard")
                card.setStyleSheet("#brainEventCard { border: 1px solid rgba(128,128,128,0.28); border-radius: 6px; }")
                card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
                cl = QVBoxLayout(card)
                cl.setContentsMargins(8, 6, 8, 6)
                cl.setSpacing(3)

                hdr = QHBoxLayout()
                t_type = str(ev.get("trigger_type") or "")
                t_col = _TRIGGER_COLORS.get(t_type, "#94a3b8")
                badge = QLabel(t_type)
                badge.setStyleSheet(
                    f"font-size: 10px; font-weight: bold; color: {t_col}; "
                    f"border: 1px solid {t_col}; border-radius: 3px; padding: 1px 5px;"
                )
                hdr.addWidget(badge)
                ts_lbl = QLabel(str(ev.get("timestamp") or ""))
                ts_lbl.setStyleSheet("font-size: 10px; opacity: 0.7; border: none;")
                hdr.addWidget(ts_lbl)
                hdr.addStretch()
                delta = float(ev.get("impact_delta") or 0.0)
                if delta != 0.0:
                    d_col = "#34d399" if delta > 0 else "#f87171"
                    dlbl = QLabel(f"{delta:+.2f}")
                    dlbl.setStyleSheet(f"font-size: 10px; font-weight: bold; color: {d_col}; border: none;")
                    hdr.addWidget(dlbl)
                cl.addLayout(hdr)

                obs_lbl = QLabel(str(ev.get("observation") or ""))
                obs_lbl.setWordWrap(True)
                obs_lbl.setStyleSheet("font-size: 11px; font-weight: bold; border: none; padding: 0px;")
                cl.addWidget(obs_lbl)

                les_lbl = QLabel(f"Lesson: {ev.get('lesson_learned', '')}")
                les_lbl.setWordWrap(True)
                les_lbl.setStyleSheet("font-size: 11px; opacity: 0.88; border: none; padding: 0px;")
                cl.addWidget(les_lbl)

                ov_s = str(ev.get("old_value") or "")
                nv_s = str(ev.get("new_value") or "")
                if ov_s or nv_s:
                    diff_lbl = QLabel(f"<code>{ov_s or '—'}</code> → <code>{nv_s or '—'}</code>  •  {ev.get('action_taken', '')}")
                    diff_lbl.setWordWrap(True)
                    diff_lbl.setStyleSheet("font-size: 10px; opacity: 0.8; border: none; padding: 0px;")
                    cl.addWidget(diff_lbl)

                self.feed_layout.addWidget(card)
        self.feed_layout.addStretch()

        # Render Active Knowledge Base grouped by category
        self._clear_layout(self.kb_layout)
        by_cat: Dict[str, List[Dict[str, Any]]] = ov.get("rules_by_category") or {}
        for cat, rules in by_cat.items():
            grp_lbl = QLabel(f"<b>{cat.upper()}</b>")
            grp_lbl.setStyleSheet("font-size: 11px; opacity: 0.85; padding-top: 2px;")
            self.kb_layout.addWidget(grp_lbl)
            for rule in rules:
                rk = str(rule["rule_key"])
                pinned = int(rule.get("is_pinned") or 0) == 1
                conf_pct = int(round(float(rule.get("confidence_score") or 0.5) * 100))

                rc = QFrame()
                rc.setObjectName("brainRuleCard")
                rc.setStyleSheet("#brainRuleCard { border: 1px solid rgba(128,128,128,0.28); border-radius: 6px; }")
                rl = QVBoxLayout(rc)
                rl.setContentsMargins(8, 6, 8, 6)
                rl.setSpacing(4)

                top = QHBoxLayout()
                title = QLabel(f"<b>{rule.get('display_name', rk)}</b>")
                title.setWordWrap(True)
                title.setStyleSheet("font-size: 11px; border: none;")
                top.addWidget(title, 1)
                val_lbl = QLabel(f"<code>{rule.get('current_value', '')}</code>")
                val_lbl.setStyleSheet("font-size: 11px; border: none;")
                top.addWidget(val_lbl)
                rl.addLayout(top)

                bar = QProgressBar()
                bar.setRange(0, 100)
                bar.setValue(conf_pct)
                bar.setFormat(f"Confidence: {conf_pct}%")
                bar.setFixedHeight(16)
                rl.addWidget(bar)

                btns = QHBoxLayout()
                btn_pin = QPushButton("🔒 Pinned" if pinned else "📌 Pin")
                btn_pin.setCheckable(True)
                btn_pin.setChecked(pinned)
                btn_pin.setToolTip("When pinned, automatic learning skips updating this rule.")
                btn_pin.clicked.connect(lambda _=False, key=rk: self._on_toggle_pin(key))
                btns.addWidget(btn_pin)

                btn_rst = QPushButton("↺ Reset")
                btn_rst.setToolTip(f"Reset to default ({rule.get('default_value', '')}) and 50% confidence.")
                btn_rst.clicked.connect(lambda _=False, key=rk: self._on_reset_rule(key))
                btns.addWidget(btn_rst)
                btns.addStretch()
                rl.addLayout(btns)

                self.kb_layout.addWidget(rc)
        self.kb_layout.addStretch()

    def _on_toggle_pin(self, rule_key: str) -> None:
        if self.brain and hasattr(self.brain, "toggle_pin"):
            self.brain.toggle_pin(rule_key)
            self.refresh_dashboard()

    def _on_reset_rule(self, rule_key: str) -> None:
        if self.brain and hasattr(self.brain, "reset_rule"):
            self.brain.reset_rule(rule_key)
            self.refresh_dashboard()
