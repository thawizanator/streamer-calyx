"""
Phase 14.2 & 14.6 UI: 1-Click Plugin Manager, Permission Review Modal & Developer Kit Exporter
"""
from __future__ import annotations

import os
import tempfile
from typing import Any, Dict

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from plugin_engine import (
    PERMISSION_DESCRIPTIONS,
    PluginManager,
    VALID_CATEGORIES,
    create_plugin_template,
    export_folder_as_calyxplugin,
    inspect_calyxplugin_archive,
    sanitize_plugin_category,
)


class _FrozenColumnTableWidget(QTableWidget):
    """QTableWidget with column 0 ('Plugin Name') frozen/locked during horizontal scroll."""

    def __init__(self, rows: int, cols: int, parent=None):
        super().__init__(rows, cols, parent)
        self._frozen_view = QTableView(self)
        self._frozen_view.setModel(self.model())
        self._frozen_view.setSelectionModel(self.selectionModel())
        self._frozen_view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._frozen_view.setAlternatingRowColors(True)
        self._frozen_view.setShowGrid(True)
        self._frozen_view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._frozen_view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._frozen_view.verticalHeader().setVisible(False)
        self._frozen_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._frozen_view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._frozen_view.setStyleSheet("QTableView { border: none; border-right: 1px solid rgba(128,128,128,0.38); }")
        self._frozen_view.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._frozen_view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

        f_hdr = self._frozen_view.horizontalHeader()
        f_hdr.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        f_hdr.setSectionsClickable(True)
        f_hdr.setSortIndicatorShown(True)
        f_hdr.sectionClicked.connect(self._on_frozen_header_clicked)

        for col in range(1, cols):
            self._frozen_view.setColumnHidden(col, True)
        self._frozen_view.setColumnWidth(0, self.columnWidth(0))

        self.horizontalHeader().sectionResized.connect(self._on_section_resized)
        self.horizontalHeader().sortIndicatorChanged.connect(self._on_sort_indicator_changed)
        self.verticalScrollBar().valueChanged.connect(self._frozen_view.verticalScrollBar().setValue)
        self._frozen_view.verticalScrollBar().valueChanged.connect(self.verticalScrollBar().setValue)

        self.viewport().stackUnder(self._frozen_view)
        self._update_frozen_geometry()
        self._frozen_view.show()

    def _on_frozen_header_clicked(self, logical_index: int):
        if not self.isSortingEnabled():
            return
        cur_col = self.horizontalHeader().sortIndicatorSection()
        cur_order = self.horizontalHeader().sortIndicatorOrder()
        new_order = (
            Qt.SortOrder.DescendingOrder
            if (cur_col == logical_index and cur_order == Qt.SortOrder.AscendingOrder)
            else Qt.SortOrder.AscendingOrder
        )
        self.sortItems(logical_index, new_order)
        self.horizontalHeader().setSortIndicator(logical_index, new_order)

    def _on_sort_indicator_changed(self, logical_index: int, order: Qt.SortOrder):
        if logical_index == 0:
            self._frozen_view.horizontalHeader().setSortIndicatorShown(True)
            self._frozen_view.horizontalHeader().setSortIndicator(0, order)
        else:
            self._frozen_view.horizontalHeader().setSortIndicatorShown(False)

    def _on_section_resized(self, logical_index: int, _old_size: int, new_size: int):
        if logical_index == 0:
            self._frozen_view.setColumnWidth(0, new_size)
            self._update_frozen_geometry()

    def setColumnWidth(self, column: int, width: int):
        super().setColumnWidth(column, width)
        if column == 0 and hasattr(self, "_frozen_view"):
            self._frozen_view.setColumnWidth(0, width)
            self._update_frozen_geometry()

    def setRowHeight(self, row: int, height: int):
        super().setRowHeight(row, height)
        if hasattr(self, "_frozen_view"):
            self._frozen_view.setRowHeight(row, height)

    def setColumnCount(self, columns: int):
        super().setColumnCount(columns)
        if hasattr(self, "_frozen_view"):
            for col in range(1, columns):
                self._frozen_view.setColumnHidden(col, True)

    def _update_frozen_geometry(self):
        if not hasattr(self, "_frozen_view"):
            return
        hdr_h = self.horizontalHeader().height()
        self._frozen_view.horizontalHeader().setFixedHeight(hdr_h)
        x = self.frameWidth()
        y = self.frameWidth()
        w = self.columnWidth(0)
        h = self.viewport().height() + hdr_h
        self._frozen_view.setGeometry(x, y, w, h)
        self._frozen_view.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_frozen_geometry()

    def showEvent(self, event):
        super().showEvent(event)
        self._update_frozen_geometry()


