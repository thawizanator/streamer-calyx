"""
Automated QA & Regression Suite for Streamer Calyx v4.0.0-beta.2
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication

import about_tab
import cycler_engine
import discord_webhook
from plugin_engine import PluginManager
from settings_ui import PAGE_TITLES, SIDEBAR_CATEGORIES, SettingsWindow
from setup_wizard import SetupWizardDialog

_APP = QApplication.instance() or QApplication([])


class _DummyEngine:
    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self.streamer_mode_active = False
        self.selected_device_name = ""
        self.voice_profile = "dynamic"
        self.genre_preset = "default"
        self.items = [dict(x) for x in cycler_engine.SAMPLE_TRIVIA]
        self.interval_seconds = 20
        self.seconds_remaining = 20
        self.current_index = 0
        self.subphase = "QUESTION"
        self.items_changed = MagicMock()

    def set_streamer_mode(self, val: bool):
        self.streamer_mode_active = bool(val)

    def get_available_devices(self):
        return []

    def get_output_devices(self):
        return []

    def set_device_by_name(self, name: str):
        self.selected_device_name = name

    def set_output_device(self, name: str):
        self.selected_device_name = name

    def _publish_current_state(self):
        pass

    def export_settings(self):
        return {}


class _DummyOverlay:
    def __init__(self):
        self.role_profile = "streamer"
        self.director_subrole = "p2p"
        self.unlocked_tab_overrides = []
        self.streamer_mode = True
        self.content_creator_mode = True
        self.target_monitor_index = 0
        self.border_color = QColor("#ff0000")
        self.border_thickness = 10
        self.border_opacity = 1.0
        self.is_flashing = False
        self.flash_speed_name = "Squirrel"
        self.activation_hotkey = "ctrl+add"
        self.primary_hotkey_enabled = False
        self.start_on_boot = False
        self.update_channel = "beta"
        self.theme_preference = "dark"
        self.sidebar_collapsed = False
        self.collapsed_categories = []
        self.setup_wizard_completed = True
        self.beta_telemetry_acknowledged = True
        self.twitch_channel = "teststreamer"
        self.twitch_login = "teststreamer"
        self.twitch_display_name = "TestStreamer"
        self.twitch_user_id = "12345"
        self.twitch_token = "tok_abc"
        self.twitch_client_id = "cid_abc"
        self.twitch_redirect_uri = "http://localhost:17563"
        self.twitch_macros = []
        self.director_settings = {"p2p_passkey_raw": "DIR-1111-2222"}
        self.creator_socials = {
            "youtube_handle": "",
            "kick_slug": "",
            "discord_invite": "",
            "tiktok_handle": "",
            "x_handle": "",
            "bluesky_handle": "",
        }
        self.discord_go_live = {
            "enabled": False,
            "webhook_url": "",
            "ping_target": "",
            "message_template": discord_webhook.DEFAULT_GO_LIVE_TEMPLATE,
            "post_on_launch": False,
        }
        self.auto_clip_engine = _DummyEngine(enabled=False)
        self.soundboard_engine = _DummyEngine(enabled=False)
        self.cycler_engine = _DummyEngine(enabled=False)
        self.input_manager = None
        self.platform_gateway = None
        self.plugin_manager = None
        self.settings_window = None
        self.saved_count = 0

    def save_settings(self):
        self.saved_count += 1

    def set_role_profile(self, rp: str, sub: str | None = None, *, save: bool = True):
        self.role_profile = rp
        if sub is not None:
            self.director_subrole = sub
        if rp in ("streamer", "hybrid"):
            self.streamer_mode = True
            self.content_creator_mode = True
        elif rp == "content_creator":
            self.streamer_mode = False
            self.content_creator_mode = True
        elif rp == "director":
            self.streamer_mode = False
            self.content_creator_mode = False
        if self.auto_clip_engine:
            self.auto_clip_engine.set_streamer_mode(rp in ("streamer", "content_creator", "hybrid"))
        if self.settings_window and hasattr(self.settings_window, "update_role_profile_state"):
            self.settings_window.update_role_profile_state()
        if save:
            self.save_settings()

    def set_primary_hotkey_enabled(self, enabled: bool):
        self.primary_hotkey_enabled = bool(enabled)

    def update_monitor_geometry(self, idx: int):
        pass

    def identify_monitors(self):
        pass


class _DummySettingsWin(SettingsWindow.__bases__[0]):
    def __init__(self, overlay):
        super().__init__()
        self.overlay = overlay
        self.tab_monitor = SimpleNamespace(
            monitor_combo=SimpleNamespace(setCurrentIndex=lambda _i: None),
            refresh_monitors=lambda: None,
        )
        self.tab_audio = SimpleNamespace(refresh_devices=lambda: None)
        self.tab_autoclip = SimpleNamespace(clip_vault=SimpleNamespace(replay_dir="", auto_rename=True, set_replay_dir=lambda p: None))
        self.tab_gateway = SimpleNamespace(refresh_discord_fields=lambda: None)
        self.tab_launch = SimpleNamespace(refresh_discord_status=lambda: None)
        self.last_view_idx = None

    def get_role_home_index(self):
        role = self.overlay.role_profile
        sub = self.overlay.director_subrole
        if role in ("streamer", "hybrid"):
            return 11
        if role == "content_creator":
            return 10 if self.overlay.auto_clip_engine.enabled else 0
        return 3 if sub == "chat_mod" else 7

    def set_view_index(self, idx: int):
        self.last_view_idx = idx

    def refresh_theme(self):
        pass


class TestBeta2BugFixes(unittest.TestCase):
    def test_slobs_conn_checks_method_not_bound_truthiness(self):
        ov = _DummyOverlay()
        sw = _DummySettingsWin(ov)
        wiz = SetupWizardDialog(sw)
        fake_client = MagicMock()
        fake_client.is_connected.return_value = False
        with patch("streamlabs_client.get_streamlabs_client", return_value=fake_client):
            wiz._test_slobs_conn()
        fake_client.configure_connection.assert_called_once()
        fake_client.connect_client.assert_called_once()
        self.assertIn("Not reachable", wiz.lbl_slobs_res.text())

    def test_skip_wizard_preserves_existing_settings(self):
        ov = _DummyOverlay()
        ov.role_profile = "content_creator"
        ov.target_monitor_index = 1
        ov.setup_wizard_completed = True
        sw = _DummySettingsWin(ov)
        wiz = SetupWizardDialog(sw)
        wiz.rad_director.setChecked(True)
        wiz._on_skip()
        self.assertEqual(ov.role_profile, "content_creator")
        self.assertEqual(ov.target_monitor_index, 1)
        self.assertEqual(ov.saved_count, 0)

    def test_monitor_index_reads_target_monitor_index(self):
        ov = _DummyOverlay()
        screens = _APP.screens()
        expected = 1 if len(screens) > 1 else 0
        ov.target_monitor_index = expected
        sw = _DummySettingsWin(ov)
        wiz = SetupWizardDialog(sw)
        self.assertEqual(wiz.combo_wiz_monitor.currentData(), expected)

    def test_discord_invite_updated(self):
        self.assertTrue(any("https://discord.gg/YS6DRbpMpS" in str(x) for x in cycler_engine.SAMPLE_SOCIALS))
        about_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "about_tab.py")
        with open(about_path, "r", encoding="utf-8") as f:
            self.assertIn("https://discord.gg/YS6DRbpMpS", f.read())


class TestDiscordWebhookAndSeeder(unittest.TestCase):
    def test_webhook_validation_and_obfuscation(self):
        valid1 = "https://discord.com/api/webhooks/1234567890/AbCdEf_123-xyz"
        valid2 = "https://discordapp.com/api/webhooks/1234567890/AbCdEf_123-xyz"
        self.assertTrue(discord_webhook.validate_discord_webhook_url(valid1))
        self.assertTrue(discord_webhook.validate_discord_webhook_url(valid2))
        self.assertFalse(discord_webhook.validate_discord_webhook_url("https://example.com/hook"))
        self.assertFalse(discord_webhook.validate_discord_webhook_url(""))

        obf = discord_webhook.obfuscate_webhook_url(valid1)
        self.assertNotIn("discord.com", obf)
        self.assertEqual(discord_webhook.deobfuscate_webhook_url(obf), valid1)

    def test_payload_and_cooldown_guard(self):
        payload = discord_webhook.build_going_live_payload(
            channel="ThaWiz",
            title="Ranked Grind",
            category="Halo",
            url="https://twitch.tv/thawiz",
            ping_target="@everyone",
        )
        self.assertEqual(payload["content"], "@everyone")
        self.assertEqual(payload["embeds"][0]["color"], 0x9146FF)
        self.assertIn("Ranked Grind", payload["embeds"][0]["description"])

        svc = discord_webhook.DiscordGoingLiveService()
        with patch.object(discord_webhook.DiscordWebhookWorker, "start", lambda self: None):
            ok1, _ = svc.dispatch_async("https://discord.com/api/webhooks/111/abc", payload, force=False, now=1000.0)
            ok2, msg2 = svc.dispatch_async("https://discord.com/api/webhooks/111/abc", payload, force=False, now=1050.0)
            ok3, _ = svc.dispatch_async("https://discord.com/api/webhooks/111/abc", payload, force=True, now=1050.0)
        self.assertTrue(ok1)
        self.assertFalse(ok2)
        self.assertIn("cooldown", msg2.lower())
        self.assertTrue(ok3)

    def test_seed_creator_socials(self):
        ov = _DummyOverlay()
        ov.twitch_channel = "hero_stream"
        ov.creator_socials["discord_invite"] = "https://discord.gg/hero"
        ov.creator_socials["tiktok_handle"] = "@herotiktok"
        td = SimpleNamespace(stream_url="")
        ov.settings_window = SimpleNamespace(tab_director=td)
        changed = cycler_engine.seed_creator_socials(ov, force=False)
        self.assertTrue(changed)
        self.assertEqual(td.stream_url, "https://twitch.tv/hero_stream")
        joined = " ".join(it["a"] for it in ov.cycler_engine.items)
        self.assertIn("twitch.tv/hero_stream", joined)
        self.assertIn("https://discord.gg/hero", joined)


class TestRoleMatrixAndPluginSuspension(unittest.TestCase):
    def test_role_tab_hiding_matrix_and_collapsed_sync(self):
        ov = _DummyOverlay()
        ov.cycler_engine = None
        ov.auto_clip_engine = None
        ov.soundboard_engine = None
        with patch("streamlabs_client.get_streamlabs_client") as mock_get_slobs:
            sl = MagicMock()
            sl.is_connected.return_value = False
            mock_get_slobs.return_value = sl
            win = SettingsWindow(ov)
            ov.settings_window = win

            # Streamer -> Content Creator
            ov.set_role_profile("content_creator")
            self.assertTrue(win.btn_nav_autoclip.isHidden() is False)
            self.assertTrue(win.btn_nav_launch.isHidden())
            self.assertTrue(win.btn_nav_twitch.isHidden())
            self.assertTrue(win.btn_nav_gateway.isHidden())
            self.assertTrue(win.btn_nav_director.isHidden())
            self.assertEqual(win.combo_collapsed_nav.findData(11), -1)

            # Empty category check: PLUGINS stays visible even when empty; other empty categories stay hidden
            for cat_id, cat_box in win._cat_containers.items():
                hdr_btn, _ = win._cat_headers[cat_id]
                lay = cat_box.layout()
                vis_children = sum(1 for i in range(lay.count()) if not lay.itemAt(i).widget().isHidden())
                if cat_id == "plugins":
                    self.assertFalse(hdr_btn.isHidden())
                elif vis_children == 0:
                    self.assertTrue(hdr_btn.isHidden())

            # Content Creator -> Director (chat_mod) while viewing Auto-Clip (10) -> redirects to 3
            win.set_view_index(10)
            ov.set_role_profile("director", "chat_mod")
            self.assertEqual(win.stacked_pages.currentIndex(), 3)
            self.assertTrue(win.btn_nav_director.isHidden())
            self.assertFalse(win.btn_nav_twitch.isHidden())
            self.assertIn("Platform Macros", win.btn_nav_twitch.text())
            self.assertEqual(win.tab_twitch.lbl_broadcaster_channel.text(), "🎯 Target Streamer's Channel:")

            # Tokens & passkey preserved across switches
            self.assertEqual(ov.twitch_token, "tok_abc")
            self.assertEqual(ov.director_settings["p2p_passkey_raw"], "DIR-1111-2222")

            # Stop timers on cleanup
            if hasattr(win, "tab_launch"):
                win.tab_launch.stop_telemetry()

    def test_plugin_manager_suspends_service_providers_for_director(self):
        tmp = tempfile.mkdtemp(prefix="calyx_pm_test_")
        pm = PluginManager(overlay=_DummyOverlay(), plugins_dir=tmp)
        pm._registry["calyx.streamelements"] = {
            "id": "calyx.streamelements",
            "enabled": True,
            "instance": MagicMock(),
            "manifest": {"permissions": ["service_provider"]},
            "builtin": False,
            "path": tmp,
        }
        pm._enabled_state["calyx.streamelements"] = True
        with patch.object(pm, "unload_plugin") as mock_un, patch.object(pm, "load_plugin") as mock_ld:
            pm.apply_role_profile("director")
            mock_un.assert_called_once_with("calyx.streamelements")
            self.assertIn("calyx.streamelements", pm._role_suspended_plugins)
            pm._registry["calyx.streamelements"]["instance"] = None
            pm.apply_role_profile("streamer")
            mock_ld.assert_called_once_with("calyx.streamelements")
            self.assertNotIn("calyx.streamelements", pm._role_suspended_plugins)

    def test_plugin_manager_shutdown_flushes_widget_destroyed_safely(self):
        from PyQt6.QtWidgets import QWidget
        tmp = tempfile.mkdtemp(prefix="calyx_pm_shut_")
        ov = _DummyOverlay()
        pm = PluginManager(overlay=ov, plugins_dir=tmp)
        w = QWidget()
        cb = lambda: None
        pm.services_changed.connect(cb)
        w.destroyed.connect(lambda: pm.services_changed.disconnect(cb) if hasattr(pm, "services_changed") else None)
        pm._registry["test.plug"] = {
            "id": "test.plug",
            "enabled": True,
            "instance": MagicMock(),
            "widget": w,
            "manifest": {"permissions": []},
            "builtin": False,
            "path": tmp,
        }
        w.deleteLater()
        pm.shutdown()

    def test_plugin_category_defaults_and_role_gatekeeping(self):
        from plugin_engine import is_plugin_allowed_for_role, sanitize_plugin_category, validate_manifest
        self.assertEqual(sanitize_plugin_category(None), "PLUGINS")
        self.assertEqual(sanitize_plugin_category(""), "PLUGINS")
        self.assertEqual(sanitize_plugin_category("SYSTEM & SETTINGS"), "PLUGINS")
        self.assertEqual(sanitize_plugin_category("STREAM TOOLS"), "STREAM TOOLS")

        m = {"id": "dev.dir_only", "name": "Dir Only", "version": "1.0.0", "author": "Dev", "category": "SYSTEM & SETTINGS", "allowed_roles": ["director"]}
        ok, _ = validate_manifest(m)
        self.assertTrue(ok)
        self.assertEqual(m["category"], "PLUGINS")
        self.assertFalse(is_plugin_allowed_for_role(m, "streamer"))
        self.assertTrue(is_plugin_allowed_for_role(m, "director"))
        self.assertTrue(is_plugin_allowed_for_role(m, "hybrid"))

    def test_plugin_hotkey_conflict_and_unregister(self):
        from input_manager import InputManager
        mgr = InputManager()
        # Use a core action binding to guarantee an active conflict
        mgr.set_binding("primary_overlay", "keyboard", "ctrl+shift+f9")
        try:
            ok, conflict = mgr.register_dynamic_action(
                "plugin.test_hk.trigger",
                "Trigger Plugin",
                default_key="ctrl+shift+f9",
                callback=lambda: None,
            )
            self.assertFalse(ok)
            self.assertIsNotNone(conflict)
            self.assertEqual(conflict.get("id"), "primary_overlay")
            self.assertEqual(mgr.bindings["plugin.test_hk.trigger"]["binding"], "")
            self.assertFalse(mgr.bindings["plugin.test_hk.trigger"]["enabled"])

            mgr.unregister_dynamic_actions_by_prefix("plugin.test_hk.")
            ids = [a["id"] for a in mgr.get_action_definitions()]
            self.assertNotIn("plugin.test_hk.trigger", ids)
        finally:
            mgr.unregister_dynamic_actions_by_prefix("plugin.test_hk.")
            mgr.shutdown()

    def test_plugin_help_and_tooltips_lifecycle(self):
        import context_help
        from PyQt6.QtWidgets import QApplication, QWidget, QPushButton

        app = QApplication.instance() or QApplication([])
        plugin_id = "test_help_plugin"
        btn = QPushButton("Test")
        btn.setObjectName("btn_plugin_action")
        root = QWidget()
        btn.setParent(root)

        try:
            context_help.register_plugin_help(
                plugin_id,
                help_data={"plugin_help_key": {"title": "Plugin Help", "body": "Helps!"}},
                tooltips_data={"btn_plugin_action": "Plugin Tooltip"},
            )
            db = context_help.load_context_help_db()
            self.assertIn("plugin_help_key", db)
            self.assertEqual(db["plugin_help_key"], ("Plugin Help", "Helps!"))

            context_help.apply_plugin_tooltips(plugin_id, root)
            self.assertEqual(btn.toolTip(), "Plugin Tooltip")

            context_help.unregister_plugin_help(plugin_id)
            db_after = context_help.load_context_help_db()
            self.assertNotIn("plugin_help_key", db_after)
        finally:
            context_help.unregister_plugin_help(plugin_id)
            root.deleteLater()

    def test_tooltip_theme_follows_preference_no_white_on_white(self):
        import theme_manager
        from PyQt6.QtWidgets import QApplication, QToolTip, QWidget
        from PyQt6.QtGui import QPalette

        app = QApplication.instance() or QApplication([])
        w = QWidget()
        try:
            theme_manager.apply_theme_to_window(w, "dark")
            self.assertIn("#18181b", app.styleSheet())
            self.assertIn("#efeff1", app.styleSheet())
            self.assertEqual(QToolTip.palette().color(QPalette.ColorRole.ToolTipBase).name(), "#18181b")
            self.assertEqual(QToolTip.palette().color(QPalette.ColorRole.ToolTipText).name(), "#efeff1")

            theme_manager.apply_theme_to_window(w, "light")
            self.assertIn("#f4f4f5", app.styleSheet())
            self.assertIn("#18181b", app.styleSheet())
            self.assertEqual(QToolTip.palette().color(QPalette.ColorRole.ToolTipBase).name(), "#ffffff")
            self.assertEqual(QToolTip.palette().color(QPalette.ColorRole.ToolTipText).name(), "#18181b")
        finally:
            w.deleteLater()

    def test_director_dispatch_peer_chat_resolves_main_win_overlay(self):
        import types
        from director_tab import DirectorTab

        events = []

        class _DummyPM:
            def dispatch_event(self, evt, payload):
                events.append((evt, payload))

        class _DummyOv:
            plugin_manager = _DummyPM()

        class _DummyMW:
            overlay = _DummyOv()

        dt = types.SimpleNamespace(main_win=_DummyMW())
        DirectorTab._dispatch_peer_chat_to_plugin(dt, "purplen3rd", "hello!")
        self.assertEqual(events, [("peer_chat_received", {"sender": "purplen3rd", "packet": "hello!"})])

    def test_wheel_scroll_guard_blocks_unfocused_combo_and_slider(self):
        import importlib.util
        from PyQt6.QtWidgets import QApplication, QComboBox, QSlider, QScrollArea, QWidget, QVBoxLayout
        from PyQt6.QtGui import QWheelEvent
        from PyQt6.QtCore import Qt, QPoint, QPointF

        spec = importlib.util.spec_from_file_location("calyx_main", os.path.join(os.path.dirname(__file__), "main.py"))
        calyx_main = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(calyx_main)
        WheelScrollGuard = calyx_main.WheelScrollGuard

        app = QApplication.instance() or QApplication([])
        guard = WheelScrollGuard()
        app.installEventFilter(guard)

        scroll = QScrollArea()
        container = QWidget()
        lay = QVBoxLayout(container)
        combo = QComboBox()
        combo.addItems(["Opt A", "Opt B", "Opt C"])
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(50)
        lay.addWidget(combo)
        lay.addWidget(slider)
        scroll.setWidget(container)
        try:
            combo.clearFocus()
            slider.clearFocus()
            ev_combo = QWheelEvent(
                QPointF(5, 5),
                QPointF(5, 5),
                QPoint(0, -120),
                QPoint(0, -120),
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
                Qt.ScrollPhase.NoScrollPhase,
                False,
            )
            QApplication.sendEvent(combo, ev_combo)
            self.assertEqual(combo.currentIndex(), 0)

            ev_slider = QWheelEvent(
                QPointF(5, 5),
                QPointF(5, 5),
                QPoint(0, -120),
                QPoint(0, -120),
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
                Qt.ScrollPhase.NoScrollPhase,
                False,
            )
            QApplication.sendEvent(slider, ev_slider)
            self.assertEqual(slider.value(), 50)
        finally:
            app.removeEventFilter(guard)
            scroll.deleteLater()

    def test_director_audio_mute_pool_does_not_hide_view_named_sources(self):
        from PyQt6.QtWidgets import QApplication
        from director_panel import DirectorPanelWindow

        app = QApplication.instance() or QApplication([])
        panel = DirectorPanelWindow()
        panel.slobs_client = None
        try:
            scenes = [{"name": "In-Game", "id": "sc_game", "show_view_toggles": True}]
            audio = [
                {"name": "Everyone (b3)", "id": "a1", "muted": False},
                {"name": "Microphone (b1)", "id": "a2", "muted": False},
                {"name": "Discord Audio (B2)", "id": "a3", "muted": False},
                {"name": "SandMan View", "id": "a4", "muted": False},
                {"name": "Legal-View", "id": "a5", "muted": False},
            ]
            panel.load_configuration(scenes=scenes, audio=audio, faders=[])
            panel._apply_scene_scoping("In-Game", "sc_game")
            visible_audio = [b.audio_name for b in panel.audio_buttons if not b.isHidden()]
            self.assertEqual(
                visible_audio,
                ["Everyone (b3)", "Microphone (b1)", "Discord Audio (B2)", "SandMan View", "Legal-View"],
            )
        finally:
            panel.deleteLater()

    def test_director_volume_adjusted_signal_emits_without_crash(self):
        from PyQt6.QtWidgets import QApplication
        from director_panel import DirectorPanelWindow

        app = QApplication.instance() or QApplication([])
        panel = DirectorPanelWindow()
        emitted = []
        panel.volume_adjusted.connect(lambda fid, name, val: emitted.append((fid, name, val)))
        try:
            panel._on_volume_adjusted(0, "Discord Audio (B2)", 75)
            self.assertEqual(emitted, [(0, "Discord Audio (B2)", 75)])
        finally:
            panel.deleteLater()

    def test_director_volume_sync_does_not_flicker_view_toggles(self):
        from PyQt6.QtWidgets import QApplication
        from director_panel import DirectorPanelWindow

        app = QApplication.instance() or QApplication([])
        panel = DirectorPanelWindow()
        panel.slobs_client = None
        try:
            scenes = [
                {"name": "Stream Sta", "id": "s0"},
                {"name": "In-Game", "id": "s1", "show_view_toggles": True},
                {"name": "BRB", "id": "s2"},
            ]
            faders = [{"name": "Discord Audio (B2)", "id": "f1", "volume": 50}]
            panel.load_configuration(scenes=scenes, audio=[], faders=faders)
            panel._on_slobs_scene_switched("s1", "In-Game")
            old_btns = dict(panel.view_toggle_buttons)
            self.assertTrue(bool(old_btns))

            # Volume-only update should not clear or recreate view toggle buttons
            panel.volume_faders[0]._last_interaction = 0.0
            faders2 = [{"name": "Discord Audio (B2)", "id": "f1", "volume": 80}]
            panel.load_configuration(scenes=scenes, audio=[], faders=faders2)
            self.assertEqual(panel.view_toggle_buttons, old_btns)
            self.assertEqual(panel.volume_faders[0].slider.value(), 80)
        finally:
            panel.deleteLater()

    def test_director_close_button_always_far_right_and_audio_diag_resizable(self):
        from PyQt6.QtWidgets import QApplication
        from director_panel import DirectorPanelWindow
        from audio_diagnostics import AudioDiagnosticsDialog

        app = QApplication.instance() or QApplication([])
        panel = DirectorPanelWindow()
        panel.slobs_client = None
        diag = AudioDiagnosticsDialog()
        try:
            # Director close button must stay the last widget in _top_bar_layout across orientation flips
            panel.toggle_orientation()
            last_vert = panel._top_bar_layout.itemAt(panel._top_bar_layout.count() - 1).widget()
            self.assertIs(last_vert, panel.btn_close)

            panel.toggle_orientation()
            last_horiz = panel._top_bar_layout.itemAt(panel._top_bar_layout.count() - 1).widget()
            self.assertIs(last_horiz, panel.btn_close)

            # Audio diagnostics dialog must be resizable with size grip and fit within available screen height
            self.assertTrue(diag.isSizeGripEnabled())
            self.assertLessEqual(diag.minimumHeight(), 420)
            avail = QApplication.primaryScreen().availableGeometry()
            self.assertLessEqual(diag.height(), avail.height())
        finally:
            panel.deleteLater()
            diag.deleteLater()

    def test_director_view_toggles_mutual_exclusion_and_hide(self):
        from PyQt6.QtWidgets import QApplication
        from director_panel import DirectorPanelWindow

        app = QApplication.instance() or QApplication([])
        panel = DirectorPanelWindow()
        panel.slobs_client = None
        sent = []

        class _DummyWebRTC:
            def isRunning(self):
                return True
            def send_command(self, action, target="", value=None):
                sent.append((action, target, value))

        panel.client_webrtc = _DummyWebRTC()
        try:
            scenes = [{"name": "In-Game", "id": "s1", "show_view_toggles": True}]
            panel.load_configuration(scenes=scenes, audio=[], faders=[])
            panel._on_slobs_scene_switched("s1", "In-Game")

            btn_legal = panel.view_toggle_buttons["Legal-View"]
            btn_sand = panel.view_toggle_buttons["SandMan View"]

            # 1. Show Legal-View
            btn_legal._on_click()
            self.assertTrue(btn_legal.is_visible)
            self.assertIn(("SET_VISIBILITY", "Legal-View", True), sent)

            # 2. Show SandMan View -> must automatically hide Legal-View
            sent.clear()
            btn_sand._on_click()
            self.assertTrue(btn_sand.is_visible)
            self.assertFalse(btn_legal.is_visible)
            self.assertIn(("SET_VISIBILITY", "Legal-View", False), sent)
            self.assertIn(("SET_VISIBILITY", "SandMan View", True), sent)

            # 3. Click SandMan View again -> must hide SandMan View
            sent.clear()
            btn_sand._on_click()
            self.assertFalse(btn_sand.is_visible)
            self.assertIn(("SET_VISIBILITY", "SandMan View", False), sent)
        finally:
            panel.deleteLater()

    def test_director_host_fires_configured_hotkey_for_view_visibility(self):
        import types
        from unittest.mock import patch
        from director_tab import DirectorTab
        from director_panel import DirectorPanelWindow

        dt = types.SimpleNamespace(
            scenes=[
                {
                    "name": "In-Game",
                    "hotkeys": [
                        {"name": "SandMan View", "hotkey": "Ctrl+Num8", "source": "SandMan View"},
                    ],
                }
            ]
        )
        fired = []
        with patch.object(DirectorPanelWindow, "_fire_hotkey", side_effect=lambda hk, src="": fired.append((hk, src))):
            DirectorTab._fire_scene_hotkey_for_target(dt, "SandMan View")
            DirectorTab._fire_scene_hotkey_for_target(dt, "Legal-View")
        self.assertEqual(fired, [("Ctrl+Num8", "SandMan View"), ("Ctrl+Num7", "Legal-View")])

    def test_collapsed_nav_verbage_matches_sidebar_and_cycler_scrollable(self):
        from PyQt6.QtWidgets import QApplication, QScrollArea
        from settings_ui import SettingsWindow

        app = QApplication.instance() or QApplication([])
        ov = _DummyOverlay()
        ov.role_profile = "streamer"
        ov.cycler_engine = None
        ov.auto_clip_engine = None
        ov.soundboard_engine = None
        with patch("streamlabs_client.get_streamlabs_client") as mock_get_slobs:
            sl = MagicMock()
            sl.is_connected.return_value = False
            mock_get_slobs.return_value = sl
            win = SettingsWindow(ov)
            try:
                texts = [win.combo_collapsed_nav.itemText(i) for i in range(win.combo_collapsed_nav.count())]
                self.assertIn("   🚀  Launchpad", texts)
                self.assertIn("   🏠  Main", texts)
                self.assertIn("   🎧  Audio & Routing", texts)
                self.assertIn("   🎙️  Auto-Clip/Markers", texts)
                self.assertNotIn("   🎙️  Auto-Clip & Stream Markers", texts)

                self.assertIsInstance(win.tab_cycler._scroll_area, QScrollArea)
                self.assertGreaterEqual(win.tab_cycler.list_items.minimumHeight(), 100)
            finally:
                if hasattr(win, "plugin_manager") and win.plugin_manager:
                    win.plugin_manager.shutdown()
                if hasattr(win, "tab_director") and win.tab_director and hasattr(win.tab_director, "shutdown"):
                    win.tab_director.shutdown()
                win.deleteLater()

    def test_setup_wizard_twitch_link_falls_back_when_empty_and_starts_worker(self):
        ov = _DummyOverlay()
        ov.setup_wizard_completed = False
        ov.twitch_token = ""
        ov.twitch_client_id = ""
        ov.twitch_redirect_uri = ""
        sw = _DummySettingsWin(ov)
        wiz = SetupWizardDialog(sw)
        try:
            with patch("settings_ui.TwitchAuthWorker") as mock_worker_cls:
                mock_worker = MagicMock()
                mock_worker_cls.return_value = mock_worker
                wiz._on_wiz_twitch_clicked(for_mod=False)
                mock_worker_cls.assert_called_once_with(
                    "09inz20qnc8wbc7qemz9jl6kqf8iad",
                    17563,
                    "http://localhost:17563",
                )
                mock_worker.token_received.connect.assert_called_once()
                mock_worker.auth_error.connect.assert_called_once()
                mock_worker.start.assert_called_once()
        finally:
            wiz.deleteLater()

    def test_setup_wizard_plugin_worker_persists_on_overlay(self):
        from PyQt6.QtWidgets import QCheckBox
        ov = _DummyOverlay()
        ov.setup_wizard_completed = False
        ov.plugin_manager = MagicMock()
        ov.plugin_manager._registry = {}
        ov.plugin_manager.install_calyxplugin.return_value = (True, "Installed")
        sw = _DummySettingsWin(ov)
        wiz = SetupWizardDialog(sw)
        wiz._plugin_checks = {"calyx.test_plug": QCheckBox("Test")}
        wiz._plugin_checks["calyx.test_plug"].setChecked(True)
        try:
            with patch("setup_wizard._WizardCorePluginWorker") as mock_w_cls:
                mock_w = MagicMock()
                mock_w_cls.return_value = mock_w
                wiz._on_finish()
                self.assertIn(mock_w, getattr(ov, "_wizard_plugin_workers", []))
                mock_w.start.assert_called_once()
                # Verify finished_one callback invokes pm.install_calyxplugin
                cb = mock_w.finished_one.connect.call_args[0][0]
                cb("calyx.test_plug", True, "C:/tmp/calyx.test_plug.calyxplugin")
                ov.plugin_manager.install_calyxplugin.assert_called_once_with("C:/tmp/calyx.test_plug.calyxplugin")
        finally:
            wiz.deleteLater()

    def test_launchpad_prompts_or_auto_opens_broadcast_app_and_waits_until_ready(self):
        from PyQt6.QtWidgets import QApplication, QMessageBox
        from stream_launch_tab import StreamLaunchTab

        app = QApplication.instance() or QApplication([])
        ov = _DummyOverlay()
        ov.auto_launch_broadcast_app = False
        ov.chronos_engine = None
        ov.cycler_engine = None
        ov.soundboard_engine = None
        ov.auto_clip_engine = None
        ov.moments_logger = None

        with patch("stream_launch_tab.get_streamlabs_client") as mock_get_slobs:
            sl = MagicMock()
            sl.is_connected.return_value = False
            mock_get_slobs.return_value = sl

            sw = _DummySettingsWin(ov)
            tab = StreamLaunchTab(sw)
            try:
                # 1. Prompt mode: user declines -> launch must NOT proceed
                with patch.object(tab, "_find_broadcast_app_executable", return_value="C:/SLOBS/Streamlabs Desktop.exe"), \
                     patch.object(tab, "_is_broadcast_process_running", return_value=False), \
                     patch("stream_launch_tab.QMessageBox.question", return_value=QMessageBox.StandardButton.No) as mock_q, \
                     patch.object(tab, "_execute_launch_sequence") as mock_exec:
                    tab._on_master_launch_clicked()
                    mock_q.assert_called_once()
                    mock_exec.assert_not_called()

                # 2. Auto-launch mode: opens app without prompting and waits until scenes ready
                ov.auto_launch_broadcast_app = True
                with patch.object(tab, "_find_broadcast_app_executable", return_value="C:/SLOBS/Streamlabs Desktop.exe"), \
                     patch.object(tab, "_is_broadcast_process_running", return_value=False), \
                     patch("subprocess.Popen") as mock_popen, \
                     patch("stream_launch_tab.QMessageBox.question") as mock_q2, \
                     patch.object(tab, "_execute_launch_sequence") as mock_exec:
                    tab._on_master_launch_clicked()
                    mock_q2.assert_not_called()
                    mock_popen.assert_called_once()
                    mock_exec.assert_not_called()  # Still waiting!

                    # Simulate SLOBS becoming connected & returning scenes
                    sl.is_connected.return_value = True
                    sl.fetch_scenes.return_value = [{"name": "In-Game"}]
                    tab._poll_broadcast_app_ready()
                    mock_exec.assert_called_once()
            finally:
                if hasattr(tab, "_wait_broadcast_timer") and tab._wait_broadcast_timer:
                    tab._wait_broadcast_timer.stop()
                tab.deleteLater()

    def test_autoclip_restarts_capture_on_scene_resume_and_stall(self):
        import time as _time
        from auto_clip_engine import AutoClipEngine

        with patch("auto_clip_engine.get_streamlabs_client", return_value=None):
            eng = AutoClipEngine()
        try:
            eng.enabled = True
            eng.streamer_mode = True
            eng.active_scenes = ["In-Game", "Banter"]
            eng.slobs_client = MagicMock()
            eng.slobs_client.is_connected.return_value = True
            eng.slobs_client.get_streaming_status.return_value = "live"
            eng.slobs_client.get_recording_status.return_value = "offline"

            # 1. Switch to non-active scene -> paused
            eng._on_scene_switched("sc_start", "Stream Starting")
            self.assertTrue(eng._scene_paused)

            # 2. Switch back to In-Game -> must restart audio capture even if audio_source exists
            eng.audio_source = MagicMock()
            with patch.object(eng, "restart_audio_capture") as mock_restart:
                eng._on_scene_switched("sc_game", "In-Game Layout")
                self.assertFalse(eng._scene_paused)
                mock_restart.assert_called_once()

            # 3. Simulate 0-byte stall for >5s while active -> must auto-restart
            eng.audio_io = MagicMock()
            eng.audio_io.readAll.return_value.data.return_value = b""
            eng._last_audio_bytes_ts = _time.time() - 10.0
            eng._last_capture_restart_ts = 0.0
            with patch.object(eng, "restart_audio_capture") as mock_restart2:
                eng._process_audio_samples()
                mock_restart2.assert_called_once()
        finally:
            eng.stop_audio_capture()
            eng.deleteLater()


class TestSetupWizardRoutes(unittest.TestCase):
    def test_route_a_streamer_6_steps(self):
        ov = _DummyOverlay()
        ov.setup_wizard_completed = False
        sw = _DummySettingsWin(ov)
        wiz = SetupWizardDialog(sw)
        wiz.rad_streamer.setChecked(True)
        wiz._show_route_step(0)
        self.assertEqual(wiz.lbl_step_badge.text(), "STEP 1 OF 6")
        for _ in range(5):
            wiz._go_next()
        self.assertEqual(wiz.lbl_step_badge.text(), "STEP 6 OF 6")
        wiz._go_next()
        self.assertTrue(ov.setup_wizard_completed)
        self.assertEqual(ov.role_profile, "streamer")
        self.assertEqual(sw.last_view_idx, 11)

    def test_route_b_creator_5_steps(self):
        ov = _DummyOverlay()
        ov.setup_wizard_completed = False
        sw = _DummySettingsWin(ov)
        wiz = SetupWizardDialog(sw)
        wiz.rad_creator.setChecked(True)
        wiz._show_route_step(0)
        self.assertEqual(wiz.lbl_step_badge.text(), "STEP 1 OF 5")
        for _ in range(4):
            wiz._go_next()
        self.assertEqual(wiz.lbl_step_badge.text(), "STEP 5 OF 5")
        wiz._go_next()
        self.assertEqual(ov.role_profile, "content_creator")
        self.assertEqual(sw.last_view_idx, 10)

    def test_route_c_director_chat_mod_4_steps(self):
        ov = _DummyOverlay()
        ov.setup_wizard_completed = False
        sw = _DummySettingsWin(ov)
        wiz = SetupWizardDialog(sw)
        wiz.rad_director.setChecked(True)
        wiz.rad_sub_mod.setChecked(True)
        wiz._show_route_step(0)
        self.assertEqual(wiz.lbl_step_badge.text(), "STEP 1 OF 4")
        wiz.txt_dir_mod_target.setText("@friendly_streamer")
        for _ in range(3):
            wiz._go_next()
        self.assertEqual(wiz.lbl_step_badge.text(), "STEP 4 OF 4")
        wiz._go_next()
        self.assertEqual(ov.role_profile, "director")
        self.assertEqual(ov.director_subrole, "chat_mod")
        self.assertEqual(ov.twitch_channel, "friendly_streamer")
        self.assertEqual(sw.last_view_idx, 3)


class TestAutoClipAndVaultFeatures(unittest.TestCase):
    def test_wheel_scroll_guard_blocks_focused_combo_when_popup_closed(self):
        from PyQt6.QtWidgets import QScrollArea, QWidget, QVBoxLayout, QComboBox
        from PyQt6.QtGui import QWheelEvent
        from PyQt6.QtCore import QPointF, Qt
        from main import WheelScrollGuard

        sa = QScrollArea()
        container = QWidget()
        lay = QVBoxLayout(container)
        combo = QComboBox()
        combo.addItems(["Mic A", "Mic B", "Mic C"])
        combo.setCurrentIndex(0)
        lay.addWidget(combo)
        sa.setWidget(container)
        sa.show()
        combo.setFocus()

        guard = WheelScrollGuard(sa)
        ev = QWheelEvent(
            QPointF(10, 10),
            QPointF(10, 10),
            QPointF(0, 0).toPoint(),
            QPointF(0, -120).toPoint(),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        blocked = guard.eventFilter(combo, ev)
        self.assertTrue(blocked)
        self.assertEqual(combo.currentIndex(), 0)
        sa.close()
        sa.deleteLater()

    def test_autoclip_broadcast_active_gate(self):
        from auto_clip_engine import AutoClipEngine

        with patch("auto_clip_engine.get_streamlabs_client", return_value=None):
            eng = AutoClipEngine()
        try:
            eng.enabled = True
            eng.streamer_mode = True
            self.assertFalse(eng.is_broadcast_active())

            sc = MagicMock()
            sc.is_connected.return_value = False
            sc.get_streaming_status.return_value = "live"
            sc.get_recording_status.return_value = "offline"
            eng.slobs_client = sc
            self.assertFalse(eng.is_broadcast_active())

            sc.is_connected.return_value = True
            sc.get_streaming_status.return_value = "offline"
            sc.get_recording_status.return_value = "offline"
            self.assertFalse(eng.is_broadcast_active())

            eng.start_audio_capture()
            self.assertIsNone(eng.audio_source)

            sc.get_streaming_status.return_value = "live"
            self.assertTrue(eng.is_broadcast_active())

            sc.get_streaming_status.return_value = "offline"
            sc.get_recording_status.return_value = "recording"
            self.assertTrue(eng.is_broadcast_active())
        finally:
            eng.stop_audio_capture()
            eng.deleteLater()

    def test_per_session_log_subfolders(self):
        import tempfile
        import shutil
        from auto_clip_engine import AutoClipEngine
        from moments_logger import MomentsLogger

        tmp = tempfile.mkdtemp(prefix="calyx_sess_logs_")
        try:
            with patch("auto_clip_engine.get_streamlabs_client", return_value=None):
                eng = AutoClipEngine()
            eng.logs_dir = os.path.join(tmp, "clip_logs")
            eng._last_session_rotate_ts = 0.0
            eng.start_new_session_log("stream")
            self.assertIn(os.path.join("clip_logs", "session_"), eng.log_file_path)
            self.assertTrue(os.path.isdir(os.path.dirname(eng.log_file_path)))
            eng._log_clip_to_file("test clip marker")
            self.assertTrue(os.path.isfile(eng.log_file_path))
            eng.deleteLater()

            ml = MomentsLogger(tmp)
            ml.reset_session()
            self.assertIn(os.path.join("moments_logs", "session_"), ml.txt_path)
            self.assertTrue(os.path.isdir(os.path.dirname(ml.txt_path)))
            self.assertIn(os.path.join("moments_logs", "session_"), ml.json_path)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_clip_vault_dir_sync_across_tabs(self):
        from PyQt6.QtWidgets import QLineEdit
        from main import RedBorderOverlay

        ov = RedBorderOverlay.__new__(RedBorderOverlay)
        ov.clip_vault_dir = ""
        ov.auto_clip_engine = MagicMock()
        ov.settings_window = MagicMock()
        ov.settings_window.tab_system = MagicMock()
        ov.settings_window.tab_system.txt_clip_vault_dir = QLineEdit()
        ov.settings_window.tab_autoclip = MagicMock()
        ov.settings_window.tab_autoclip.txt_replay_dir = QLineEdit()
        ov.settings_window.tab_autoclip.chk_auto_rename.isChecked.return_value = True
        ov.settings_window.tab_autoclip.clip_vault = MagicMock()

        RedBorderOverlay.set_clip_vault_dir(ov, "D:/Clips/Vault", save=False)
        self.assertEqual(ov.clip_vault_dir, "D:/Clips/Vault")
        self.assertEqual(ov.auto_clip_engine.replay_dir, "D:/Clips/Vault")
        self.assertEqual(ov.settings_window.tab_system.txt_clip_vault_dir.text(), "D:/Clips/Vault")
        self.assertEqual(ov.settings_window.tab_autoclip.txt_replay_dir.text(), "D:/Clips/Vault")
        ov.settings_window.tab_autoclip.clip_vault.set_replay_dir.assert_called_with("D:/Clips/Vault", True)

    def test_launchpad_auto_starts_chronos_and_cycler_without_grace_reset(self):
        from stream_launch_tab import StreamLaunchTab

        ov = _DummyOverlay()
        ov.chronos_engine = MagicMock()
        ov.cycler_engine = MagicMock()
        ov.launch_start_chrono = True
        ov.launch_start_trivia = True
        ov.soundboard_engine = None

        sl = MagicMock()
        sl.is_connected.return_value = True
        sl.get_streaming_status.return_value = "offline"
        sl.fetch_scenes.return_value = [{"name": "In-Game"}]

        with patch("stream_launch_tab.get_streamlabs_client", return_value=sl):
            sw = _DummySettingsWin(ov)
            tab = StreamLaunchTab(sw)
            try:
                tab.chk_launch_chrono.setChecked(True)
                tab.chk_launch_trivia.setChecked(True)

                # 1. Execute launch while SLOBS is still offline (connecting)
                tab._execute_launch_sequence()
                ov.chronos_engine.start.assert_called_once()
                ov.cycler_engine.start.assert_called_once()
                self.assertTrue(tab._is_live)

                # 2. Telemetry / offline event during launch grace period must NOT stop timers
                tab.refresh_telemetry()
                tab._on_slobs_streaming_status("offline")
                self.assertTrue(tab._is_live)
                ov.chronos_engine.stop.assert_not_called()
                ov.cycler_engine.stop.assert_not_called()

                # 3. External live transition from standby must also start Chronos & Cycler
                tab.reset_to_standby(stop_timers=True)
                ov.chronos_engine.start.reset_mock()
                ov.cycler_engine.start.reset_mock()
                tab._on_slobs_streaming_status("live")
                self.assertTrue(tab._is_live)
                ov.chronos_engine.start.assert_called_once()
                ov.cycler_engine.start.assert_called_once()
            finally:
                tab.deleteLater()

    def test_wheel_scroll_guard_blocks_unfocused_spinbox_and_dial(self):
        from PyQt6.QtWidgets import QApplication, QScrollArea, QWidget, QVBoxLayout, QSpinBox, QDoubleSpinBox, QDial
        from PyQt6.QtGui import QWheelEvent
        from PyQt6.QtCore import QPointF, Qt
        from main import WheelScrollGuard

        sa = QScrollArea()
        container = QWidget()
        lay = QVBoxLayout(container)
        spin = QSpinBox()
        spin.setValue(10)
        dspin = QDoubleSpinBox()
        dspin.setValue(2.5)
        dial = QDial()
        dial.setValue(30)
        other = QWidget()
        lay.addWidget(spin)
        lay.addWidget(dspin)
        lay.addWidget(dial)
        lay.addWidget(other)
        sa.setWidget(container)
        sa.show()
        other.setFocus()

        guard = WheelScrollGuard(sa)

        def _make_wheel():
            return QWheelEvent(
                QPointF(10, 10),
                QPointF(10, 10),
                QPointF(0, 0).toPoint(),
                QPointF(0, -120).toPoint(),
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
                Qt.ScrollPhase.NoScrollPhase,
                False,
            )

        self.assertTrue(guard.eventFilter(spin, _make_wheel()))
        self.assertTrue(guard.eventFilter(spin.lineEdit(), _make_wheel()))
        self.assertTrue(guard.eventFilter(dspin, _make_wheel()))
        self.assertTrue(guard.eventFilter(dial, _make_wheel()))

        sa.activateWindow()
        QApplication.processEvents()
        spin.setFocus()
        QApplication.processEvents()
        self.assertFalse(guard.eventFilter(spin, _make_wheel()))

        from PyQt6.QtGui import QWindow
        win = QWindow()
        self.assertFalse(guard.eventFilter(win, _make_wheel()))
        win.destroy()

        sa.close()
        sa.deleteLater()

    def test_ifttt_scene_dropdown_and_deorbit_replay_stop_and_close_slobs(self):
        from stream_launch_tab import IFTTTRulesDialog, StreamLaunchTab
        from deorbit_engine import IFTTTRuleEngine, DeOrbitSequenceEngine

        sl = MagicMock()
        sl.is_connected.return_value = True
        sl.fetch_scenes.return_value = [{"name": "In-Game"}, {"name": "Stream Ending"}]
        sl._call_rpc.return_value = {"replayBufferStatus": "running"}

        ifttt = IFTTTRuleEngine(overlay=None, slobs_client=sl)
        dlg = IFTTTRulesDialog(ifttt)
        try:
            idx_act = dlg.combo_action.findData("switch_scene")
            dlg.combo_action.setCurrentIndex(idx_act)
            self.assertTrue(dlg.combo_action_scene.isVisibleTo(dlg) or not dlg.combo_action_scene.isHidden())
            self.assertEqual(dlg.combo_action_scene.count(), 2)
            dlg.combo_action_scene.setCurrentIndex(1)
            dlg._add_rule()
            rules = dlg.get_rules()
            self.assertEqual(len(rules), 1)
            self.assertEqual(rules[0]["action_param"], "Stream Ending")
        finally:
            dlg.deleteLater()

        ov = _DummyOverlay()
        ov.cycler_engine = None
        ov.deorbit_engine = DeOrbitSequenceEngine(overlay=ov, slobs_client=sl, ifttt_engine=ifttt)
        ov.deorbit_engine.close_slobs_on_finish = True
        sw = _DummySettingsWin(ov)
        tab = StreamLaunchTab(sw)
        try:
            self.assertTrue(tab.chk_deorbit_close_slobs.isChecked())
            ov.deorbit_engine.start_deorbit()
            sl.stop_replay_buffer_if_active.assert_called_once()
            ov.deorbit_engine._timer.stop()

            with patch("deorbit_engine.QTimer.singleShot") as mock_single:
                sl.stop_recording_if_active.return_value = False
                ov.deorbit_engine._complete_deorbit()
                mock_single.assert_called_once_with(1500, sl.shutdown_broadcast_app)

            with patch("deorbit_engine.QTimer.singleShot") as mock_single:
                sl.stop_recording_if_active.return_value = True
                ov.deorbit_engine._complete_deorbit()
                self.assertEqual(mock_single.call_args[0][0], 800)
                finish_cb = mock_single.call_args[0][1]
                mock_single.reset_mock()
                finish_cb()
                mock_single.assert_called_once_with(1500, sl.shutdown_broadcast_app)
        finally:
            tab.deleteLater()

    def test_plugin_launchpad_checkbox_and_launch_abort(self):
        import tempfile
        import shutil
        from PyQt6.QtWidgets import QMessageBox
        from plugin_engine import PluginManager, CalyxAPI
        from stream_launch_tab import StreamLaunchTab

        tmp = tempfile.mkdtemp(prefix="calyx_pm_launch_")
        try:
            ov = _DummyOverlay()
            ov.chronos_engine = MagicMock()
            ov.cycler_engine = MagicMock()
            ov.soundboard_engine = None
            ov.launch_plugin_actions = {}

            pm = PluginManager(overlay=ov, plugins_dir=tmp)
            ov.plugin_manager = pm
            pm._registry["calyx.vtuber_studio"] = {
                "manifest": {"id": "calyx.vtuber_studio", "name": "VTuber Studio", "permissions": []},
                "builtin": False,
                "path": "",
                "enabled": True,
                "instance": None,
                "api": None,
                "widget": None,
            }
            api = CalyxAPI("calyx.vtuber_studio", pm._registry["calyx.vtuber_studio"]["manifest"], ov, pm, os.path.join(tmp, "data"))

            sl = MagicMock()
            sl.is_connected.return_value = True
            sl.get_streaming_status.return_value = "offline"
            sl.fetch_scenes.return_value = []

            with patch("stream_launch_tab.get_streamlabs_client", return_value=sl):
                sw = _DummySettingsWin(ov)
                tab = StreamLaunchTab(sw)
                try:
                    called = []
                    api.register_launch_action(
                        "activate_vtuber",
                        "🎭 Activate VTuber Studio",
                        lambda: called.append(True),
                        tooltip="Start VTuber on launch",
                        default_enabled=True,
                    )
                    key = "calyx.vtuber_studio:activate_vtuber"
                    self.assertIn(key, tab._plugin_launch_checks)
                    self.assertTrue(tab._plugin_launch_checks[key].isChecked())

                    # 1. Checked plugin launch action runs on Go for Launch
                    tab._execute_launch_sequence()
                    self.assertEqual(called, [True])
                    self.assertTrue(tab._is_live)
                    tab.reset_to_standby(stop_timers=True)

                    # 2. Plugin returning (False, reason) aborts launch before toggleStreaming
                    sl._call_rpc.reset_mock()
                    api.register_launch_action(
                        "activate_vtuber",
                        "🎭 Activate VTuber Studio",
                        lambda: (False, "VRM model missing"),
                    )
                    with patch.object(QMessageBox, "warning") as mock_warn:
                        tab._execute_launch_sequence()
                        mock_warn.assert_called_once()
                    self.assertFalse(tab._is_live)
                    sl._call_rpc.assert_not_called()

                    # 3. Calyx core toggleStreaming error aborts launch
                    api.register_launch_action(
                        "activate_vtuber",
                        "🎭 Activate VTuber Studio",
                        lambda: True,
                    )
                    sl._call_rpc.side_effect = RuntimeError("SLOBS pipe error")
                    with patch.object(QMessageBox, "warning") as mock_warn2:
                        tab._execute_launch_sequence()
                        mock_warn2.assert_called_once()
                    self.assertFalse(tab._is_live)
                    ov.chronos_engine.stop.assert_called()

                    # 4. Unloading plugin removes its Launchpad checkbox
                    pm.unload_plugin("calyx.vtuber_studio")
                    self.assertNotIn(key, tab._plugin_launch_checks)
                finally:
                    tab.deleteLater()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_official_plugins_table_type_and_location_columns(self):
        import tempfile
        import shutil
        from plugin_engine import PluginManager
        from plugins_tab import PluginsTab

        tmp = tempfile.mkdtemp(prefix="calyx_ptab_")
        try:
            ov = _DummyOverlay()
            pm = PluginManager(overlay=ov, plugins_dir=tmp)
            pm._remote_catalog = [
                {
                    "id": "calyx.ending_credits",
                    "name": "Ending Credits",
                    "version": "1.0.0",
                    "author": "Streamer Calyx",
                    "date": "2026-11-24",
                    "signed": True,
                    "core": True,
                    "location": "GitHub",
                    "download_url": "https://example.com/ec.calyxplugin",
                },
                {
                    "id": "community.cool_addon",
                    "name": "Cool Addon",
                    "version": "2.1.0",
                    "author": "CreatorDev",
                    "date": "2026-12-22",
                    "signed": True,
                    "core": False,
                    "location": "Calyx Website",
                    "download_url": "https://calyx.twd-development.com/plugins/cool.calyxplugin",
                },
            ]
            with patch.object(pm, "refresh_core_catalog_async"):
                sw = _DummySettingsWin(ov)
                tab = PluginsTab(sw, pm)
                try:
                    self.assertEqual(tab.grp_catalog.title(), "☁️ Official Plugins")
                    self.assertEqual(tab.tbl_catalog.columnCount(), 9)
                    headers = [tab.tbl_catalog.horizontalHeaderItem(i).text() for i in range(9)]
                    self.assertEqual(headers, ["Plugin Name", "Type", "Location", "Rating", "Author", "Date", "Version", "Cert", "Action"])
                    self.assertGreaterEqual(tab.tbl_catalog.columnWidth(0), 180)
                    tab.refresh_catalog()
                    self.assertEqual(tab.tbl_catalog.rowCount(), 2)
                    types = {tab.tbl_catalog.item(r, 1).text() for r in range(2)}
                    locs = {tab.tbl_catalog.item(r, 2).text() for r in range(2)}
                    self.assertEqual(types, {"Core", "3rd Party"})
                    self.assertEqual(locs, {"GitHub", "Calyx Website"})
                finally:
                    tab.deleteLater()

            # Verify website catalog connector filters out uncertified plugins
            import json as _json
            from http.server import BaseHTTPRequestHandler, HTTPServer
            import threading as _th

            payload = {
                "plugins": [
                    {
                        "id": "web.certified_plugin",
                        "name": "Certified Web Plugin",
                        "version": "1.0.0",
                        "author": "VerifiedDev",
                        "certified": True,
                        "download_url": "https://calyx.twd-development.com/p1.calyxplugin",
                    },
                    {
                        "id": "web.uncertified_plugin",
                        "name": "Uncertified Web Plugin",
                        "version": "1.0.0",
                        "author": "RandomDev",
                        "certified": False,
                        "download_url": "https://calyx.twd-development.com/p2.calyxplugin",
                    },
                ]
            }

            class _Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    body = _json.dumps(payload).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)

                def log_message(self, *args):
                    pass

            srv = HTTPServer(("127.0.0.1", 0), _Handler)
            port = srv.server_address[1]
            t = _th.Thread(target=srv.handle_request, daemon=True)
            t.start()
            try:
                import urllib.request as _ur
                orig_open = _ur.urlopen
                with patch.dict(os.environ, {"CALYX_WEBSITE_CATALOG_URL": f"http://127.0.0.1:{port}/catalog.json"}):
                    with patch("urllib.request.urlopen") as mock_open:

                        def _fake_open(req, timeout=8):
                            u = req.full_url if hasattr(req, "full_url") else str(req)
                            if "127.0.0.1" in u:
                                return orig_open(req, timeout=timeout)
                            raise OSError("skip github in test")

                        mock_open.side_effect = _fake_open
                        pm.refresh_core_catalog_async()
                        t.join(timeout=3)
                        import time as _time
                        for _ in range(30):
                            ids = {e["id"] for e in pm.list_core_catalog()}
                            if "web.certified_plugin" in ids:
                                break
                            _time.sleep(0.05)
                        ids = {e["id"] for e in pm.list_core_catalog()}
                        self.assertIn("web.certified_plugin", ids)
                        self.assertNotIn("web.uncertified_plugin", ids)
            finally:
                srv.server_close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_theme_manager_caches_applied_theme_for_fast_tray_reopen(self):
        from PyQt6.QtWidgets import QWidget
        import theme_manager

        win = QWidget()
        try:
            eff1 = theme_manager.apply_theme_to_window(win, "dark", force=True)
            self.assertEqual(eff1, "dark")
            self.assertEqual(getattr(win, "_calyx_applied_theme", None), "dark")

            with patch.object(win, "setStyleSheet") as mock_ss:
                eff2 = theme_manager.apply_theme_to_window(win, "dark")
                self.assertEqual(eff2, "dark")
                mock_ss.assert_not_called()

                eff3 = theme_manager.apply_theme_to_window(win, "light")
                self.assertEqual(eff3, "light")
                mock_ss.assert_called_once()
                self.assertEqual(getattr(win, "_calyx_applied_theme", None), "light")
        finally:
            win.deleteLater()

    def test_launchpad_required_scene_and_platform_macros_ui(self):
        from PyQt6.QtWidgets import QMessageBox
        from stream_launch_tab import StreamLaunchTab
        from settings_ui import SettingsWindow

        ov = _DummyOverlay()
        ov.chronos_engine = MagicMock()
        ov.cycler_engine = MagicMock()
        ov.soundboard_engine = None
        ov.launch_required_scene = "Stream Starting"

        sl = MagicMock()
        sl.is_connected.return_value = True
        sl.get_streaming_status.return_value = "offline"
        sl.fetch_scenes.return_value = [{"name": "In-Game"}, {"name": "Stream Starting"}]
        sl.fetch_active_scene.return_value = {"id": "sc_game", "name": "In-Game"}

        with patch("stream_launch_tab.get_streamlabs_client", return_value=sl):
            sw = _DummySettingsWin(ov)
            tab = StreamLaunchTab(sw)
            try:
                tab.refresh_telemetry()
                self.assertEqual(tab.combo_launch_scene.currentData(), "Stream Starting")

                # 1. Wrong scene + user says No -> aborts before toggleStreaming
                with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
                    tab._execute_launch_sequence()
                self.assertFalse(tab._is_live)
                sl._call_rpc.assert_not_called()

                # 2. Wrong scene + user says Yes -> switches scene and launches
                with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                    tab._execute_launch_sequence()
                sl.make_scene_active.assert_called_with("Stream Starting")
                self.assertTrue(tab._is_live)
                tab.reset_to_standby(stop_timers=True)
            finally:
                tab.deleteLater()

        # Verify Platform Macros Kick/YouTube future-idea containers
        from settings_ui import TwitchTab
        t_tab = TwitchTab(_DummySettingsWin(ov))
        try:
            self.assertTrue(hasattr(t_tab, "grp_kick_future"))
            self.assertTrue(hasattr(t_tab, "grp_youtube_future"))
        finally:
            t_tab.deleteLater()

    def test_obs_slobs_profile_capture_and_offline_preload(self):
        import tempfile
        import shutil
        from streamlabs_client import StreamlabsClient
        from stream_launch_tab import StreamLaunchTab
        from setup_wizard import SetupWizardDialog

        tmp = tempfile.mkdtemp(prefix="calyx_obs_cache_")
        try:
            cache_file = os.path.join(tmp, "obs_slobs_cache.json")
            cli = StreamlabsClient()
            cli._watchdog.stop()

            # 1. Capture live profile to cache_file
            with patch.object(cli, "is_connected", return_value=True), \
                 patch.object(cli, "_call_rpc") as mock_rpc:
                def _fake_rpc(method, service="ScenesService", *args):
                    if service == "ScenesService" and method == "getScenes":
                        return [{"id": "s1", "name": "Intro"}, {"id": "s2", "name": "Gaming"}]
                    if service == "ScenesService" and method == "activeScene":
                        return {"id": "s1", "name": "Intro", "nodes": []}
                    if service == "AudioService" and method == "getSources":
                        return [{"id": "mic1", "name": "Mic/Aux", "muted": False}]
                    if service == "HotkeysService" and method == "getHotkeys":
                        return [{"action": "START_STREAM", "key": "F9"}]
                    return None
                mock_rpc.side_effect = _fake_rpc
                ok, msg, payload = cli.capture_and_save_profile(cache_file)
                self.assertTrue(ok)
                self.assertTrue(os.path.isfile(cache_file))
                self.assertEqual(len(payload["scenes"]), 2)

            # 2. Fresh offline client preloads from cache_file
            cli2 = StreamlabsClient()
            cli2._watchdog.stop()
            cli2._scenes_cache = []
            cli2._audio_cache = []
            cli2.load_cached_profile(cache_file)
            with patch.object(cli2, "is_connected", return_value=False):
                scenes = cli2.fetch_scenes()
                audio = cli2.fetch_audio_sources()
                self.assertEqual([s["name"] for s in scenes], ["Intro", "Gaming"])
                self.assertEqual([a["name"] for a in audio], ["Mic/Aux"])

            # 3. Custom broadcast_app_exe prioritized in Launchpad & saved by SetupWizard
            fake_exe = os.path.join(tmp, "obs64.exe")
            with open(fake_exe, "wb") as f:
                f.write(b"MZ")

            ov = _DummyOverlay()
            ov.broadcast_app_exe = fake_exe
            sw = _DummySettingsWin(ov)
            with patch("stream_launch_tab.get_streamlabs_client", return_value=cli2):
                ltab = StreamLaunchTab(sw)
                try:
                    self.assertEqual(ltab._find_broadcast_app_executable(), fake_exe)
                    ov.broadcast_app_exe = ""
                    ltab._find_broadcast_app_executable()
                finally:
                    ltab.deleteLater()

            wiz = SetupWizardDialog(sw)
            try:
                self.assertTrue(hasattr(wiz, "txt_wiz_broadcast_exe"))
                self.assertTrue(hasattr(wiz, "txt_wiz_slobs_replay_dir"))
                self.assertTrue(hasattr(wiz, "btn_open_broadcast_app"))
                self.assertTrue(hasattr(wiz, "btn_capture_slobs_profile"))
            finally:
                wiz.deleteLater()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_plugin_ratings_overlay_and_submission(self):
        import tempfile
        import shutil
        import json as _json
        import threading as _th
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from plugin_engine import PluginManager, get_machine_fingerprint

        fp = get_machine_fingerprint()
        self.assertEqual(len(fp), 64)
        self.assertEqual(fp, fp.lower())

        tmp = tempfile.mkdtemp(prefix="calyx_ratings_")
        try:
            ov = _DummyOverlay()
            pm = PluginManager(overlay=ov, plugins_dir=tmp)
            received_reqs = []

            class _RateHandler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.path.endswith("/ratings.json"):
                        body = _json.dumps({
                            "ratings": {
                                "calyx.ending_credits": {"rating_avg": 4.8, "rating_count": 7},
                            }
                        }).encode("utf-8")
                    else:
                        body = _json.dumps({"plugins": []}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)

                def do_POST(self):
                    ln = int(self.headers.get("Content-Length", "0"))
                    data = _json.loads(self.rfile.read(ln).decode("utf-8"))
                    received_reqs.append((dict(self.headers), data))
                    if len(received_reqs) == 1:
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(_json.dumps({
                            "rating_avg": 4.9,
                            "rating_count": 8,
                            "can_rerate": False,
                            "notice": "Anonymous ratings are one-time only.",
                        }).encode("utf-8"))
                    else:
                        self.send_response(409)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(_json.dumps({
                            "already_rated": True,
                            "notice": "Already rated anonymously.",
                        }).encode("utf-8"))

                def log_message(self, *args):
                    pass

            srv = HTTPServer(("127.0.0.1", 0), _RateHandler)
            port = srv.server_address[1]
            t = _th.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                with patch.dict(os.environ, {"CALYX_WEBSITE_BASE_URL": base}):
                    # 1. Submit anonymous rating -> 200 OK
                    ok1, res1 = pm.submit_plugin_rating("calyx.ending_credits", 5, "Great!")
                    self.assertTrue(ok1)
                    self.assertEqual(res1["rating_avg"], 4.9)
                    self.assertEqual(res1["can_rerate"], False)
                    hdrs1, body1 = received_reqs[0]
                    self.assertEqual(hdrs1.get("X-Calyx-Client"), "desktop-app")
                    self.assertEqual(body1["fingerprint"], fp)
                    self.assertEqual(body1["rating"], 5)

                    # Verify immediate overlay onto catalog entry
                    cat = {e["id"]: e for e in pm.list_core_catalog()}
                    self.assertEqual(cat["calyx.ending_credits"]["rating_avg"], 4.9)
                    self.assertEqual(cat["calyx.ending_credits"]["rating_count"], 8)

                    # 2. Repeat anonymous rating -> 409 Conflict
                    ok2, res2 = pm.submit_plugin_rating("calyx.ending_credits", 4, "", session_token="tok_xyz")
                    self.assertFalse(ok2)
                    self.assertTrue(res2.get("already_rated"))
                    hdrs2, _ = received_reqs[1]
                    self.assertEqual(hdrs2.get("Authorization"), "Bearer tok_xyz")
            finally:
                srv.shutdown()
                srv.server_close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_broadcast_app_launched_detached_and_installer_no_tree_kill(self):
        from stream_launch_tab import launch_detached_broadcast_app

        with patch("subprocess.Popen") as mock_popen:
            launch_detached_broadcast_app(r"C:\Program Files\obs-studio\bin\64bit\obs64.exe")
            mock_popen.assert_called_once()
            kwargs = mock_popen.call_args.kwargs
            self.assertTrue(kwargs.get("close_fds"))
            if os.name == "nt":
                flags = kwargs.get("creationflags", 0)
                self.assertTrue(flags & 0x00000008)  # DETACHED_PROCESS
                self.assertTrue(flags & 0x00000200)  # CREATE_NEW_PROCESS_GROUP

        nsi_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "installer", "StreamerCalyx_Installer.nsi")
        with open(nsi_path, "r", encoding="utf-8") as f:
            nsi = f.read()
        self.assertNotIn('taskkill.exe" /F /T /IM', nsi)

        # Verify AV-heuristic cleanup: no apply_update.cmd, no tasklist/taskkill subprocesses
        repo = os.path.dirname(os.path.abspath(__file__))
        for fname, forbidden in (
            ("updater.py", "apply_update.cmd"),
            ("stream_launch_tab.py", '"tasklist"'),
            ("streamlabs_client.py", '"taskkill"'),
        ):
            with open(os.path.join(repo, fname), "r", encoding="utf-8") as f:
                self.assertNotIn(forbidden, f.read())


if __name__ == "__main__":
    unittest.main()
