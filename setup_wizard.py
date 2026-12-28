"""
Streamer Calyx v4.0.0-beta.2 — Dynamic Role-Branching Setup Wizard
"""
from __future__ import annotations

import json
import os
import tempfile
from typing import Dict, List

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

import theme_manager
from debug_logger import is_beta_build, log_debug


class _WizardCorePluginWorker(QThread):
    finished_one = pyqtSignal(str, bool, str)

    def __init__(self, manager, plugin_ids: List[str], parent=None):
        super().__init__(parent)
        self.manager = manager
        self.plugin_ids = list(plugin_ids)

    def run(self):
        tmp_dir = tempfile.mkdtemp(prefix="calyx_wiz_plug_")
        for pid in self.plugin_ids:
            dest = os.path.join(tmp_dir, f"{pid}.calyxplugin")
            ok, res = self.manager.download_core_plugin_archive(pid, dest)
            self.finished_one.emit(pid, ok, res)


def _scroll_wrap(inner: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inner.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    scroll.setWidget(inner)
    return scroll


class SetupWizardDialog(QDialog):
    """
    Role-Branching Interactive Setup Wizard (v4.0.0-beta.2).
    Supports 3 dynamic routes:
      - Route A: Live Streamer / Hybrid (6 steps) -> Launchpad (idx 11)
      - Route B: Content Creator (5 steps) -> Auto-Clip/Vault (idx 10) or Main (idx 0)
      - Route C: Director / Producer / Mod (4 steps) -> Stream Director (idx 7) or Twitch Macros (idx 3)
    """

    PAGE_TITLES_MAP = {
        "page_role": "Welcome & Role Profile",
        "page_streamer_accounts": "Connect Broadcast & Social Accounts",
        "page_creator_profile": "Creator Identity & Social Handles",
        "page_director_connect": "Connect to Your Streamer",
        "page_display_overlay": "Display & Border Alert Overlay",
        "page_audio_autoclip": "Audio Routing & Acoustic Auto-Clip",
        "page_creator_vault": "Audio, Replay Vault & Moment Bookmarks",
        "page_director_identity": "Mod Account, Dock Display & Shortcuts",
        "page_slobs_cohost": "OBS / Streamlabs Bridge & Co-Host Gate",
        "page_finish": "Starter Plugins, System & Summary",
    }

    def __init__(self, settings_win, parent=None):
        super().__init__(parent or settings_win)
        self.settings_win = settings_win
        self.overlay = getattr(settings_win, "overlay", None)
        self._is_rerun = bool(getattr(self.overlay, "setup_wizard_completed", False))
        self._twitch_worker = None
        self._mod_twitch_worker = None
        self._yt_worker = None
        self._plugin_workers: List[_WizardCorePluginWorker] = []
        self._selected_border_color = QColor(getattr(self.overlay, "border_color", QColor("#ff0000")))

        self.setWindowTitle("Streamer Calyx — Setup Wizard")
        self.setMinimumSize(660, 520)
        self.resize(700, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        # Header
        hdr = QHBoxLayout()
        self.lbl_step_badge = QLabel("STEP 1 OF 6")
        self.lbl_step_badge.setStyleSheet(
            "background-color: #9146ff; color: white; font-size: 11px; "
            "font-weight: bold; padding: 3px 10px; border-radius: 4px;"
        )
        hdr.addWidget(self.lbl_step_badge)
        self.lbl_step_title = QLabel("<b>Welcome to Streamer Calyx</b>")
        self.lbl_step_title.setStyleSheet("font-size: 15px;")
        hdr.addWidget(self.lbl_step_title, 1)

        self.btn_restore_backup = QPushButton("📂 Restore Backup...")
        self.btn_restore_backup.setToolTip("Import an existing Streamer Calyx config.json backup and skip manual setup.")
        self.btn_restore_backup.clicked.connect(self._on_restore_backup)
        hdr.addWidget(self.btn_restore_backup)
        root.addLayout(hdr)

        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("color: #3f3f46;")
        root.addWidget(div)

        # Named Page Stack
        self.stack = QStackedWidget()
        self._pages: Dict[str, int] = {}
        for key, builder in [
            ("page_role", self._build_page_role),
            ("page_streamer_accounts", self._build_page_streamer_accounts),
            ("page_creator_profile", self._build_page_creator_profile),
            ("page_director_connect", self._build_page_director_connect),
            ("page_display_overlay", self._build_page_display_overlay),
            ("page_audio_autoclip", self._build_page_audio_autoclip),
            ("page_creator_vault", self._build_page_creator_vault),
            ("page_director_identity", self._build_page_director_identity),
            ("page_slobs_cohost", self._build_page_slobs_cohost),
            ("page_finish", self._build_page_finish),
        ]:
            idx = self.stack.addWidget(_scroll_wrap(builder()))
            self._pages[key] = idx
        root.addWidget(self.stack, 1)

        # Footer Navigation
        nav = QHBoxLayout()
        self.btn_skip = QPushButton("Cancel" if self._is_rerun else "Skip Wizard")
        self.btn_skip.setToolTip(
            "Cancel without modifying your existing settings."
            if self._is_rerun
            else "Skip onboarding for now without overwriting your defaults."
        )
        self.btn_skip.clicked.connect(self._on_skip)
        nav.addWidget(self.btn_skip)

        nav.addStretch()

        self.btn_back = QPushButton("◀ Back")
        self.btn_back.clicked.connect(self._go_back)
        nav.addWidget(self.btn_back)

        self.btn_next = QPushButton("Next ▶")
        self.btn_next.setStyleSheet(
            "QPushButton { background-color: #9146ff; color: white; font-weight: bold; "
            "padding: 6px 18px; border-radius: 4px; }"
        )
        self.btn_next.clicked.connect(self._go_next)
        nav.addWidget(self.btn_next)

        root.addLayout(nav)

        self._route_pages: List[str] = []
        self._route_pos: int = 0
        self._recompute_route()
        self._show_route_step(0)

        try:
            pref = getattr(self.overlay, "theme_preference", "system")
            theme_manager.apply_theme_to_window(self, pref)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Dynamic Route Computation
    # ------------------------------------------------------------------
    def _selected_role(self) -> str:
        if hasattr(self, "chk_hybrid") and self.chk_hybrid.isChecked():
            return "hybrid"
        if hasattr(self, "rad_creator") and self.rad_creator.isChecked():
            return "content_creator"
        if hasattr(self, "rad_director") and self.rad_director.isChecked():
            return "director"
        return "streamer"

    def _selected_director_subrole(self) -> str:
        if hasattr(self, "rad_sub_lan") and self.rad_sub_lan.isChecked():
            return "lan"
        if hasattr(self, "rad_sub_mod") and self.rad_sub_mod.isChecked():
            return "chat_mod"
        return "p2p"

    def _recompute_route(self):
        role = self._selected_role()
        if role in ("streamer", "hybrid"):
            self._route_pages = [
                "page_role",
                "page_streamer_accounts",
                "page_display_overlay",
                "page_audio_autoclip",
                "page_slobs_cohost",
                "page_finish",
            ]
        elif role == "content_creator":
            self._route_pages = [
                "page_role",
                "page_creator_profile",
                "page_display_overlay",
                "page_creator_vault",
                "page_finish",
            ]
        else:
            self._route_pages = [
                "page_role",
                "page_director_connect",
                "page_director_identity",
                "page_finish",
            ]

    def _show_route_step(self, pos: int):
        self._recompute_route()
        pos = max(0, min(pos, len(self._route_pages) - 1))
        self._route_pos = pos
        key = self._route_pages[pos]
        self.stack.setCurrentIndex(self._pages[key])

        if key == "page_director_connect":
            self._refresh_director_connect_view()
        elif key == "page_director_identity":
            self._refresh_director_identity_view()
        elif key == "page_finish":
            self._refresh_finish_view()

        self.lbl_step_badge.setText(f"STEP {pos + 1} OF {len(self._route_pages)}")
        self.lbl_step_title.setText(f"<b>{self.PAGE_TITLES_MAP.get(key, 'Setup')}</b>")
        self.btn_back.setEnabled(pos > 0)
        self.btn_restore_backup.setVisible(pos == 0)

        if pos == len(self._route_pages) - 1:
            role = self._selected_role()
            if role in ("streamer", "hybrid"):
                self.btn_next.setText("🚀 Finish & Open Launchpad")
            elif role == "content_creator":
                self.btn_next.setText("✅ Finish & Open Studio")
            else:
                self.btn_next.setText("🎬 Finish & Open Control Room")
        else:
            self.btn_next.setText("Next ▶")
        self._sync_finish_btn_enabled()

    def _go_back(self):
        if self._route_pos > 0:
            self._show_route_step(self._route_pos - 1)

    def _go_next(self):
        if self._route_pos < len(self._route_pages) - 1:
            self._show_route_step(self._route_pos + 1)
        else:
            self._on_finish()

    # ------------------------------------------------------------------
    # Screen 1: Role Selection, Sub-Role & Theme
    # ------------------------------------------------------------------
    def _build_page_role(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        intro = QLabel(
            "<b>How do you plan to use Streamer Calyx?</b><br>"
            "We'll tailor your setup steps and hide tools you don't need. "
            "<i>You can switch anytime with the top-left Role Pill.</i>"
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)

        cur_role = getattr(self.overlay, "role_profile", "streamer") if self.overlay else "streamer"
        cur_sub = getattr(self.overlay, "director_subrole", "p2p") if self.overlay else "p2p"

        self.role_group = QButtonGroup(self)
        self.rad_streamer = QRadioButton("🎙️  LIVE STREAMER  [Recommended]")
        self.rad_streamer.setStyleSheet("font-weight: bold; font-size: 13px;")
        self.rad_creator = QRadioButton("🎬  CONTENT CREATOR (Offline Recording & Editing)")
        self.rad_creator.setStyleSheet("font-weight: bold; font-size: 13px;")
        self.rad_director = QRadioButton("🎛️  DIRECTOR / PRODUCER / MOD")
        self.rad_director.setStyleSheet("font-weight: bold; font-size: 13px;")

        for r in (self.rad_streamer, self.rad_creator, self.rad_director):
            self.role_group.addButton(r)
            r.toggled.connect(self._on_role_selection_changed)

        lay.addWidget(self.rad_streamer)
        lbl_s = QLabel("    Live OBS/SLOBS control, multi-platform markers (Twitch/YT/Kick), Discord Going-Live webhook, Auto-Clip & Launchpad.")
        lbl_s.setWordWrap(True)
        lbl_s.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        lay.addWidget(lbl_s)

        lay.addWidget(self.rad_creator)
        lbl_c = QLabel("    Auto-Clip Replay Vault, Moments Logger, Teleprompter, Timers & Soundboard — zero live streaming accounts required.")
        lbl_c.setWordWrap(True)
        lbl_c.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        lay.addWidget(lbl_c)

        lay.addWidget(self.rad_director)
        lbl_d = QLabel("    Co-host, switch scenes, or moderate Twitch chat for another broadcaster.")
        lbl_d.setWordWrap(True)
        lbl_d.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        lay.addWidget(lbl_d)

        # Director sub-role container
        self.director_sub_box = QFrame()
        sub_lay = QHBoxLayout(self.director_sub_box)
        sub_lay.setContentsMargins(24, 2, 0, 4)
        sub_lay.setSpacing(12)
        self.sub_group = QButtonGroup(self)
        self.rad_sub_p2p = QRadioButton("☁️ Remote P2P")
        self.rad_sub_lan = QRadioButton("🌐 Studio LAN")
        self.rad_sub_mod = QRadioButton("🛡️ Chat Mod Only")
        for sr in (self.rad_sub_p2p, self.rad_sub_lan, self.rad_sub_mod):
            self.sub_group.addButton(sr)
        if cur_sub == "lan":
            self.rad_sub_lan.setChecked(True)
        elif cur_sub == "chat_mod":
            self.rad_sub_mod.setChecked(True)
        else:
            self.rad_sub_p2p.setChecked(True)
        sub_lay.addWidget(QLabel("Sub-Mode:"))
        sub_lay.addWidget(self.rad_sub_p2p)
        sub_lay.addWidget(self.rad_sub_lan)
        sub_lay.addWidget(self.rad_sub_mod)
        sub_lay.addStretch()
        lay.addWidget(self.director_sub_box)

        self.chk_hybrid = QCheckBox("⚡ I wear multiple hats (Hybrid Mode — keep all tools unlocked)")
        self.chk_hybrid.setChecked(cur_role == "hybrid")
        self.chk_hybrid.toggled.connect(self._on_role_selection_changed)
        lay.addWidget(self.chk_hybrid)

        if cur_role == "content_creator":
            self.rad_creator.setChecked(True)
        elif cur_role == "director":
            self.rad_director.setChecked(True)
        else:
            self.rad_streamer.setChecked(True)
        self.director_sub_box.setVisible(self.rad_director.isChecked() and not self.chk_hybrid.isChecked())

        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("<b>Appearance Theme:</b>"))
        self.combo_wiz_theme = QComboBox()
        self.combo_wiz_theme.addItem("Auto (Match Windows Theme)", "system")
        self.combo_wiz_theme.addItem("Dark Mode", "dark")
        self.combo_wiz_theme.addItem("Light Mode", "light")
        cur_theme = getattr(self.overlay, "theme_preference", "system") if self.overlay else "system"
        t_idx = self.combo_wiz_theme.findData(cur_theme)
        self.combo_wiz_theme.setCurrentIndex(t_idx if t_idx >= 0 else 0)
        self.combo_wiz_theme.currentIndexChanged.connect(self._on_theme_preview_changed)
        theme_row.addWidget(self.combo_wiz_theme, 1)
        lay.addLayout(theme_row)

        lay.addStretch()
        return page

    def _on_role_selection_changed(self):
        is_hybrid = hasattr(self, "chk_hybrid") and self.chk_hybrid.isChecked()
        if hasattr(self, "director_sub_box"):
            self.director_sub_box.setVisible(self.rad_director.isChecked() and not is_hybrid)
        if hasattr(self, "_route_pages") and self._route_pages:
            self._recompute_route()
            self.lbl_step_badge.setText(f"STEP 1 OF {len(self._route_pages)}")

    def _on_theme_preview_changed(self):
        pref = self.combo_wiz_theme.currentData()
        try:
            theme_manager.apply_theme_to_window(self, pref)
        except Exception:
            pass

    def _on_restore_backup(self):
        fn, _ = QFileDialog.getOpenFileName(
            self,
            "Restore Streamer Calyx config.json Backup",
            "",
            "JSON Config (*.json);;All Files (*.*)",
        )
        if not fn or not os.path.exists(fn):
            return
        try:
            with open(fn, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or ("monitor_index" not in data and "twitch_macros" not in data):
                QMessageBox.warning(self, "Invalid Backup", "The selected file does not look like a Streamer Calyx config.json.")
                return
            from main import CONFIG_FILE
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            if self.overlay and hasattr(self.overlay, "load_settings"):
                self.overlay.load_settings()
                self.overlay.setup_wizard_completed = True
                self.overlay.save_settings()
                if hasattr(self.overlay, "apply_role_daemons"):
                    self.overlay.apply_role_daemons()
            if self.settings_win and hasattr(self.settings_win, "update_role_profile_state"):
                self.settings_win.update_role_profile_state()
            QMessageBox.information(self, "Backup Restored", "Configuration restored successfully!")
            self.accept()
        except Exception as e:
            QMessageBox.warning(self, "Restore Failed", f"Could not restore config backup: {e}")

    # ------------------------------------------------------------------
    # Route A Step 2: Streamer Accounts & Socials
    # ------------------------------------------------------------------
    def _build_page_streamer_accounts(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(8)

        lay.addWidget(QLabel("Connect your broadcast & community accounts <i>(all optional)</i>:"))

        # Twitch
        grp_tw = QGroupBox("🟣 Twitch")
        tw_row = QHBoxLayout(grp_tw)
        self.lbl_wiz_tw = QLabel("")
        tw_row.addWidget(self.lbl_wiz_tw, 1)
        self.btn_wiz_tw = QPushButton("")
        self.btn_wiz_tw.clicked.connect(lambda: self._on_wiz_twitch_clicked(for_mod=False))
        tw_row.addWidget(self.btn_wiz_tw)
        lay.addWidget(grp_tw)

        # YouTube & Kick
        grp_multi = QGroupBox("🔴 YouTube Live & 🟢 Kick")
        m_form = QFormLayout(grp_multi)
        socials = getattr(self.overlay, "creator_socials", {}) if self.overlay else {}
        gw = getattr(self.overlay, "platform_gateway", None) if self.overlay else None

        yt_row = QHBoxLayout()
        self.txt_wiz_yt_handle = QLineEdit(str(socials.get("youtube_handle", "") or (gw.yt_channel_title if gw else "")))
        self.txt_wiz_yt_handle.setPlaceholderText("@YourYouTubeHandle")
        yt_row.addWidget(self.txt_wiz_yt_handle, 1)
        self.btn_wiz_yt_oauth = QPushButton("")
        self.btn_wiz_yt_oauth.clicked.connect(self._on_wiz_yt_oauth_clicked)
        yt_row.addWidget(self.btn_wiz_yt_oauth)
        m_form.addRow("YouTube @Handle:", yt_row)

        self.txt_wiz_yt_cid = QLineEdit(str(getattr(gw, "yt_client_id", "") if gw else ""))
        self.txt_wiz_yt_cid.setPlaceholderText("Google OAuth2 Desktop Client ID (optional, for Live API OAuth)")
        m_form.addRow("Google Client ID:", self.txt_wiz_yt_cid)

        self.txt_wiz_yt_secret = QLineEdit(str(getattr(gw, "yt_client_secret", "") if gw else ""))
        self.txt_wiz_yt_secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_wiz_yt_secret.setPlaceholderText("Google Client Secret (optional)")
        m_form.addRow("Google Secret:", self.txt_wiz_yt_secret)

        self.lbl_wiz_yt_status = QLabel("")
        self.lbl_wiz_yt_status.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        m_form.addRow("", self.lbl_wiz_yt_status)

        kick_row = QHBoxLayout()
        self.txt_wiz_kick_slug = QLineEdit(str(socials.get("kick_slug", "") or (gw.kick_channel_slug if gw else "")))
        self.txt_wiz_kick_slug.setPlaceholderText("kick_channel_slug")
        kick_row.addWidget(self.txt_wiz_kick_slug, 1)
        self.btn_wiz_kick_verify = QPushButton("🔍 Verify Public")
        self.btn_wiz_kick_verify.clicked.connect(self._verify_kick_public)
        kick_row.addWidget(self.btn_wiz_kick_verify)
        m_form.addRow("Kick Channel Slug:", kick_row)
        lay.addWidget(grp_multi)
        self._refresh_wiz_twitch_ui()
        self._refresh_wiz_yt_ui()

        # Discord Going-Live Webhook
        grp_disc = QGroupBox("💬 Personal Discord \"Going Live\" Webhook")
        d_lay = QVBoxLayout(grp_disc)
        d_cfg = getattr(self.overlay, "discord_go_live", {}) if self.overlay else {}
        d_row = QHBoxLayout()
        self.txt_wiz_discord_hook = QLineEdit(str(d_cfg.get("webhook_url", "")))
        self.txt_wiz_discord_hook.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_wiz_discord_hook.setPlaceholderText("https://discord.com/api/webhooks/...")
        d_row.addWidget(self.txt_wiz_discord_hook, 1)
        self.btn_wiz_discord_test = QPushButton("📨 Send Test")
        self.btn_wiz_discord_test.clicked.connect(self._test_wiz_discord_webhook)
        d_row.addWidget(self.btn_wiz_discord_test)
        d_lay.addLayout(d_row)
        self.chk_wiz_discord_launch = QCheckBox("Auto-post to my Discord when I click 'Go for Launch'")
        self.chk_wiz_discord_launch.setChecked(bool(d_cfg.get("post_on_launch", False)))
        d_lay.addWidget(self.chk_wiz_discord_launch)
        self.lbl_wiz_discord_res = QLabel("")
        self.lbl_wiz_discord_res.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        d_lay.addWidget(self.lbl_wiz_discord_res)
        lay.addWidget(grp_disc)

        # Creator Socials
        grp_soc = QGroupBox("📱 Creator Social Handles (Auto-fills Rotating Text & Director URL)")
        s_form = QFormLayout(grp_soc)
        self.txt_wiz_discord_inv = QLineEdit(str(socials.get("discord_invite", "")))
        self.txt_wiz_discord_inv.setPlaceholderText("https://discord.gg/your-server")
        s_form.addRow("Discord Invite:", self.txt_wiz_discord_inv)
        self.txt_wiz_tiktok = QLineEdit(str(socials.get("tiktok_handle", "")))
        self.txt_wiz_tiktok.setPlaceholderText("@tiktok")
        s_form.addRow("TikTok @:", self.txt_wiz_tiktok)
        self.txt_wiz_x = QLineEdit(str(socials.get("x_handle", "")))
        self.txt_wiz_x.setPlaceholderText("@x_handle")
        s_form.addRow("X (Twitter) @:", self.txt_wiz_x)
        self.txt_wiz_bsky = QLineEdit(str(socials.get("bluesky_handle", "")))
        self.txt_wiz_bsky.setPlaceholderText("@handle.bsky.social")
        s_form.addRow("Bluesky @:", self.txt_wiz_bsky)
        lay.addWidget(grp_soc)

        lay.addStretch()
        return page

    # ------------------------------------------------------------------
    # Route B Step 2: Content Creator Profile
    # ------------------------------------------------------------------
    def _build_page_creator_profile(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        lay.addWidget(QLabel(
            "Enter any optional handles for <b>Clip Vault exports</b>, <b>Ending Credits</b>, and <b>Rotating Text</b> "
            "(no live streaming OAuth required):"
        ))

        socials = getattr(self.overlay, "creator_socials", {}) if self.overlay else {}
        grp = QGroupBox("🎬 Creator Socials & Handles")
        form = QFormLayout(grp)
        self.txt_cr_yt = QLineEdit(str(socials.get("youtube_handle", "")))
        self.txt_cr_yt.setPlaceholderText("@YourYouTubeChannel")
        form.addRow("YouTube @Handle:", self.txt_cr_yt)

        self.txt_cr_tiktok = QLineEdit(str(socials.get("tiktok_handle", "")))
        self.txt_cr_tiktok.setPlaceholderText("@tiktok")
        form.addRow("TikTok @:", self.txt_cr_tiktok)

        self.txt_cr_discord_inv = QLineEdit(str(socials.get("discord_invite", "")))
        self.txt_cr_discord_inv.setPlaceholderText("https://discord.gg/your-server")
        form.addRow("Discord Invite:", self.txt_cr_discord_inv)

        self.txt_cr_x = QLineEdit(str(socials.get("x_handle", "")))
        self.txt_cr_x.setPlaceholderText("@x_handle")
        form.addRow("X / Twitter @:", self.txt_cr_x)

        self.txt_cr_bsky = QLineEdit(str(socials.get("bluesky_handle", "")))
        self.txt_cr_bsky.setPlaceholderText("@handle.bsky.social")
        form.addRow("Bluesky @:", self.txt_cr_bsky)
        lay.addWidget(grp)

        grp_d = QGroupBox("💬 Optional Personal Discord Webhook (IFTTT / Video Drop Alerts)")
        dl = QVBoxLayout(grp_d)
        d_cfg = getattr(self.overlay, "discord_go_live", {}) if self.overlay else {}
        self.txt_cr_discord_hook = QLineEdit(str(d_cfg.get("webhook_url", "")))
        self.txt_cr_discord_hook.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_cr_discord_hook.setPlaceholderText("https://discord.com/api/webhooks/...")
        dl.addWidget(self.txt_cr_discord_hook)
        lay.addWidget(grp_d)

        lay.addStretch()
        return page

    # ------------------------------------------------------------------
    # Route C Step 2: Director Connect
    # ------------------------------------------------------------------
    def _build_page_director_connect(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        ds = getattr(self.overlay, "director_settings", {}) if self.overlay else {}

        # P2P Section
        self.grp_dir_p2p = QGroupBox("☁️ Remote Director (Internet P2P)")
        p2p_lay = QVBoxLayout(self.grp_dir_p2p)
        btn_paste = QPushButton("📋 Paste Streamer Invite Bundle")
        btn_paste.clicked.connect(self._paste_invite_bundle)
        p2p_lay.addWidget(btn_paste)
        p2p_form = QFormLayout()
        self.txt_dir_p2p_chan = QLineEdit(str(ds.get("p2p_target_channel", "") or getattr(self.overlay, "twitch_channel", "")))
        self.txt_dir_p2p_chan.setPlaceholderText("streamer_channel")
        p2p_form.addRow("Streamer Channel:", self.txt_dir_p2p_chan)
        self.txt_dir_p2p_key = QLineEdit(str(ds.get("p2p_client_passkey", "")))
        self.txt_dir_p2p_key.setPlaceholderText("DIR-XXXX-XXXX")
        p2p_form.addRow("Director Passkey:", self.txt_dir_p2p_key)
        p2p_lay.addLayout(p2p_form)
        lay.addWidget(self.grp_dir_p2p)

        # LAN Section
        self.grp_dir_lan = QGroupBox("🌐 Studio Producer (Dual-PC LAN)")
        lan_form = QFormLayout(self.grp_dir_lan)
        self.txt_dir_lan_ip = QLineEdit(str(ds.get("remote_host", "127.0.0.1")))
        lan_form.addRow("Streamer Host IP:", self.txt_dir_lan_ip)
        self.txt_dir_lan_port = QLineEdit(str(ds.get("remote_port", "59650")))
        lan_form.addRow("SLOBS Port:", self.txt_dir_lan_port)
        self.txt_dir_lan_token = QLineEdit(str(ds.get("api_key", "")))
        self.txt_dir_lan_token.setEchoMode(QLineEdit.EchoMode.Password)
        lan_form.addRow("SLOBS API Token:", self.txt_dir_lan_token)
        self.chk_dir_lan_video = QCheckBox("Enable Low-Latency LAN Video Preview (5 FPS)")
        self.chk_dir_lan_video.setChecked(True)
        lan_form.addRow("", self.chk_dir_lan_video)
        lay.addWidget(self.grp_dir_lan)

        # Chat Mod Section
        self.grp_dir_mod = QGroupBox("🛡️ Chat Moderator Target")
        mod_form = QFormLayout(self.grp_dir_mod)
        self.txt_dir_mod_target = QLineEdit(str(getattr(self.overlay, "twitch_channel", "") if self.overlay else ""))
        self.txt_dir_mod_target.setPlaceholderText("@streamer_channel")
        mod_form.addRow("Target Streamer's Channel:", self.txt_dir_mod_target)
        lay.addWidget(self.grp_dir_mod)

        lay.addStretch()
        return page

    def _refresh_director_connect_view(self):
        sub = self._selected_director_subrole()
        self.grp_dir_p2p.setVisible(sub == "p2p")
        self.grp_dir_lan.setVisible(sub == "lan")
        self.grp_dir_mod.setVisible(sub == "chat_mod")

    def _paste_invite_bundle(self):
        from PyQt6.QtWidgets import QApplication
        txt = (QApplication.clipboard().text() or "").strip()
        if not txt:
            return
        for part in txt.replace("\n", "|").split("|"):
            p = part.strip()
            low = p.lower()
            if low.startswith("channel:"):
                self.txt_dir_p2p_chan.setText(p.split(":", 1)[1].strip().lstrip("@"))
            elif low.startswith("passkey:"):
                self.txt_dir_p2p_key.setText(p.split(":", 1)[1].strip())
            elif p.upper().startswith("DIR-"):
                self.txt_dir_p2p_key.setText(p)

    # ------------------------------------------------------------------
    # Shared Step 3 (Routes A & B): Display & Border Alert Overlay
    # ------------------------------------------------------------------
    def _build_page_display_overlay(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        lay.addWidget(QLabel("Select which monitor displays your <b>Border Alert Overlay</b>:"))

        mon_row = QHBoxLayout()
        self.combo_wiz_monitor = QComboBox()
        screens = QGuiApplication.screens()
        cur_idx = getattr(self.overlay, "target_monitor_index", 0) if self.overlay else 0
        for i, scr in enumerate(screens):
            geom = scr.geometry()
            dpr = scr.devicePixelRatio()
            self.combo_wiz_monitor.addItem(
                f"Monitor {i + 1}: {scr.name()} ({geom.width()}x{geom.height()} @ {int(dpr * 100)}% DPI)",
                i,
            )
        if 0 <= cur_idx < self.combo_wiz_monitor.count():
            self.combo_wiz_monitor.setCurrentIndex(cur_idx)
        mon_row.addWidget(self.combo_wiz_monitor, 1)

        btn_identify = QPushButton("🖥️ Identify All Monitors")
        btn_identify.clicked.connect(
            lambda: self.overlay.identify_monitors() if self.overlay and hasattr(self.overlay, "identify_monitors") else None
        )
        mon_row.addWidget(btn_identify)
        lay.addLayout(mon_row)

        # Quick Color Swatches + Test Flash
        swatch_row = QHBoxLayout()
        swatch_row.addWidget(QLabel("<b>Border Color:</b>"))
        for label, hex_col in [
            ("Red", "#ff0000"),
            ("Twitch Purple", "#9146ff"),
            ("Kick Green", "#53fc18"),
            ("Cyan", "#38bdf8"),
        ]:
            b = QPushButton(label)
            b.setStyleSheet(f"border: 1px solid {hex_col}; padding: 4px 8px; border-radius: 4px;")
            b.clicked.connect(lambda _c=False, hc=hex_col: self._set_wiz_border_color(hc))
            swatch_row.addWidget(b)
        btn_flash = QPushButton("⚡ Test Flash")
        btn_flash.clicked.connect(self._test_flash_monitor)
        swatch_row.addWidget(btn_flash)
        swatch_row.addStretch()
        lay.addLayout(swatch_row)

        self.chk_wiz_primary_hk = QCheckBox("Enable Primary Highlight Hotkey (Ctrl + Numpad +)")
        self.chk_wiz_primary_hk.setChecked(True)
        lay.addWidget(self.chk_wiz_primary_hk)

        lay.addStretch()
        return page

    def _set_wiz_border_color(self, hex_col: str):
        self._selected_border_color = QColor(hex_col)

    def _test_flash_monitor(self):
        idx = self.combo_wiz_monitor.currentData()
        if idx is not None and self.overlay:
            self.overlay.target_monitor_index = idx
            if hasattr(self.overlay, "update_monitor_geometry"):
                self.overlay.update_monitor_geometry(idx)
            if hasattr(self.overlay, "flash_temporary_alert"):
                self.overlay.flash_temporary_alert(duration_ms=2000, color=self._selected_border_color)

    # ------------------------------------------------------------------
    # Route A Step 4: Audio Routing & Acoustic Auto-Clip
    # ------------------------------------------------------------------
    def _populate_audio_combos(self, combo_in: QComboBox, combo_out: QComboBox):
        ac_eng = getattr(self.overlay, "auto_clip_engine", None) if self.overlay else None
        if ac_eng:
            cur_in = (getattr(ac_eng, "selected_device_name", "") or "").strip()
            sel = 0
            for i, d in enumerate(ac_eng.get_available_devices()):
                desc = d.description() if hasattr(d, "description") else (d.get("description", "") if isinstance(d, dict) else str(d))
                combo_in.addItem(desc, desc)
                if cur_in and desc.strip() == cur_in:
                    sel = i
            combo_in.setCurrentIndex(sel)
        else:
            combo_in.addItem("Default System Microphone", "")

        combo_out.addItem("🔊 System Default Audio Device", "")
        sb_eng = getattr(self.overlay, "soundboard_engine", None) if self.overlay else None
        if sb_eng:
            cur_out = getattr(sb_eng, "selected_device_name", "") or ""
            sel_out = 0
            for idx, dev_name in enumerate(sb_eng.get_output_devices(), start=1):
                combo_out.addItem(f"🎧 {dev_name}", dev_name)
                if dev_name == cur_out:
                    sel_out = idx
            combo_out.setCurrentIndex(sel_out)

    def _build_page_audio_autoclip(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(8)

        self.combo_wiz_in = QComboBox()
        self.combo_wiz_out = QComboBox()
        self._populate_audio_combos(self.combo_wiz_in, self.combo_wiz_out)

        form = QFormLayout()
        in_row = QHBoxLayout()
        in_row.addWidget(self.combo_wiz_in, 1)
        btn_diag = QPushButton("🩺 5s Audio Diagnostics")
        btn_diag.clicked.connect(self._open_audio_diagnostics)
        in_row.addWidget(btn_diag)
        form.addRow("Broadcast Input:", in_row)

        out_row = QHBoxLayout()
        out_row.addWidget(self.combo_wiz_out, 1)
        btn_chime = QPushButton("🔔 Test Chime")
        btn_chime.clicked.connect(self._play_test_chime)
        out_row.addWidget(btn_chime)
        form.addRow("Soundboard Output:", out_row)
        lay.addLayout(form)

        ac_eng = getattr(self.overlay, "auto_clip_engine", None) if self.overlay else None
        self.chk_wiz_autoclip = QCheckBox("Enable Auto-Clip & Hype Detection")
        self.chk_wiz_autoclip.setStyleSheet("font-weight: bold;")
        self.chk_wiz_autoclip.setChecked(True if not self._is_rerun else bool(getattr(ac_eng, "enabled", True)))
        lay.addWidget(self.chk_wiz_autoclip)

        ac_form = QFormLayout()
        self.combo_wiz_voice = QComboBox()
        for lbl, val in [("Dynamic Auto-Adapt (Recommended)", "dynamic"), ("Deep (85-150 Hz)", "deep"), ("Mid (140-210 Hz)", "mid"), ("High (190-320 Hz)", "high")]:
            self.combo_wiz_voice.addItem(lbl, val)
        ac_form.addRow("Voice Profile:", self.combo_wiz_voice)

        self.combo_wiz_genre = QComboBox()
        for lbl, val in [("Default Balanced", "default"), ("Horror (Jump-Scare)", "horror"), ("Comedy (Laugh Cadence)", "comedy"), ("FPS Shout", "fps")]:
            self.combo_wiz_genre.addItem(lbl, val)
        ac_form.addRow("Genre Preset:", self.combo_wiz_genre)

        rep_row = QHBoxLayout()
        cur_rep = ""
        if self.settings_win and hasattr(self.settings_win, "tab_autoclip") and hasattr(self.settings_win.tab_autoclip, "clip_vault"):
            cur_rep = getattr(self.settings_win.tab_autoclip.clip_vault, "replay_dir", "") or ""
        if not cur_rep and self.overlay:
            cur_rep = getattr(self.overlay, "clip_vault_dir", "") or ""
        self.txt_wiz_replay_dir = QLineEdit(cur_rep)
        self.txt_wiz_replay_dir.setPlaceholderText("Optional OBS/SLOBS Replay Folder...")
        rep_row.addWidget(self.txt_wiz_replay_dir, 1)
        btn_browse = QPushButton("📂 Browse...")
        btn_browse.clicked.connect(lambda: self._browse_folder(self.txt_wiz_replay_dir))
        rep_row.addWidget(btn_browse)
        ac_form.addRow("Replay Folder:", rep_row)
        lay.addLayout(ac_form)

        lay.addStretch()
        return page

    # ------------------------------------------------------------------
    # Route B Step 4: Creator Audio, Replay Vault & Moments
    # ------------------------------------------------------------------
    def _build_page_creator_vault(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(8)

        self.combo_cr_in = QComboBox()
        self.combo_cr_out = QComboBox()
        self._populate_audio_combos(self.combo_cr_in, self.combo_cr_out)

        form = QFormLayout()
        in_row = QHBoxLayout()
        in_row.addWidget(self.combo_cr_in, 1)
        btn_diag = QPushButton("🩺 5s Calibrate")
        btn_diag.clicked.connect(self._open_audio_diagnostics)
        in_row.addWidget(btn_diag)
        form.addRow("Mic / Capture Input:", in_row)

        out_row = QHBoxLayout()
        out_row.addWidget(self.combo_cr_out, 1)
        btn_chime = QPushButton("🔔 Test Chime")
        btn_chime.clicked.connect(self._play_test_chime)
        out_row.addWidget(btn_chime)
        form.addRow("Soundboard Output:", out_row)

        rep_row = QHBoxLayout()
        cur_cr_rep = ""
        if self.settings_win and hasattr(self.settings_win, "tab_autoclip") and hasattr(self.settings_win.tab_autoclip, "clip_vault"):
            cur_cr_rep = getattr(self.settings_win.tab_autoclip.clip_vault, "replay_dir", "") or ""
        if not cur_cr_rep and self.overlay:
            cur_cr_rep = getattr(self.overlay, "clip_vault_dir", "") or ""
        self.txt_cr_replay_dir = QLineEdit(cur_cr_rep)
        self.txt_cr_replay_dir.setPlaceholderText("OBS / SLOBS Replay / Videos Folder...")
        rep_row.addWidget(self.txt_cr_replay_dir, 1)
        btn_browse = QPushButton("📂 Browse...")
        btn_browse.clicked.connect(lambda: self._browse_folder(self.txt_cr_replay_dir))
        rep_row.addWidget(btn_browse)
        form.addRow("Replay Folder:", rep_row)

        self.combo_cr_genre = QComboBox()
        for lbl, val in [("Default Balanced", "default"), ("Horror (Jump-Scare)", "horror"), ("Comedy (Laugh Cadence)", "comedy"), ("FPS Shout", "fps")]:
            self.combo_cr_genre.addItem(lbl, val)
        form.addRow("Genre Preset:", self.combo_cr_genre)
        lay.addLayout(form)

        self.chk_cr_autorename = QCheckBox("Auto-rename saved replay clips with reaction tags")
        self.chk_cr_autorename.setChecked(True)
        lay.addWidget(self.chk_cr_autorename)

        self.chk_cr_autoclip = QCheckBox("Enable Auto-Clip Peak Detection")
        self.chk_cr_autoclip.setChecked(True)
        lay.addWidget(self.chk_cr_autoclip)

        lbl_mom = QLabel(
            "<i>💡 Moment Bookmarks log timestamps straight into <code>recording_moments.txt</code> "
            "(customize your shortcut anytime under <b>Hotkeys & Peripherals</b>).</i>"
        )
        lbl_mom.setWordWrap(True)
        lbl_mom.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        lay.addWidget(lbl_mom)

        lay.addStretch()
        return page

    # ------------------------------------------------------------------
    # Route C Step 3: Director Identity & Shortcuts
    # ------------------------------------------------------------------
    def _build_page_director_identity(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        grp_acc = QGroupBox("🟣 Your Twitch Account (Mod / Co-Host Identity)")
        acc_row = QHBoxLayout(grp_acc)
        self.lbl_wiz_mod_tw = QLabel("")
        acc_row.addWidget(self.lbl_wiz_mod_tw, 1)
        self.btn_wiz_mod_tw = QPushButton("")
        self.btn_wiz_mod_tw.clicked.connect(lambda: self._on_wiz_twitch_clicked(for_mod=True))
        acc_row.addWidget(self.btn_wiz_mod_tw)
        lay.addWidget(grp_acc)
        self._refresh_wiz_twitch_ui()

        self.grp_dir_dock = QGroupBox("🎬 Director Dock Display")
        d_lay = QVBoxLayout(self.grp_dir_dock)
        self.combo_dir_monitor = QComboBox()
        for i, scr in enumerate(QGuiApplication.screens()):
            g = scr.geometry()
            self.combo_dir_monitor.addItem(f"Monitor {i + 1}: {scr.name()} ({g.width()}x{g.height()})", i)
        d_lay.addWidget(self.combo_dir_monitor)
        self.chk_dir_app_mode = QCheckBox("Open stream in borderless Chromium Studio App Mode")
        self.chk_dir_app_mode.setChecked(True)
        d_lay.addWidget(self.chk_dir_app_mode)
        lay.addWidget(self.grp_dir_dock)

        lay.addStretch()
        return page

    def _refresh_director_identity_view(self):
        sub = self._selected_director_subrole()
        self.grp_dir_dock.setVisible(sub in ("p2p", "lan"))

    # ------------------------------------------------------------------
    # Route A Step 5: OBS / Streamlabs Bridge & Remote Co-Host Gate
    # ------------------------------------------------------------------
    def _build_page_slobs_cohost(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(8)

        grp_conn = QGroupBox("🎬 Streamlabs / OBS Connection")
        c_lay = QVBoxLayout(grp_conn)
        self.combo_wiz_slobs_mode = QComboBox()
        self.combo_wiz_slobs_mode.addItem("🖥️ Local PC (Named Pipe)", "local")
        self.combo_wiz_slobs_mode.addItem("🌐 Dual-PC LAN (WebSocket)", "remote")
        c_lay.addWidget(self.combo_wiz_slobs_mode)

        lan_row = QHBoxLayout()
        self.txt_wiz_slobs_host = QLineEdit("127.0.0.1")
        self.txt_wiz_slobs_host.setPlaceholderText("Host IP")
        self.txt_wiz_slobs_port = QLineEdit("59650")
        self.txt_wiz_slobs_port.setFixedWidth(70)
        self.txt_wiz_slobs_token = QLineEdit()
        self.txt_wiz_slobs_token.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_wiz_slobs_token.setPlaceholderText("API Token (if LAN)")
        lan_row.addWidget(self.txt_wiz_slobs_host, 1)
        lan_row.addWidget(self.txt_wiz_slobs_port)
        lan_row.addWidget(self.txt_wiz_slobs_token, 1)
        c_lay.addLayout(lan_row)

        exe_row = QHBoxLayout()
        exe_row.addWidget(QLabel("Streaming Software (.exe):"))
        cur_exe = str(getattr(self.overlay, "broadcast_app_exe", "") if self.overlay else "" or "").strip()
        if not cur_exe and self.settings_win and hasattr(self.settings_win, "tab_launch"):
            try:
                cur_exe = self.settings_win.tab_launch._find_broadcast_app_executable()
            except Exception:
                cur_exe = ""
        self.txt_wiz_broadcast_exe = QLineEdit(cur_exe)
        self.txt_wiz_broadcast_exe.setPlaceholderText("Path to Streamlabs Desktop.exe or obs64.exe...")
        exe_row.addWidget(self.txt_wiz_broadcast_exe, 1)
        btn_exe_browse = QPushButton("📂 Browse...")
        btn_exe_browse.clicked.connect(self._browse_wiz_broadcast_exe)
        exe_row.addWidget(btn_exe_browse)
        c_lay.addLayout(exe_row)

        slobs_rep_row = QHBoxLayout()
        slobs_rep_row.addWidget(QLabel("Clip / Replay Save Folder:"))
        cur_vault = str(getattr(self.overlay, "clip_vault_dir", "") if self.overlay else "" or "").strip()
        self.txt_wiz_slobs_replay_dir = QLineEdit(cur_vault)
        self.txt_wiz_slobs_replay_dir.setPlaceholderText("OBS / SLOBS Replay / Clip Vault Folder...")
        slobs_rep_row.addWidget(self.txt_wiz_slobs_replay_dir, 1)
        btn_rep_browse = QPushButton("📂 Browse...")
        btn_rep_browse.clicked.connect(lambda: self._browse_folder(self.txt_wiz_slobs_replay_dir))
        slobs_rep_row.addWidget(btn_rep_browse)
        c_lay.addLayout(slobs_rep_row)

        btn_slobs_row = QHBoxLayout()
        self.btn_open_broadcast_app = QPushButton("🚀 Open Streaming Software")
        self.btn_open_broadcast_app.clicked.connect(self._open_wiz_broadcast_app)
        btn_slobs_row.addWidget(self.btn_open_broadcast_app)

        self.btn_test_slobs = QPushButton("🔌 Test Connection")
        self.btn_test_slobs.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold; padding: 6px 12px; border-radius: 4px;")
        self.btn_test_slobs.clicked.connect(self._test_slobs_conn)
        btn_slobs_row.addWidget(self.btn_test_slobs)

        self.btn_capture_slobs_profile = QPushButton("📸 Capture Scenes, Sources & Hotkeys")
        self.btn_capture_slobs_profile.setStyleSheet("background-color: #7c3aed; color: white; font-weight: bold; padding: 6px 12px; border-radius: 4px;")
        self.btn_capture_slobs_profile.clicked.connect(self._capture_wiz_slobs_profile)
        btn_slobs_row.addWidget(self.btn_capture_slobs_profile)
        c_lay.addLayout(btn_slobs_row)

        self.lbl_slobs_res = QLabel("Status: Not tested yet.")
        self.lbl_slobs_res.setWordWrap(True)
        self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        c_lay.addWidget(self.lbl_slobs_res)
        lay.addWidget(grp_conn)

        grp_p2p = QGroupBox("👥 Remote Director / Mod Gate (Optional)")
        p_lay = QVBoxLayout(grp_p2p)
        self.chk_wiz_enable_cohost = QCheckBox("Allow a Remote Director / Mod (Internet P2P)")
        p_lay.addWidget(self.chk_wiz_enable_cohost)

        p_form = QFormLayout()
        self.txt_wiz_cohost_tw = QLineEdit()
        self.txt_wiz_cohost_tw.setPlaceholderText("@cohost_twitch")
        p_form.addRow("Allowed Twitch User:", self.txt_wiz_cohost_tw)

        key_row = QHBoxLayout()
        ds = getattr(self.overlay, "director_settings", {}) if self.overlay else {}
        self._generated_passkey_salt = str(ds.get("p2p_passkey_salt", ""))
        self._generated_passkey_hash = str(ds.get("p2p_passkey_hash", ""))
        self.txt_wiz_passkey = QLineEdit(str(ds.get("p2p_passkey_raw", "")))
        self.txt_wiz_passkey.setPlaceholderText("DIR-XXXX-XXXX")
        key_row.addWidget(self.txt_wiz_passkey, 1)
        btn_gen = QPushButton("🎲 Generate")
        btn_gen.clicked.connect(self._gen_wiz_passkey)
        key_row.addWidget(btn_gen)
        btn_copy_inv = QPushButton("📋 Copy Invite")
        btn_copy_inv.clicked.connect(self._copy_wiz_invite_bundle)
        key_row.addWidget(btn_copy_inv)
        p_form.addRow("Passkey:", key_row)
        p_lay.addLayout(p_form)
        lay.addWidget(grp_p2p)

        lay.addStretch()
        return page

    def _gen_wiz_passkey(self):
        try:
            from director_security import PasskeyManager
            raw, salt, hash_val = PasskeyManager.generate_passkey()
            self._generated_passkey_salt = salt
            self._generated_passkey_hash = hash_val
            self.txt_wiz_passkey.setText(raw)
        except Exception:
            import secrets
            self.txt_wiz_passkey.setText(f"DIR-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}")

    def _copy_wiz_invite_bundle(self):
        from PyQt6.QtWidgets import QApplication
        ch = (getattr(self.overlay, "twitch_channel", "") or "your_channel").lstrip("@")
        pk = self.txt_wiz_passkey.text().strip() or "(generate passkey first)"
        QApplication.clipboard().setText(f"Channel: @{ch} | Passkey: {pk}")

    # ------------------------------------------------------------------
    # Shared Final Step: Starter Plugins, System & Summary
    # ------------------------------------------------------------------
    def _build_page_finish(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(8)

        # Director soundboard output (only shown in Director P2P/LAN)
        self.grp_dir_audio_out = QGroupBox("🔊 Director Soundboard Playback Output")
        da_lay = QHBoxLayout(self.grp_dir_audio_out)
        self.combo_dir_out = QComboBox()
        self.combo_dir_out.addItem("🔊 System Default Audio Device", "")
        sb_eng = getattr(self.overlay, "soundboard_engine", None) if self.overlay else None
        if sb_eng:
            for dev in sb_eng.get_output_devices():
                self.combo_dir_out.addItem(f"🎧 {dev}", dev)
        da_lay.addWidget(self.combo_dir_out, 1)
        btn_dc = QPushButton("🔔 Test Chime")
        btn_dc.clicked.connect(self._play_test_chime)
        da_lay.addWidget(btn_dc)
        lay.addWidget(self.grp_dir_audio_out)

        grp_plugs = QGroupBox("🧩 Recommended Starter Core Plugins (Official Signed)")
        p_lay = QVBoxLayout(grp_plugs)
        self._plugin_checks: Dict[str, QCheckBox] = {}
        try:
            from plugin_engine import CORE_PLUGIN_CATALOG
            pm = getattr(self.overlay, "plugin_manager", None) if self.overlay else None
            installed_ids = set(pm._registry.keys()) if pm and hasattr(pm, "_registry") else set()
            for item in CORE_PLUGIN_CATALOG:
                pid = item["id"]
                chk = QCheckBox(f"{item.get('icon', '🧩')} {item['name']} (v{item['version']})")
                chk.setChecked(pid in installed_ids)
                self._plugin_checks[pid] = chk
                p_lay.addWidget(chk)
        except Exception:
            p_lay.addWidget(QLabel("Core plugins can be installed anytime from Plugins & Add-ons."))
        lay.addWidget(grp_plugs)

        grp_sys = QGroupBox("⚙️ System Lifecycle && Privacy")
        s_lay = QVBoxLayout(grp_sys)
        self.chk_wiz_boot = QCheckBox("Start Streamer Calyx automatically with Windows")
        self.chk_wiz_boot.setChecked(bool(getattr(self.overlay, "start_on_boot", False)))
        s_lay.addWidget(self.chk_wiz_boot)

        ch_row = QHBoxLayout()
        ch_row.addWidget(QLabel("Update Channel:"))
        self.combo_wiz_channel = QComboBox()
        self.combo_wiz_channel.addItem("Stable (Recommended)", "stable")
        self.combo_wiz_channel.addItem("Beta / Early Access", "beta")
        cur_ch = getattr(self.overlay, "update_channel", "stable") if self.overlay else "stable"
        c_idx = self.combo_wiz_channel.findData(cur_ch)
        self.combo_wiz_channel.setCurrentIndex(c_idx if c_idx >= 0 else 0)
        ch_row.addWidget(self.combo_wiz_channel, 1)
        s_lay.addLayout(ch_row)

        if is_beta_build():
            lbl_beta_box = QLabel(
                "<b>🧪 Beta Diagnostics &amp; Bug Report Disclosure:</b><br>"
                "• <b>What is collected locally (and included when you submit a bug/issue report):</b> "
                "Windows OS &amp; architecture, connected monitor resolutions/DPI scaling, selected audio device "
                "name &amp; sample rates, and in-app UI button/tab interactions (7-day rolling local logs).<br>"
                "• <b>Adaptive Tuning (local only, never uploaded):</b> Calyx saves a local preference log "
                "(<code>adaptive_tuning.db</code>) on this PC remembering your Auto-Clip &amp; De-Orbit adjustments "
                "so settings stay tuned to your setup. No cloud AI is used, and you can view, pin, or reset any "
                "entry under <b>System &amp; Settings → System → Adaptive Tuning</b>.<br>"
                "• <b>What is NEVER collected:</b> No keylogging, no audio recording storage, no passwords or "
                "OAuth tokens logged, and no automatic cloud uploads without your explicit bug report."
            )
            lbl_beta_box.setWordWrap(True)
            lbl_beta_box.setTextFormat(Qt.TextFormat.RichText)
            lbl_beta_box.setStyleSheet(
                "background-color: #141418; border: 1px solid #3f3f46; border-radius: 5px; "
                "padding: 8px; font-size: 11px; color: #d4d4d8;"
            )
            s_lay.addWidget(lbl_beta_box)

            already_ack = bool(getattr(self.overlay, "beta_telemetry_acknowledged", False)) if self.overlay else False
            self.chk_wiz_beta_ack = QCheckBox(
                "I acknowledge what diagnostic info is collected and used in bug/issue reports (stored locally for up to 7 days)."
            )
            self.chk_wiz_beta_ack.setChecked(already_ack)
            self.chk_wiz_beta_ack.toggled.connect(self._sync_finish_btn_enabled)
            s_lay.addWidget(self.chk_wiz_beta_ack)

        lbl_tray = QLabel(
            "<i>💡 Tip: Streamer Calyx stays ready in your Windows System Tray (click the <b>^</b> arrow near the clock).</i>"
        )
        lbl_tray.setWordWrap(True)
        lbl_tray.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        s_lay.addWidget(lbl_tray)
        lay.addWidget(grp_sys)

        self.lbl_finish_summary = QLabel("")
        self.lbl_finish_summary.setWordWrap(True)
        lay.addWidget(self.lbl_finish_summary)

        lay.addStretch()
        return page

    def _refresh_finish_view(self):
        role = self._selected_role()
        sub = self._selected_director_subrole()
        self.grp_dir_audio_out.setVisible(role == "director" and sub in ("p2p", "lan"))

        # Highlight role-pertinent plugins
        live_only = {"calyx.streamelements", "calyx.streamlabs"}
        for pid, chk in self._plugin_checks.items():
            if role == "streamer" or role == "hybrid":
                chk.setVisible(True)
            elif role == "content_creator":
                chk.setVisible(pid not in live_only)
            else:
                chk.setVisible(pid in ("calyx.backstage_chat", "calyx.teleprompter"))

        self.lbl_finish_summary.setText(
            f"<b>Ready!</b> Active Role: <code>{role}</code>"
            + (f" (<code>{sub}</code>)" if role == "director" else "")
            + ". Irrelevant tabs & background daemons will automatically stay tucked away."
        )
        self._sync_finish_btn_enabled()

    def _sync_finish_btn_enabled(self):
        is_last = (self._route_pos == len(self._route_pages) - 1)
        if is_last and hasattr(self, "chk_wiz_beta_ack"):
            self.btn_next.setEnabled(self.chk_wiz_beta_ack.isChecked())
        else:
            self.btn_next.setEnabled(True)

    # ------------------------------------------------------------------
    # Actions & Diagnostics
    # ------------------------------------------------------------------
    def _browse_folder(self, line_edit: QLineEdit):
        folder = QFileDialog.getExistingDirectory(self, "Select OBS / SLOBS Replay Folder", line_edit.text().strip())
        if folder:
            line_edit.setText(folder)

    def _open_audio_diagnostics(self):
        try:
            from audio_diagnostics import AudioDiagnosticsDialog
            ac_eng = getattr(self.overlay, "auto_clip_engine", None)
            AudioDiagnosticsDialog(self, overlay_app=self.overlay, engine=ac_eng).exec()
        except Exception as e:
            log_debug("ERROR", f"Wizard AudioDiagnostics error: {e}")

    def _play_test_chime(self):
        sb_eng = getattr(self.overlay, "soundboard_engine", None)
        if sb_eng and hasattr(sb_eng, "play_marker_chime"):
            try:
                sb_eng.play_marker_chime()
                return
            except Exception:
                pass
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_OK)
        except Exception:
            pass

    def _verify_kick_public(self):
        slug = self.txt_wiz_kick_slug.text().strip().lstrip("@")
        if not slug:
            return
        try:
            from platform_gateway import fetch_kick_public_channel
            ok, info = fetch_kick_public_channel(slug)
            if ok:
                QMessageBox.information(self, "Kick Verified", f"✅ Found Kick channel: {info.get('slug', slug)}")
            else:
                QMessageBox.warning(self, "Kick Verify", info.get("error", "Could not verify Kick channel."))
        except Exception as e:
            QMessageBox.warning(self, "Kick Verify", str(e))

    def _test_wiz_discord_webhook(self):
        from discord_webhook import (
            build_going_live_payload,
            post_discord_webhook_sync,
            validate_discord_webhook_url,
        )
        url = self.txt_wiz_discord_hook.text().strip()
        if not validate_discord_webhook_url(url):
            self.lbl_wiz_discord_res.setText("⚠️ Invalid Discord webhook URL.")
            self.lbl_wiz_discord_res.setStyleSheet("font-size: 11px; color: #fbbf24;")
            return
        payload = build_going_live_payload(
            channel=getattr(self.overlay, "twitch_channel", "") or "YourChannel",
            title="Test Going-Live Card",
            category="Streamer Calyx Setup",
            url="https://twitch.tv",
        )
        ok, msg = post_discord_webhook_sync(url, payload, timeout=8.0)
        self.lbl_wiz_discord_res.setText(f"✅ {msg}" if ok else f"⚠️ {msg}")
        self.lbl_wiz_discord_res.setStyleSheet("font-size: 11px; color: #22c55e;" if ok else "font-size: 11px; color: #fbbf24;")

    def _refresh_wiz_twitch_ui(self):
        tok = bool(getattr(self.overlay, "twitch_token", "")) if self.overlay else False
        disp = (getattr(self.overlay, "twitch_display_name", "") or getattr(self.overlay, "twitch_login", "") or getattr(self.overlay, "twitch_channel", "")) if self.overlay else ""
        link_style = "QPushButton { background-color: #9146ff; color: white; font-weight: bold; padding: 4px 10px; border-radius: 4px; }"
        unlink_style = "QPushButton { background-color: #27272a; color: #efeff1; border: 1px solid #3f3f46; font-weight: bold; padding: 4px 10px; border-radius: 4px; }"
        if hasattr(self, "lbl_wiz_tw") and hasattr(self, "btn_wiz_tw"):
            if tok:
                self.lbl_wiz_tw.setText(f"🟢 Connected: @{disp}" if disp else "🟢 Connected")
                self.btn_wiz_tw.setText("🔓 Unlink Twitch Account")
                self.btn_wiz_tw.setStyleSheet(unlink_style)
            else:
                self.lbl_wiz_tw.setText("Not linked")
                self.btn_wiz_tw.setText("🔑 Link Twitch Account")
                self.btn_wiz_tw.setStyleSheet(link_style)
        if hasattr(self, "lbl_wiz_mod_tw") and hasattr(self, "btn_wiz_mod_tw"):
            mod_name = (getattr(self.overlay, "twitch_login", "") or disp) if self.overlay else ""
            if tok:
                self.lbl_wiz_mod_tw.setText(f"🟢 Signed in as @{mod_name}" if mod_name else "🟢 Connected")
                self.btn_wiz_mod_tw.setText("🔓 Unlink Twitch Account")
                self.btn_wiz_mod_tw.setStyleSheet(unlink_style)
            else:
                self.lbl_wiz_mod_tw.setText("Not linked yet")
                self.btn_wiz_mod_tw.setText("🔑 Link Your Twitch Account")
                self.btn_wiz_mod_tw.setStyleSheet(link_style)

    def _on_wiz_twitch_clicked(self, for_mod: bool = False):
        if not self.overlay:
            return
        if getattr(self.overlay, "twitch_token", ""):
            self.overlay.twitch_token = ""
            self.overlay.twitch_user_id = ""
            self.overlay.twitch_display_name = ""
            self.overlay.twitch_login = ""
            self.overlay.twitch_broadcaster_type = ""
            if not for_mod:
                self.overlay.twitch_channel = ""
            self._refresh_wiz_twitch_ui()
            if self.settings_win and hasattr(self.settings_win, "tab_twitch") and hasattr(self.settings_win.tab_twitch, "refresh_status"):
                self.settings_win.tab_twitch.refresh_status()
            return
        self._start_wizard_twitch_oauth(for_mod=for_mod)

    def _refresh_wiz_yt_ui(self):
        if not hasattr(self, "btn_wiz_yt_oauth"):
            return
        gw = getattr(self.overlay, "platform_gateway", None) if self.overlay else None
        yt_tok = bool(getattr(gw, "yt_access_token", "")) if gw else False
        yt_name = (getattr(gw, "yt_channel_title", "") or getattr(gw, "yt_channel_id", "") or "YouTube Connected") if gw else ""
        if yt_tok:
            self.btn_wiz_yt_oauth.setText("🔓 Unlink YouTube")
            self.btn_wiz_yt_oauth.setStyleSheet("QPushButton { background-color: #27272a; color: #efeff1; border: 1px solid #3f3f46; font-weight: bold; padding: 4px 10px; border-radius: 4px; }")
            self.lbl_wiz_yt_status.setText(f"🟢 Linked via Google OAuth: {yt_name}")
            self.lbl_wiz_yt_status.setStyleSheet("font-size: 11px; color: #34d399;")
        else:
            self.btn_wiz_yt_oauth.setText("🔑 Sign In with Google")
            self.btn_wiz_yt_oauth.setStyleSheet("QPushButton { background-color: #dc2626; color: white; font-weight: bold; padding: 4px 10px; border-radius: 4px; }")
            self.lbl_wiz_yt_status.setText("Optional: paste a Google Desktop Client ID to link YouTube Live API.")
            self.lbl_wiz_yt_status.setStyleSheet("font-size: 11px; color: #a1a1aa;")

    def _on_wiz_yt_oauth_clicked(self):
        gw = getattr(self.overlay, "platform_gateway", None) if self.overlay else None
        if not gw:
            return
        if getattr(gw, "yt_access_token", ""):
            gw.yt_access_token = ""
            gw.yt_refresh_token = ""
            gw.yt_channel_id = ""
            gw.yt_channel_title = ""
            gw.yt_active_broadcast = {}
            self._refresh_wiz_yt_ui()
            if self.settings_win and hasattr(self.settings_win, "tab_gateway") and hasattr(self.settings_win.tab_gateway, "refresh_status"):
                self.settings_win.tab_gateway.refresh_status()
            return

        cid = self.txt_wiz_yt_cid.text().strip()
        csec = self.txt_wiz_yt_secret.text().strip()
        if not cid:
            QMessageBox.warning(
                self,
                "Google Client ID Needed",
                "Enter your Google Cloud OAuth2 Desktop Client ID in the 'Google Client ID' field first.",
            )
            return
        gw.yt_client_id = cid
        gw.yt_client_secret = csec
        try:
            from platform_gateway import YouTubeOAuthWorker
            self.btn_wiz_yt_oauth.setEnabled(False)
            self.btn_wiz_yt_oauth.setText("Authorizing...")
            self._yt_worker = YouTubeOAuthWorker(cid, csec)

            def _on_yt_ok(data: dict):
                self.btn_wiz_yt_oauth.setEnabled(True)
                gw.yt_access_token = data.get("access_token", "")
                gw.yt_refresh_token = data.get("refresh_token", "") or gw.yt_refresh_token
                gw.yt_token_expires_at = float(data.get("expires_at", 0.0))
                gw.yt_channel_id = data.get("channel_id", "")
                gw.yt_channel_title = data.get("channel_title", "")
                if gw.yt_channel_title and not self.txt_wiz_yt_handle.text().strip():
                    self.txt_wiz_yt_handle.setText(gw.yt_channel_title)
                self._refresh_wiz_yt_ui()
                if self.settings_win and hasattr(self.settings_win, "tab_gateway") and hasattr(self.settings_win.tab_gateway, "refresh_status"):
                    self.settings_win.tab_gateway.refresh_status()

            def _on_yt_err(err: str):
                self.btn_wiz_yt_oauth.setEnabled(True)
                self._refresh_wiz_yt_ui()
                QMessageBox.warning(self, "YouTube Auth Error", err)

            self._yt_worker.auth_success.connect(_on_yt_ok)
            self._yt_worker.auth_error.connect(_on_yt_err)
            self._yt_worker.start()
        except Exception as e:
            self.btn_wiz_yt_oauth.setEnabled(True)
            self._refresh_wiz_yt_ui()
            log_debug("ERROR", f"Wizard YouTube OAuth error: {e}")

    def _start_wizard_twitch_oauth(self, for_mod: bool = False):
        if not self.overlay:
            return
        btn = getattr(self, "btn_wiz_mod_tw", None) if for_mod else getattr(self, "btn_wiz_tw", None)
        attr = "_mod_twitch_worker" if for_mod else "_twitch_worker"
        old_worker = getattr(self, attr, None)
        if old_worker is not None:
            try:
                old_worker.running = False
                old_worker.wait(800)
            except Exception:
                pass
        try:
            from settings_ui import TwitchAuthWorker, fetch_twitch_user_info, fetch_twitch_broadcaster_type
            cid = (getattr(self.overlay, "twitch_client_id", "") or "").strip() or "09inz20qnc8wbc7qemz9jl6kqf8iad"
            redir = (getattr(self.overlay, "twitch_redirect_uri", "") or "").strip() or "http://localhost:17563"
            self.overlay.twitch_client_id = cid
            self.overlay.twitch_redirect_uri = redir

            if btn:
                btn.setEnabled(False)
                btn.setText("Authorizing...")

            worker = TwitchAuthWorker(cid, 17563, redir)

            def _on_tok(tok: str):
                if btn:
                    btn.setEnabled(True)
                self.overlay.twitch_token = tok
                try:
                    login_name, uid, disp = fetch_twitch_user_info(tok, cid)
                    btype = fetch_twitch_broadcaster_type(tok, cid, login_name or "")
                except Exception:
                    login_name, uid, disp, btype = "", "", "", ""
                self.overlay.twitch_user_id = uid or ""
                self.overlay.twitch_display_name = disp or ""
                self.overlay.twitch_login = login_name or ""
                self.overlay.twitch_broadcaster_type = btype or ""
                if not for_mod:
                    self.overlay.twitch_channel = login_name or disp or ""
                self._refresh_wiz_twitch_ui()
                if self.settings_win and hasattr(self.settings_win, "tab_twitch") and hasattr(self.settings_win.tab_twitch, "refresh_status"):
                    self.settings_win.tab_twitch.refresh_status()

            def _on_err(err: str):
                if btn:
                    btn.setEnabled(True)
                self._refresh_wiz_twitch_ui()
                QMessageBox.warning(self, "Twitch Auth Error", str(err))

            worker.token_received.connect(_on_tok)
            worker.auth_error.connect(_on_err)
            setattr(self, attr, worker)
            worker.start()
        except Exception as e:
            if btn:
                btn.setEnabled(True)
            self._refresh_wiz_twitch_ui()
            log_debug("ERROR", f"Wizard Twitch OAuth error: {e}")
            QMessageBox.warning(self, "Twitch Auth Error", f"Could not start Twitch login:\n{e}")

    def _browse_wiz_broadcast_exe(self):
        p, _ = QFileDialog.getOpenFileName(
            self,
            "Select OBS Studio or Streamlabs Desktop Executable",
            self.txt_wiz_broadcast_exe.text().strip(),
            "Executables (*.exe);;All Files (*)",
        )
        if p:
            self.txt_wiz_broadcast_exe.setText(p)

    def _open_wiz_broadcast_app(self):
        exe = self.txt_wiz_broadcast_exe.text().strip()
        if not exe or not os.path.exists(exe):
            self.lbl_slobs_res.setText("🟡 Please browse to your OBS / Streamlabs .exe first.")
            self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #eab308;")
            return
        try:
            from stream_launch_tab import launch_detached_broadcast_app
            launch_detached_broadcast_app(exe)
            self.lbl_slobs_res.setText("🟡 Launching streaming software... wait a few seconds, then click Capture.")
            self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #eab308;")
        except Exception as e:
            self.lbl_slobs_res.setText(f"🔴 Failed to launch: {e}")
            self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #ef4444;")

    def _capture_wiz_slobs_profile(self):
        try:
            from streamlabs_client import get_streamlabs_client
            client = get_streamlabs_client()
            if not client:
                self.lbl_slobs_res.setText("🟡 Streamlabs/OBS client unavailable.")
                return
            mode = self.combo_wiz_slobs_mode.currentData() if hasattr(self, "combo_wiz_slobs_mode") else "local"
            host = self.txt_wiz_slobs_host.text().strip() if hasattr(self, "txt_wiz_slobs_host") else "127.0.0.1"
            port_txt = self.txt_wiz_slobs_port.text().strip() if hasattr(self, "txt_wiz_slobs_port") else "59650"
            token = self.txt_wiz_slobs_token.text().strip() if hasattr(self, "txt_wiz_slobs_token") else ""
            try:
                port = int(port_txt)
            except Exception:
                port = 59650
            client.configure_connection(mode=mode or "local", host=host or "127.0.0.1", port=port, token=token)
            if not client.is_connected():
                client.connect_client()
            if not client.is_connected():
                self.lbl_slobs_res.setText("🔴 Not connected. Click 'Open Streaming Software' first and wait until it finishes loading.")
                self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #ef4444;")
                return
            ok, msg, _ = client.capture_and_save_profile()
            if ok:
                self.lbl_slobs_res.setText(f"🟢 {msg}")
                self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #22c55e; font-weight: bold;")
                if self.settings_win and hasattr(self.settings_win, "tab_launch") and hasattr(self.settings_win.tab_launch, "_refresh_launch_scene_dropdown"):
                    self.settings_win.tab_launch._refresh_launch_scene_dropdown()
            else:
                self.lbl_slobs_res.setText(f"🔴 {msg}")
                self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #ef4444;")
        except Exception as e:
            self.lbl_slobs_res.setText(f"🔴 Capture failed: {e}")
            self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #ef4444;")

    def _test_slobs_conn(self):
        try:
            from streamlabs_client import get_streamlabs_client
            client = get_streamlabs_client()
            if not client:
                self.lbl_slobs_res.setText("🟡 Streamlabs/OBS client unavailable.")
                self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #eab308;")
                return

            mode = self.combo_wiz_slobs_mode.currentData() if hasattr(self, "combo_wiz_slobs_mode") else "local"
            host = self.txt_wiz_slobs_host.text().strip() if hasattr(self, "txt_wiz_slobs_host") else "127.0.0.1"
            port_txt = self.txt_wiz_slobs_port.text().strip() if hasattr(self, "txt_wiz_slobs_port") else "59650"
            token = self.txt_wiz_slobs_token.text().strip() if hasattr(self, "txt_wiz_slobs_token") else ""
            try:
                port = int(port_txt)
            except Exception:
                port = 59650

            client.configure_connection(mode=mode or "local", host=host or "127.0.0.1", port=port, token=token)
            if not client.is_connected():
                client.connect_client()

            if client.is_connected():
                scenes = client.get_cached_scenes() if hasattr(client, "get_cached_scenes") else []
                self.lbl_slobs_res.setText(
                    f"🟢 Connected! Streamlabs / OBS bridge is active ({len(scenes)} scene(s) cached)."
                )
                self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #22c55e; font-weight: bold;")
            else:
                self.lbl_slobs_res.setText(
                    "🟡 Not reachable right now — make sure Streamlabs Desktop or OBS is running, or configure later in Stream Director."
                )
                self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #eab308;")
        except Exception as e:
            self.lbl_slobs_res.setText(f"🟡 Could not verify right now ({e}).")
            self.lbl_slobs_res.setStyleSheet("font-size: 11px; color: #eab308;")

    # ------------------------------------------------------------------
    # Skip / Cancel vs Finish
    # ------------------------------------------------------------------
    def _on_skip(self):
        """Safely exits without overwriting mode, monitor, audio, or account settings."""
        try:
            if self.overlay and not self._is_rerun:
                self.overlay.setup_wizard_completed = True
                if is_beta_build():
                    self.overlay.beta_telemetry_acknowledged = True
                if hasattr(self.overlay, "save_settings"):
                    self.overlay.save_settings()
        except Exception as e:
            log_debug("ERROR", f"SetupWizard skip error: {e}")
        self.reject()

    def _on_finish(self):
        try:
            role = self._selected_role()
            sub = self._selected_director_subrole()

            if self.overlay:
                # Theme
                if hasattr(self, "combo_wiz_theme"):
                    self.overlay.theme_preference = self.combo_wiz_theme.currentData()

                # Role-specific fields
                if role in ("streamer", "hybrid"):
                    socials = getattr(self.overlay, "creator_socials", {}) or {}
                    socials["youtube_handle"] = self.txt_wiz_yt_handle.text().strip()
                    socials["kick_slug"] = self.txt_wiz_kick_slug.text().strip().lstrip("@")
                    socials["discord_invite"] = self.txt_wiz_discord_inv.text().strip()
                    socials["tiktok_handle"] = self.txt_wiz_tiktok.text().strip()
                    socials["x_handle"] = self.txt_wiz_x.text().strip()
                    socials["bluesky_handle"] = self.txt_wiz_bsky.text().strip()
                    self.overlay.creator_socials = socials

                    d_cfg = getattr(self.overlay, "discord_go_live", {}) or {}
                    hook_url = self.txt_wiz_discord_hook.text().strip()
                    if hook_url:
                        d_cfg["webhook_url"] = hook_url
                        d_cfg["enabled"] = True
                    d_cfg["post_on_launch"] = self.chk_wiz_discord_launch.isChecked()
                    self.overlay.discord_go_live = d_cfg

                    # Monitor & Border
                    mon_idx = self.combo_wiz_monitor.currentData()
                    if mon_idx is not None:
                        self.overlay.target_monitor_index = mon_idx
                        if hasattr(self.overlay, "update_monitor_geometry"):
                            self.overlay.update_monitor_geometry(mon_idx)
                    self.overlay.border_color = self._selected_border_color
                    if hasattr(self.overlay, "set_primary_hotkey_enabled"):
                        self.overlay.set_primary_hotkey_enabled(self.chk_wiz_primary_hk.isChecked())
                    else:
                        self.overlay.primary_hotkey_enabled = self.chk_wiz_primary_hk.isChecked()

                    # Audio & Auto-Clip
                    ac_eng = getattr(self.overlay, "auto_clip_engine", None)
                    in_dev = self.combo_wiz_in.currentData()
                    if ac_eng:
                        if in_dev:
                            ac_eng.set_device_by_name(in_dev)
                        ac_eng.voice_profile = self.combo_wiz_voice.currentData()
                        ac_eng.genre_preset = self.combo_wiz_genre.currentData()
                        ac_eng.enabled = self.chk_wiz_autoclip.isChecked()
                    sb_eng = getattr(self.overlay, "soundboard_engine", None)
                    out_dev = self.combo_wiz_out.currentData()
                    if sb_eng is not None and out_dev is not None:
                        sb_eng.set_output_device(out_dev)
                    rep_dir = self.txt_wiz_replay_dir.text().strip()
                    if rep_dir:
                        if self.overlay and hasattr(self.overlay, "set_clip_vault_dir"):
                            self.overlay.set_clip_vault_dir(rep_dir, save=False)
                        elif self.settings_win and hasattr(self.settings_win, "tab_autoclip"):
                            cv = getattr(self.settings_win.tab_autoclip, "clip_vault", None)
                            if cv:
                                cv.set_replay_dir(rep_dir)

                    # Save Broadcast App Exe & Clip Folder from SLOBS page if provided
                    wiz_exe = self.txt_wiz_broadcast_exe.text().strip() if hasattr(self, "txt_wiz_broadcast_exe") else ""
                    if wiz_exe:
                        self.overlay.broadcast_app_exe = wiz_exe
                        if self.settings_win and hasattr(self.settings_win, "tab_system") and hasattr(self.settings_win.tab_system, "txt_broadcast_exe"):
                            self.settings_win.tab_system.txt_broadcast_exe.setText(wiz_exe)
                    slobs_rep = self.txt_wiz_slobs_replay_dir.text().strip() if hasattr(self, "txt_wiz_slobs_replay_dir") else ""
                    if slobs_rep and not rep_dir:
                        if self.overlay and hasattr(self.overlay, "set_clip_vault_dir"):
                            self.overlay.set_clip_vault_dir(slobs_rep, save=False)

                    # Co-Host Remote Director / Bouncer Gate
                    ds = dict(getattr(self.overlay, "director_settings", {}) or {})
                    ds["enable_wan_p2p"] = self.chk_wiz_enable_cohost.isChecked()
                    cohost_tw = self.txt_wiz_cohost_tw.text().strip().lstrip("@")
                    if cohost_tw:
                        ds["allowed_twitch_user"] = cohost_tw
                    raw_pk = self.txt_wiz_passkey.text().strip()
                    if raw_pk:
                        ds["p2p_passkey_raw"] = raw_pk
                        if not self._generated_passkey_salt or not self._generated_passkey_hash:
                            try:
                                from director_security import PasskeyManager
                                import secrets
                                self._generated_passkey_salt = secrets.token_hex(16)
                                self._generated_passkey_hash = PasskeyManager.hash_passkey(raw_pk, self._generated_passkey_salt)
                            except Exception:
                                pass
                        ds["p2p_passkey_salt"] = self._generated_passkey_salt
                        ds["p2p_passkey_hash"] = self._generated_passkey_hash
                    self.overlay.director_settings = ds
                    if self.settings_win and hasattr(self.settings_win, "tab_director") and hasattr(self.settings_win.tab_director, "load_from_settings"):
                        self.settings_win.tab_director.load_from_settings()

                elif role == "content_creator":
                    socials = getattr(self.overlay, "creator_socials", {}) or {}
                    socials["youtube_handle"] = self.txt_cr_yt.text().strip()
                    socials["tiktok_handle"] = self.txt_cr_tiktok.text().strip()
                    socials["discord_invite"] = self.txt_cr_discord_inv.text().strip()
                    socials["x_handle"] = self.txt_cr_x.text().strip()
                    socials["bluesky_handle"] = self.txt_cr_bsky.text().strip()
                    self.overlay.creator_socials = socials

                    hook_url = self.txt_cr_discord_hook.text().strip()
                    if hook_url:
                        d_cfg = getattr(self.overlay, "discord_go_live", {}) or {}
                        d_cfg["webhook_url"] = hook_url
                        d_cfg["enabled"] = True
                        self.overlay.discord_go_live = d_cfg

                    mon_idx = self.combo_wiz_monitor.currentData()
                    if mon_idx is not None:
                        self.overlay.target_monitor_index = mon_idx
                        if hasattr(self.overlay, "update_monitor_geometry"):
                            self.overlay.update_monitor_geometry(mon_idx)
                    self.overlay.border_color = self._selected_border_color
                    if hasattr(self.overlay, "set_primary_hotkey_enabled"):
                        self.overlay.set_primary_hotkey_enabled(self.chk_wiz_primary_hk.isChecked())
                    else:
                        self.overlay.primary_hotkey_enabled = self.chk_wiz_primary_hk.isChecked()

                    ac_eng = getattr(self.overlay, "auto_clip_engine", None)
                    in_dev = self.combo_cr_in.currentData()
                    if ac_eng:
                        if in_dev:
                            ac_eng.set_device_by_name(in_dev)
                        ac_eng.genre_preset = self.combo_cr_genre.currentData()
                        ac_eng.enabled = self.chk_cr_autoclip.isChecked()
                    sb_eng = getattr(self.overlay, "soundboard_engine", None)
                    out_dev = self.combo_cr_out.currentData()
                    if sb_eng is not None and out_dev is not None:
                        sb_eng.set_output_device(out_dev)
                    rep_dir = self.txt_cr_replay_dir.text().strip()
                    if self.settings_win and hasattr(self.settings_win, "tab_autoclip"):
                        cv = getattr(self.settings_win.tab_autoclip, "clip_vault", None)
                        if cv:
                            cv.auto_rename = self.chk_cr_autorename.isChecked()
                    if rep_dir:
                        if self.overlay and hasattr(self.overlay, "set_clip_vault_dir"):
                            self.overlay.set_clip_vault_dir(rep_dir, save=False)
                        elif self.settings_win and hasattr(self.settings_win, "tab_autoclip"):
                            cv = getattr(self.settings_win.tab_autoclip, "clip_vault", None)
                            if cv:
                                cv.set_replay_dir(rep_dir)

                elif role == "director":
                    ds = dict(getattr(self.overlay, "director_settings", {}) or {})
                    if sub == "p2p":
                        ds["conn_mode"] = "webrtc_client"
                        ds["p2p_target_channel"] = self.txt_dir_p2p_chan.text().strip().lstrip("@")
                        ds["p2p_client_passkey"] = self.txt_dir_p2p_key.text().strip()
                    elif sub == "lan":
                        ds["conn_mode"] = "remote"
                        ds["remote_host"] = self.txt_dir_lan_ip.text().strip() or "127.0.0.1"
                        ds["remote_port"] = self.txt_dir_lan_port.text().strip() or "59650"
                        ds["api_key"] = self.txt_dir_lan_token.text().strip()
                    elif sub == "chat_mod":
                        mod_target = self.txt_dir_mod_target.text().strip().lstrip("@")
                        if mod_target:
                            self.overlay.twitch_channel = mod_target
                    if hasattr(self, "combo_dir_monitor"):
                        ds["target_monitor_idx"] = self.combo_dir_monitor.currentData() or 0
                    if hasattr(self, "chk_dir_app_mode"):
                        ds["app_mode"] = self.chk_dir_app_mode.isChecked()
                    self.overlay.director_settings = ds

                    if sub in ("p2p", "lan") and hasattr(self, "combo_dir_out"):
                        sb_eng = getattr(self.overlay, "soundboard_engine", None)
                        out_dev = self.combo_dir_out.currentData()
                        if sb_eng is not None and out_dev is not None:
                            sb_eng.set_output_device(out_dev)

                # System & Beta Telemetry
                self.overlay.start_on_boot = self.chk_wiz_boot.isChecked()
                self.overlay.update_channel = self.combo_wiz_channel.currentData()
                if is_beta_build():
                    self.overlay.beta_telemetry_acknowledged = (
                        self.chk_wiz_beta_ack.isChecked() if hasattr(self, "chk_wiz_beta_ack") else True
                    )
                self.overlay.setup_wizard_completed = True

                # Seed Creator Socials & Director URL
                try:
                    from cycler_engine import seed_creator_socials
                    seed_creator_socials(self.overlay, force=False)
                except Exception:
                    pass

                # Apply Role Profile (syncs legacy flags, daemons & UI)
                if hasattr(self.overlay, "set_role_profile"):
                    self.overlay.set_role_profile(role, sub if role == "director" else None, save=False)

                # Sync SettingsWindow tabs
                if self.settings_win:
                    if hasattr(self.settings_win, "tab_monitor"):
                        self.settings_win.tab_monitor.refresh_monitors()
                        self.settings_win.tab_monitor.monitor_combo.setCurrentIndex(
                            getattr(self.overlay, "target_monitor_index", 0)
                        )
                    if hasattr(self.settings_win, "tab_audio"):
                        self.settings_win.tab_audio.refresh_devices()
                    if hasattr(self.settings_win, "tab_gateway") and hasattr(self.settings_win.tab_gateway, "refresh_discord_fields"):
                        self.settings_win.tab_gateway.refresh_discord_fields()
                    if hasattr(self.settings_win, "tab_launch") and hasattr(self.settings_win.tab_launch, "refresh_discord_status"):
                        self.settings_win.tab_launch.refresh_discord_status()
                    if hasattr(self.settings_win, "get_role_home_index"):
                        self.settings_win.set_view_index(self.settings_win.get_role_home_index())
                    if hasattr(self.settings_win, "refresh_theme"):
                        self.settings_win.refresh_theme()

                # Async install any newly checked core plugins
                pm = getattr(self.overlay, "plugin_manager", None)
                if pm and self._plugin_checks:
                    installed_ids = set(pm._registry.keys()) if hasattr(pm, "_registry") else set()
                    to_install = [
                        pid for pid, chk in self._plugin_checks.items()
                        if chk.isChecked() and pid not in installed_ids
                    ]
                    if to_install:
                        ov_ref = self.overlay
                        sw_ref = self.settings_win
                        if not hasattr(ov_ref, "_wizard_plugin_workers"):
                            ov_ref._wizard_plugin_workers = []
                        w = _WizardCorePluginWorker(pm, to_install, parent=ov_ref)

                        def _on_installed(pid: str, ok: bool, path_or_err: str):
                            if ok and hasattr(pm, "install_calyxplugin"):
                                inst_ok, inst_msg = pm.install_calyxplugin(path_or_err)
                                log_debug("PLUGIN" if inst_ok else "PLUGIN_ERR", f"Wizard plugin install '{pid}': {inst_msg}")
                                try:
                                    if os.path.exists(path_or_err):
                                        os.remove(path_or_err)
                                except Exception:
                                    pass
                                if inst_ok and sw_ref and hasattr(sw_ref, "tab_plugins"):
                                    try:
                                        sw_ref.tab_plugins.refresh_list()
                                    except Exception:
                                        pass
                            else:
                                log_debug("PLUGIN_ERR", f"Wizard plugin download failed '{pid}': {path_or_err}")

                        def _on_worker_done(_w=w):
                            try:
                                if hasattr(ov_ref, "_wizard_plugin_workers") and _w in ov_ref._wizard_plugin_workers:
                                    ov_ref._wizard_plugin_workers.remove(_w)
                            except Exception:
                                pass

                        w.finished_one.connect(_on_installed)
                        w.finished.connect(_on_worker_done)
                        ov_ref._wizard_plugin_workers.append(w)
                        w.start()

                if hasattr(self.overlay, "save_settings"):
                    self.overlay.save_settings()
        except Exception as e:
            log_debug("ERROR", f"SetupWizard finish error: {e}")
        self.accept()