class _CorePluginDownloadWorker(QThread):
    finished_download = pyqtSignal(str, bool, str)  # (plugin_id, ok, path_or_err)

    def __init__(self, manager: PluginManager, plugin_id: str, dest_path: str, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.plugin_id = plugin_id
        self.dest_path = dest_path

    def run(self):
        ok, res = self.manager.download_core_plugin_archive(self.plugin_id, self.dest_path)
        self.finished_download.emit(self.plugin_id, ok, res)


class PluginPermissionDialog(QDialog):
    """14.2 Permission & Safety Review Modal before mounting a .calyxplugin package."""

    def __init__(self, manifest: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Plugin Permission & Safety Review")
        self.setMinimumWidth(440)

        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        icon = manifest.get("icon", "🧩")
        name = manifest.get("name", manifest.get("id", "Plugin"))
        ver = manifest.get("version", "1.0.0")
        author = manifest.get("author", "Unknown")
        cat = sanitize_plugin_category(manifest.get("category", "PLUGINS"))
        has_sha = manifest.get("_has_checksum", False)
        allowed_roles = manifest.get("allowed_roles") or []
        roles_str = ", ".join(allowed_roles) if allowed_roles else "All Roles"

        lbl_hdr = QLabel(f"<h3>{icon} {name} <span style='font-size:12px; opacity:0.8;'>v{ver}</span></h3>")
        lay.addWidget(lbl_hdr)

        lbl_meta = QLabel(
            f"<b>Author:</b> {author} &nbsp;•&nbsp; <b>Category:</b> {cat} &nbsp;•&nbsp; "
            f"<b>Roles:</b> {roles_str} &nbsp;•&nbsp; <b>ID:</b> <code>{manifest.get('id')}</code>"
        )
        lbl_meta.setWordWrap(True)
        lay.addWidget(lbl_meta)

        sha_text = "✅ SHA-256 package integrity verified" if has_sha else "⚠️ Unchecksummed community package"
        lbl_sha = QLabel(sha_text)
        lbl_sha.setStyleSheet("color: #34d399; font-weight: bold;" if has_sha else "color: #fbbf24; font-weight: bold;")
        lay.addWidget(lbl_sha)

        if manifest.get("description"):
            lbl_desc = QLabel(manifest["description"])
            lbl_desc.setWordWrap(True)
            lay.addWidget(lbl_desc)

        grp = QGroupBox("Requested Permissions")
        p_lay = QVBoxLayout(grp)
        perms = manifest.get("permissions", [])
        if not perms:
            p_lay.addWidget(QLabel("• No special permissions requested."))
        else:
            for p in perms:
                desc = PERMISSION_DESCRIPTIONS.get(p, "Custom plugin capability")
                lbl_p = QLabel(f"• <b>{p}</b>: {desc}")
                lbl_p.setWordWrap(True)
                p_lay.addWidget(lbl_p)
        lay.addWidget(grp)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton("✅ Approve && Install Plugin")
        btn_ok.setStyleSheet("background-color: #16a34a; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px;")
        btn_ok.clicked.connect(self.accept)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)
        lay.addLayout(btns)


class PluginsTab(QWidget):
    """Dedicated Plugins & Add-ons Manager Tab (Phase 14.2 & 14.6)."""

    def __init__(self, main_window, manager: PluginManager):
        super().__init__()
        self.main_win = main_window
        self.manager = manager
        self._dl_workers: Dict[str, _CorePluginDownloadWorker] = {}
        self.setAcceptDrops(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(scroll)

        container = QWidget()
        container.setMinimumWidth(0)
        container.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lay = QVBoxLayout(container)
        lay.setContentsMargins(12, 12, 18, 12)
        lay.setSpacing(10)
        scroll.setWidget(container)

        # 1. Install / Drag & Drop Header
        drop_box = QFrame()
        drop_box.setStyleSheet(
            "QFrame { background: rgba(145, 70, 255, 0.10); border: 1px dashed rgba(145, 70, 255, 0.55); border-radius: 8px; }"
        )
        d_lay = QVBoxLayout(drop_box)
        d_lay.setContentsMargins(12, 10, 12, 10)
        d_lay.setSpacing(6)

        top_row = QHBoxLayout()
        lbl_h = QLabel("🧩 <b>Plugins & Add-ons Manager</b>")
        lbl_h.setStyleSheet("font-size: 13px; border: none; background: transparent;")
        top_row.addWidget(lbl_h, 1)

        self.btn_install = QPushButton("📦 Install .calyxplugin...")
        self.btn_install.setStyleSheet("background-color: #6d28d9; color: white; font-weight: bold; padding: 5px 12px; border-radius: 4px;")
        self.btn_install.clicked.connect(self._on_install_clicked)
        top_row.addWidget(self.btn_install)
        d_lay.addLayout(top_row)

        lbl_drop = QLabel("Drag & drop a <code>.calyxplugin</code> package anywhere onto this window, or click <b>Install .calyxplugin...</b>")
        lbl_drop.setWordWrap(True)
        lbl_drop.setStyleSheet("font-size: 11px; opacity: 0.85; border: none; background: transparent;")
        d_lay.addWidget(lbl_drop)
        lay.addWidget(drop_box)

        # 2. Installed & First-Party Plugins List
        self.grp_list = QGroupBox("Installed && Active Plugins")
        self.list_lay = QVBoxLayout(self.grp_list)
        self.list_lay.setSpacing(8)
        lay.addWidget(self.grp_list)

        # 3. Official Plugins (GitHub & Calyx Website Catalog Spreadsheet)
        self.grp_catalog = QGroupBox("☁️ Official Plugins")
        self.grp_catalog.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self.catalog_lay = QVBoxLayout(self.grp_catalog)
        self.catalog_lay.setContentsMargins(10, 8, 10, 10)
        self.catalog_lay.setSpacing(6)
        self.catalog_lay.setAlignment(Qt.AlignmentFlag.AlignTop)

        cat_hdr = QHBoxLayout()
        cat_hdr.setContentsMargins(0, 0, 0, 0)
        cat_hdr.setSpacing(8)
        lbl_cat_info = QLabel("Available official plugins fetched from GitHub and the Calyx Website Catalog (<b>only certified plugins shown</b>). Click <b>Install</b> to download &amp; verify:")
        lbl_cat_info.setWordWrap(True)
        lbl_cat_info.setMinimumWidth(0)
        lbl_cat_info.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        lbl_cat_info.setStyleSheet("font-size: 11px; opacity: 0.85; padding: 0px;")
        cat_hdr.addWidget(lbl_cat_info, 1, Qt.AlignmentFlag.AlignTop)

        self.btn_refresh_cat = QPushButton("🔄 Refresh Catalog")
        self.btn_refresh_cat.clicked.connect(self._on_refresh_github_catalog)
        cat_hdr.addWidget(self.btn_refresh_cat, 0, Qt.AlignmentFlag.AlignTop)
        self.catalog_lay.addLayout(cat_hdr)

        self.tbl_catalog = _FrozenColumnTableWidget(0, 9)
        self.tbl_catalog.setHorizontalHeaderLabels(["Plugin Name", "Type", "Location", "Rating", "Author", "Date", "Version", "Cert", "Action"])
        self.tbl_catalog.setAlternatingRowColors(True)
        self.tbl_catalog.setShowGrid(True)
        self.tbl_catalog.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_catalog.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_catalog.verticalHeader().setVisible(False)
        self.tbl_catalog.setFixedHeight(220)
        hdr = self.tbl_catalog.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.tbl_catalog.setColumnWidth(0, 185)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)
        self.catalog_lay.addWidget(self.tbl_catalog)

        lay.addWidget(self.grp_catalog)

        # 4. Developer Kit & 1-Click Exporter (14.6)
        grp_dev = QGroupBox("🛠️ Developer Kit && 1-Click Exporter")
        dev_lay = QVBoxLayout(grp_dev)
        dev_lay.setSpacing(6)

        lbl_dev = QLabel("Build custom Streamer Calyx add-ons with a starter template and package them into checksummed <code>.calyxplugin</code> bundles.")
        lbl_dev.setWordWrap(True)
        lbl_dev.setStyleSheet("font-size: 11px;")
        dev_lay.addWidget(lbl_dev)

        dev_btns = QHBoxLayout()
        btn_tmpl = QPushButton("📄 Create Starter Template...")
        btn_tmpl.clicked.connect(self._on_create_template)
        btn_export = QPushButton("📦 Export Folder as .calyxplugin...")
        btn_export.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold; padding: 5px 12px; border-radius: 4px;")
        btn_export.clicked.connect(self._on_export_plugin)
        dev_btns.addWidget(btn_tmpl)
        dev_btns.addWidget(btn_export)
        dev_btns.addStretch()
        dev_lay.addLayout(dev_btns)
        lay.addWidget(grp_dev)

        lay.addStretch()

        self.manager.plugins_changed.connect(self.refresh_list)
        if hasattr(self.manager, "catalog_updated"):
            self.manager.catalog_updated.connect(self.refresh_catalog)
            self.manager.refresh_core_catalog_async()
        self.refresh_list()

    # ------------------------------------------------------------------
    # Drag & Drop
    # ------------------------------------------------------------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".calyxplugin"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".calyxplugin"):
                self.install_archive_with_review(path)
                break

    def install_archive_with_review(self, archive_path: str):
        ok, manifest, msg = inspect_calyxplugin_archive(archive_path)
        if not ok:
            QMessageBox.warning(self, "Invalid Plugin Package", msg)
            return
        dlg = PluginPermissionDialog(manifest, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            inst_ok, inst_msg = self.manager.install_calyxplugin(archive_path)
            if inst_ok:
                QMessageBox.information(self, "Plugin Installed", inst_msg)
            else:
                QMessageBox.warning(self, "Plugin Install Notice", inst_msg)

    def _on_install_clicked(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Calyx Plugin Package",
            "",
            "Calyx Plugins (*.calyxplugin);;All Files (*)",
        )
        if path:
            self.install_archive_with_review(path)

    # ------------------------------------------------------------------
    # List Rendering
    # ------------------------------------------------------------------
    def refresh_list(self):
        while self.list_lay.count():
            item = self.list_lay.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        for p in self.manager.list_plugins():
            card = QFrame()
            card.setObjectName("pluginCard")
            card.setStyleSheet("#pluginCard { border: 1px solid rgba(255,255,255,0.14); border-radius: 6px; }")
            card.setMinimumWidth(0)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(10, 8, 10, 10)
            c_lay.setSpacing(6)

            top = QHBoxLayout()
            top.setSpacing(8)
            chk = QCheckBox(f"{p['icon']} {p['name']}  v{p['version']}")
            chk.setChecked(p["enabled"])
            chk.setMinimumWidth(0)
            chk.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            chk.setStyleSheet("font-weight: bold;")
            chk.toggled.connect(lambda val, pid=p["id"]: self.manager.set_plugin_enabled(pid, val))
            top.addWidget(chk, 1)

            badge = QLabel("CORE" if p.get("is_core", p["builtin"]) else "3RD PARTY")
            badge.setStyleSheet(
                "font-size: 10px; font-weight: bold; padding: 2px 6px; border-radius: 4px; "
                "background: rgba(56, 189, 248, 0.18); color: #38bdf8;"
            )
            top.addWidget(badge)

            r_avg = p.get("rating_avg")
            r_cnt = int(p.get("rating_count", 0) or 0)
            if r_avg is not None:
                lbl_rate = QLabel(f"⭐ {float(r_avg):.2f} ({r_cnt})")
                lbl_rate.setStyleSheet("font-size: 11px; color: #facc15; font-weight: bold; border: none; padding: 0px;")
                top.addWidget(lbl_rate)

            c_lay.addLayout(top)

            desc = QLabel(f"{p['description']}  <i>(by {p['author']} • {p['category']})</i>")
            desc.setWordWrap(True)
            desc.setMinimumWidth(0)
            desc.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            desc.setStyleSheet("font-size: 11px; opacity: 0.85; border: none; padding: 0px;")
            c_lay.addWidget(desc)

            btn_row = QHBoxLayout()
            btn_row.setSpacing(6)

            btn_rate = QPushButton("⭐ Rate")
            btn_rate.setToolTip("Submit an in-app rating for this plugin.")
            btn_rate.clicked.connect(lambda _=False, item=p: self._on_rate_plugin(item))
            btn_row.addWidget(btn_rate)

            if p.get("update_available") and p.get("latest_version"):
                btn_upd = QPushButton(f"⬆ Update v{p['latest_version']}")
                btn_upd.setToolTip(f"Update from v{p['version']} to v{p['latest_version']} (your settings are preserved).")
                btn_upd.setStyleSheet("background-color: #d97706; color: white; font-weight: bold; padding: 3px 10px; border-radius: 4px;")
                cat_match = next((c for c in self.manager.list_core_catalog() if c.get("id") == p["id"]), None)
                if cat_match:
                    if p["id"] in self._dl_workers:
                        btn_upd.setEnabled(False)
                        btn_upd.setText("⏳ Updating...")
                    btn_upd.clicked.connect(lambda _=False, item=cat_match, b=btn_upd: self._on_download_core(item, b))
                    btn_row.addWidget(btn_upd)

            btn_open = QPushButton("Open")
            btn_open.setEnabled(p["enabled"] and p["loaded"])
            btn_open.clicked.connect(lambda _=False, pid=p["id"]: self._open_plugin_page(pid))
            btn_row.addWidget(btn_open)

            if not p["builtin"]:
                btn_rm = QPushButton("Uninstall")
                btn_rm.clicked.connect(lambda _=False, item=p: self._on_uninstall_plugin(item))
                btn_row.addWidget(btn_rm)

            btn_row.addStretch()
            c_lay.addLayout(btn_row)

            if p.get("error"):
                err_lbl = QLabel(f"⚠️ Isolated Error: {p['error'].splitlines()[0]}")
                err_lbl.setWordWrap(True)
                err_lbl.setMinimumWidth(0)
                err_lbl.setStyleSheet("font-size: 10px; color: #f87171; border: none; padding: 0px;")
                c_lay.addWidget(err_lbl)

            self.list_lay.addWidget(card)

        self.refresh_catalog()

    def _on_refresh_github_catalog(self):
        if hasattr(self.btn_refresh_cat, "setEnabled"):
            self.btn_refresh_cat.setEnabled(False)
            self.btn_refresh_cat.setText("⏳ Checking GitHub...")
        if hasattr(self.manager, "refresh_core_catalog_async"):
            self.manager.refresh_core_catalog_async()
        self.refresh_catalog()

    def refresh_catalog(self):
        if not hasattr(self, "tbl_catalog"):
            return
        if hasattr(self, "btn_refresh_cat"):
            self.btn_refresh_cat.setEnabled(True)
            self.btn_refresh_cat.setText("🔄 Refresh Catalog")

        entries = self.manager.list_core_catalog()
        self.tbl_catalog.setSortingEnabled(False)
        self.tbl_catalog.setRowCount(len(entries))

        for row, entry in enumerate(entries):
            pid = entry["id"]
            name_item = QTableWidgetItem(f"{entry.get('icon', '🧩')} {entry.get('name', pid)}")
            name_item.setToolTip(str(entry.get("description", "")))
            type_label = "Core" if bool(entry.get("core", True)) else "3rd Party"
            type_item = QTableWidgetItem(type_label)
            loc_label = str(entry.get("location") or entry.get("source") or "GitHub")
            loc_item = QTableWidgetItem(loc_label)
            r_avg = entry.get("rating_avg")
            r_cnt = int(entry.get("rating_count", 0) or 0)
            rating_item = QTableWidgetItem(f"⭐ {float(r_avg):.2f} ({r_cnt})" if r_avg is not None else "—")
            rating_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            author_item = QTableWidgetItem(str(entry.get("author", "Streamer Calyx")))
            date_item = QTableWidgetItem(str(entry.get("date", "—")))
            ver_item = QTableWidgetItem(f"v{entry.get('version', '1.0.0')}")
            is_cert = bool(entry.get("certified", entry.get("signed", True)))
            cert_item = QTableWidgetItem("🛡️" if is_cert else "⚠️")
            cert_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            cert_item.setToolTip("Certified & SHA-256 Verified" if is_cert else "Uncertified")

            self.tbl_catalog.setItem(row, 0, name_item)
            self.tbl_catalog.setItem(row, 1, type_item)
            self.tbl_catalog.setItem(row, 2, loc_item)
            self.tbl_catalog.setItem(row, 3, rating_item)
            self.tbl_catalog.setItem(row, 4, author_item)
            self.tbl_catalog.setItem(row, 5, date_item)
            self.tbl_catalog.setItem(row, 6, ver_item)
            self.tbl_catalog.setItem(row, 7, cert_item)

            if entry.get("installed") and entry.get("update_available"):
                btn_upd = QPushButton(f"⬆ Update v{entry.get('version', '')}")
                btn_upd.setToolTip(
                    f"Update from v{entry.get('installed_version', '?')} to v{entry.get('version', '?')} (settings preserved)"
                )
                btn_upd.setStyleSheet("background-color: #d97706; color: white; font-weight: bold; padding: 3px 10px; border-radius: 4px;")
                if pid in self._dl_workers:
                    btn_upd.setEnabled(False)
                    btn_upd.setText("⏳ Updating...")
                btn_upd.clicked.connect(lambda _=False, item=entry, b=btn_upd: self._on_download_core(item, b))
                self.tbl_catalog.setCellWidget(row, 8, btn_upd)
            elif entry.get("installed"):
                lbl_inst = QLabel(" ✅ Installed ")
                lbl_inst.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lbl_inst.setStyleSheet("color: #34d399; font-weight: bold; font-size: 11px;")
                self.tbl_catalog.setCellWidget(row, 8, lbl_inst)
            else:
                btn_dl = QPushButton("☁️ Install")
                btn_dl.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold; padding: 3px 10px; border-radius: 4px;")
                if pid in self._dl_workers:
                    btn_dl.setEnabled(False)
                    btn_dl.setText("⏳ Downloading...")
                btn_dl.clicked.connect(lambda _=False, item=entry, b=btn_dl: self._on_download_core(item, b))
                self.tbl_catalog.setCellWidget(row, 8, btn_dl)

            self.tbl_catalog.setRowHeight(row, 32)

        self.tbl_catalog.setSortingEnabled(True)

    def _on_rate_plugin(self, plugin_info: Dict[str, Any]):
        pid = plugin_info.get("id", "")
        pname = plugin_info.get("name", pid)
        dlg = QDialog(self)
        dlg.setWindowTitle(f"⭐ Rate {pname}")
        dlg.setMinimumWidth(380)
        dlay = QVBoxLayout(dlg)

        dlay.addWidget(QLabel(f"<b>Rate {pname}</b> (1 to 5 stars):"))
        combo_stars = QComboBox()
        for stars in (5, 4, 3, 2, 1):
            combo_stars.addItem("⭐" * stars + f" ({stars}/5)", stars)
        dlay.addWidget(combo_stars)

        txt_review = QLineEdit()
        txt_review.setPlaceholderText("Optional short review...")
        txt_review.setMaxLength(280)
        dlay.addWidget(txt_review)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(dlg.reject)
        btn_sub = QPushButton("Submit Rating")
        btn_sub.setStyleSheet("background-color: #7c3aed; color: white; font-weight: bold; padding: 5px 12px; border-radius: 4px;")
        btn_sub.clicked.connect(dlg.accept)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_sub)
        dlay.addLayout(btns)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        stars_val = int(combo_stars.currentData() or 5)
        review_val = txt_review.text().strip()
        ok, res = self.manager.submit_plugin_rating(pid, stars_val, review_val)
        if ok:
            notice = str(res.get("notice") or "").strip()
            if res.get("can_rerate") is False:
                msg = notice or (
                    "Thank you for your rating! Anonymous ratings are one-time only. "
                    "Sign in / link a Calyx account if you want to update or re-rate this plugin later."
                )
            else:
                msg = notice or "Your rating has been saved and updated!"
            QMessageBox.information(self, "Rating Submitted", msg)
        else:
            if res.get("already_rated"):
                msg = str(
                    res.get("notice")
                    or res.get("message")
                    or res.get("error")
                    or "You have already rated this plugin once anonymously. Sign in / link a Calyx account to update your rating."
                )
                QMessageBox.information(self, "Already Rated (Anonymous)", msg)
            else:
                QMessageBox.warning(self, "Rating Failed", str(res.get("error") or "Could not submit rating."))

    def trigger_plugin_update(self, plugin_id: str):
        """Triggers the download & install flow for an available plugin update."""
        entry = next((c for c in self.manager.list_core_catalog() if c.get("id") == plugin_id), None)
        if not entry:
            return
        dummy_btn = QPushButton()
        self._on_download_core(entry, dummy_btn)

    def _on_download_core(self, entry: Dict[str, Any], btn: QPushButton):
        pid = entry["id"]
        if pid in self._dl_workers:
            return
        manifest = {**entry, "_has_checksum": True}
        dlg = PluginPermissionDialog(manifest, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        tmp_dir = tempfile.mkdtemp(prefix="calyx_dl_")
        dest_path = os.path.join(tmp_dir, f"{pid}.calyxplugin")
        btn.setEnabled(False)
        btn.setText("⏳ Downloading...")

        worker = _CorePluginDownloadWorker(self.manager, pid, dest_path, parent=self)
        self._dl_workers[pid] = worker

        def _done(done_pid: str, ok: bool, res: str):
            self._dl_workers.pop(done_pid, None)
            if ok:
                inst_ok, inst_msg = self.manager.install_calyxplugin(res)
                try:
                    os.remove(res)
                    os.rmdir(tmp_dir)
                except Exception:
                    pass
                if inst_ok:
                    QMessageBox.information(self, "Core Plugin Installed", inst_msg)
                else:
                    QMessageBox.warning(self, "Install Notice", inst_msg)
            else:
                try:
                    os.rmdir(tmp_dir)
                except Exception:
                    pass
                QMessageBox.warning(
                    self,
                    "Download Failed",
                    f"Could not download {entry['name']} from GitHub:\n{res}\n\n"
                    "You can also drag & drop or use 'Install .calyxplugin...' for a local file.",
                )
            self.refresh_list()

        worker.finished_download.connect(_done)
        worker.start()

    def _on_uninstall_plugin(self, plugin_info: Dict[str, Any]):
        pid = plugin_info.get("id", "")
        pname = plugin_info.get("name", pid)
        ans = QMessageBox.question(
            self,
            "Confirm Plugin Uninstall",
            f"Are you sure you want to uninstall <b>{pname}</b>?\n\n"
            "This will remove the plugin and its local files.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.manager.uninstall_plugin(pid)

    def _open_plugin_page(self, plugin_id: str):
        if hasattr(self.main_win, "focus_plugin_page"):
            self.main_win.focus_plugin_page(plugin_id)

    # ------------------------------------------------------------------
    # 14.6 Developer Kit Actions
    # ------------------------------------------------------------------
    def _on_create_template(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose Folder for Starter Plugin")
        if not folder:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Developer Kit — Create Starter Plugin")
        dlg.setMinimumWidth(440)
        dlay = QVBoxLayout(dlg)
        form = QFormLayout()

        txt_id = QLineEdit("dev.my_plugin")
        txt_name = QLineEdit("My Custom Plugin")
        txt_author = QLineEdit("Creator")
        combo_cat = QComboBox()
        for cat in VALID_CATEGORIES:
            combo_cat.addItem(cat, cat)
        combo_cat.setCurrentText("PLUGINS")
        combo_cat.setToolTip("Defaults to PLUGINS. Plugins cannot be placed in System & Settings.")

        form.addRow("Plugin ID:", txt_id)
        form.addRow("Display Name:", txt_name)
        form.addRow("Author:", txt_author)
        form.addRow("Sidebar Category:", combo_cat)
        dlay.addLayout(form)

        grp_roles = QGroupBox("Role Gatekeeping (Leave all unchecked = All Roles)")
        r_lay = QVBoxLayout(grp_roles)
        chk_r_streamer = QCheckBox("🎙️ Live Streamer")
        chk_r_creator = QCheckBox("🎬 Content Creator (Offline)")
        chk_r_director = QCheckBox("🎛️ Director / Producer / Mod")
        lbl_r_note = QLabel("<i>⚡ Hybrid Mode always unlocks all enabled plugins automatically.</i>")
        lbl_r_note.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        for w in (chk_r_streamer, chk_r_creator, chk_r_director, lbl_r_note):
            r_lay.addWidget(w)
        dlay.addWidget(grp_roles)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        dlay.addWidget(btns)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        pid = txt_id.text().strip()
        name = txt_name.text().strip()
        author = txt_author.text().strip() or "Creator"
        if not pid or not name:
            return

        allowed_roles = []
        if chk_r_streamer.isChecked():
            allowed_roles.append("streamer")
        if chk_r_creator.isChecked():
            allowed_roles.append("content_creator")
        if chk_r_director.isChecked():
            allowed_roles.append("director")

        target = os.path.join(folder, pid.replace(".", "_"))
        res_ok, msg = create_plugin_template(
            target,
            pid,
            name,
            author,
            category=combo_cat.currentData(),
            allowed_roles=allowed_roles or None,
        )
        if res_ok:
            QMessageBox.information(self, "Template Created", f"Starter plugin created at:\n{msg}")
        else:
            QMessageBox.warning(self, "Template Error", msg)

    def _on_export_plugin(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Plugin Folder (containing plugin.json & main.py)")
        if not folder:
            return
        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save .calyxplugin Bundle",
            os.path.join(os.path.dirname(folder), f"{os.path.basename(folder)}.calyxplugin"),
            "Calyx Plugin (*.calyxplugin)",
        )
        if not out_path:
            return
        ok, res = export_folder_as_calyxplugin(folder, out_path)
        if ok:
            QMessageBox.information(self, "Export Complete", f"Packaged checksummed plugin:\n{res}")
        else:
            QMessageBox.warning(self, "Export Failed", res)
