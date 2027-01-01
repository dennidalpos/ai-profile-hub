
"""Interaction and responsiveness tests with synthetic profiles and clients."""

from pathlib import Path
import sqlite3
import subprocess
import sys
from threading import Event, Semaphore, Thread, get_ident
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from PySide6.QtCore import QCoreApplication, QTimer, Qt
from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent, QKeySequence
from PySide6.QtNetwork import QLocalSocket
from PySide6.QtWidgets import QMessageBox, QPushButton

import profile_switch
from profile_switch import app, codex_links, launch, services, ui
from profile_switch.qt_support import ElidedLabel, HeadingLabel, combo_arrow
from profile_switch.transfer import Estimate, Plan, Report, Volume
from profile_switch.services import Availability, OperationResult, ProfileService
from profile_switch.launch import ClientRunningError
from profile_switch.store import Profile, Store, data_root


@pytest.fixture(autouse=True)
def discard_drafts(monkeypatch):
    """A test that ends with an open draft closes its window without waiting for an answer."""
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Discard)


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    # The real process query takes seconds on a loaded PC; test_services.py covers it.
    monkeypatch.setattr(services, "process_arguments", lambda: "")
    store = Store(tmp_path / "synthetic data")
    store.save("claude", "Editorial review", "cli")
    store.save("chatgpt", "Research", "web")
    service = ProfileService(store)
    service.inspect = Mock(return_value=Availability(True, "Synthetic client available", "/synthetic/client"))
    widget = ui.Launcher(store, service)
    qtbot.addWidget(widget)
    widget.show()
    yield widget
    qtbot.waitUntil(lambda: not widget.busy and not widget.jobs)


@pytest.mark.parametrize("elevated", [True, False])
def test_an_elevated_hub_warns_without_blocking(window, qtbot, monkeypatch, elevated):
    announced = []
    monkeypatch.setattr(ui, "is_elevated", lambda: elevated)
    monkeypatch.setattr(ui, "announce", lambda widget, message: announced.append((widget, message)))
    assert not window.admin_banner.isVisible()  # Building a window never checks, even where tests run elevated.
    window.warn_if_elevated()
    qtbot.wait(20)
    assert window.admin_banner.isVisible() == elevated
    assert announced == ([(window.admin_warning, ui.ADMIN_WARNING)] if elevated else [])
    if not elevated:
        return
    window.report_error("synthetic")
    window.show_settings()
    window.show_profiles()
    assert window.admin_warning.isVisible() and window.admin_warning.text() == ui.ADMIN_WARNING
    assert window.admin_warning.wordWrap() and window.table.isEnabled()


def test_version_label_is_plain_without_an_embedded_build(monkeypatch):
    monkeypatch.delattr(profile_switch, "_build_info", raising=False)
    assert profile_switch.version_label() == profile_switch.__version__


@pytest.mark.parametrize("dirty,commit", [(False, "faed515"), (True, "faed515-dirty")])
def test_version_label_carries_the_embedded_build(monkeypatch, dirty, commit):
    fake = SimpleNamespace(BUILD_NUMBER=157, COMMIT="faed515", DIRTY=dirty)
    monkeypatch.setattr(profile_switch, "_build_info", fake, raising=False)
    assert profile_switch.version_label() == f"{profile_switch.__version__} (build 157, {commit})"


def test_status_bar_shows_the_version(window):
    assert window.version_label.text() == ui.version_label()
    assert window.version_label.parent() is window.statusBar()
    # No accessibleName override: Qt then exposes the text itself, so a screen reader reads the version.
    assert window.version_label.accessibleName() == ""


def test_combined_filters_and_keyboard_find(window, qtbot):
    shortcut = QKeySequence(QKeySequence.StandardKey.Find)[0]
    qtbot.keyClick(window, shortcut.key(), modifier=shortcut.keyboardModifiers())
    assert window.search.hasFocus()
    qtbot.keyClicks(window.search, "review")
    assert window.proxy.rowCount() == 1
    window.kind_filter.setCurrentIndex(window.kind_filter.findData("web"))
    assert window.proxy.rowCount() == 0
    assert window.empty_notice.isVisible()
    window.clear_filters()
    assert window.proxy.rowCount() == 2
    assert not window.empty_notice.isVisible()


def test_tab_leaves_the_profile_table_in_both_directions(window, qtbot):
    window.resize(760, 560)
    window.show_profiles()
    qtbot.keyClick(window.windowHandle(), Qt.Key.Key_Down)
    assert window.selected()
    qtbot.keyClick(window.windowHandle(), Qt.Key.Key_Tab)
    assert window.details_button.hasFocus()
    qtbot.keyClick(window.windowHandle(), Qt.Key.Key_Tab, modifier=Qt.KeyboardModifier.ShiftModifier)
    assert window.table.hasFocus()
    qtbot.keyClick(window.windowHandle(), Qt.Key.Key_Tab, modifier=Qt.KeyboardModifier.ShiftModifier)
    assert window.focusWidget() is window.kind_filter


def test_browse_buttons_have_distinct_accessible_names(window):
    window.new_profile()
    editor = window.editor
    names = {control.accessibleName() for control in editor.local.findChildren(QPushButton)}
    assert names == {"Browse for executable", "Browse for working directory"}


def test_headings_and_current_destination_are_accessible(window):
    profiles = QAccessible.queryAccessibleInterface(window.profiles_nav)
    settings = QAccessible.queryAccessibleInterface(window.settings_nav)
    assert profiles.role() == settings.role() == QAccessible.Role.RadioButton
    assert profiles.state().checked and not settings.state().checked

    action = settings.actionInterface()
    action.doAction(action.pressAction())
    assert window.pages.currentWidget() is window.settings_page
    assert settings.state().checked and not profiles.state().checked
    action.doAction(action.pressAction())
    assert settings.state().checked

    window.new_profile()
    assert profiles.state().checked and not settings.state().checked
    heading = window.editor.findChild(HeadingLabel)
    accessible = QAccessible.queryAccessibleInterface(heading)
    assert accessible.role() == QAccessible.Role.Heading
    assert accessible.text(QAccessible.Text.Name) == "New profile"


def test_create_edit_validation_and_preserve_identity(window, qtbot):
    window.new_profile()
    editor = window.editor
    editor.name.setText("  New work  ")
    editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    profile = window.selected()
    assert profile.name == "New work"
    assert window.pages.currentWidget() == window.profiles_page
    window.edit_profile()
    editor = window.editor
    assert not editor.product.isEnabled() and not editor.target.isEnabled()
    editor.name.setText("Renamed")
    editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.selected().id == profile.id
    assert window.selected().name == "Renamed"
    window.new_profile()
    window.editor.name.clear()
    window.editor.save()
    assert "Enter a name" in window.editor.error.text()


def test_developer_flag_edits_badge_and_table_marker(window, qtbot):
    window.new_profile()
    editor = window.editor
    editor.target.setCurrentIndex(editor.target.findData("desktop"))
    assert editor.developer.isVisible() and editor.developer_hint.isVisible()
    assert not editor.developer.isChecked()
    editor.developer.setChecked(True)
    editor.name.setText("Qwen dev")
    editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    profile = window.selected()
    assert profile.developer
    assert not window.detail_developer.isHidden()
    row = window.model.profiles.index(profile)
    assert "· developer" in window.model.data(window.model.index(row, 2))

    window.edit_profile()
    editor = window.editor
    assert editor.developer.isChecked()
    editor.developer.setChecked(False)
    editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert not window.selected().developer
    assert window.detail_developer.isHidden()

    window.new_profile()
    editor = window.editor
    editor.target.setCurrentIndex(editor.target.findData("desktop"))
    editor.developer.setChecked(True)
    editor.target.setCurrentIndex(editor.target.findData("cli"))
    assert not editor.developer.isVisible() and not editor.developer.isChecked()
    editor.name.setText("Terminal")
    editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert not window.selected().developer


def test_devtools_flag_edits_badge_and_table_marker(window, qtbot):
    window.new_profile()
    editor = window.editor
    editor.target.setCurrentIndex(editor.target.findData("desktop"))
    assert editor.devtools.isVisible() and editor.devtools_hint.isVisible()
    assert not editor.devtools.isChecked()
    editor.devtools.setChecked(True)
    editor.name.setText("DevTools on")
    editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    profile = window.selected()
    assert profile.devtools
    assert not window.detail_devtools.isHidden()
    row = window.model.profiles.index(profile)
    assert "· DevTools" in window.model.data(window.model.index(row, 2))

    window.edit_profile()
    editor = window.editor
    assert editor.devtools.isChecked()
    editor.devtools.setChecked(False)
    editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert not window.selected().devtools
    assert window.detail_devtools.isHidden()

    window.new_profile()
    editor = window.editor
    editor.target.setCurrentIndex(editor.target.findData("desktop"))
    editor.devtools.setChecked(True)
    editor.target.setCurrentIndex(editor.target.findData("cli"))
    assert not editor.devtools.isVisible() and not editor.devtools.isChecked()
    editor.name.setText("Terminal")
    editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert not window.selected().devtools


def test_validation_failure_keeps_form_values(window, qtbot):
    window.new_profile()
    editor = window.editor
    editor.target.setCurrentIndex(editor.target.findData("cli"))
    editor.name.setText("Invalid path")
    editor.advanced.setChecked(True)
    editor.binary.setText("relative/client")
    editor.advanced.setChecked(False)
    editor.save()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.pages.currentWidget() == editor
    assert editor.name.text() == "Invalid path"
    assert "absolute path" in editor.error.text()
    assert editor.local.isVisible() and editor.binary.hasFocus()
    assert editor.binary.accessibleDescription() == editor.error.text()
    assert editor.save_button.isEnabled()


def test_errors_expose_and_announce_the_message(window, monkeypatch):
    announcements = []

    def record_event(event):
        if isinstance(event, QAccessibleAnnouncementEvent):
            announcements.append(event.message())

    monkeypatch.setattr(QAccessible, "updateAccessibility", record_event)
    window.new_profile()
    editor = window.editor
    editor.save()
    message = editor.error.text()
    assert editor.name.accessibleDescription() == message
    assert QAccessible.queryAccessibleInterface(editor.error).text(QAccessible.Text.Name) == message
    window.report_error(ValueError("Synthetic operation error."))
    banner = window.error_message
    assert QAccessible.queryAccessibleInterface(banner).text(QAccessible.Text.Name) == banner.text()
    assert announcements == [message, banner.text()]


@pytest.fixture
def announced(monkeypatch):
    messages = []

    def record_event(event):
        if isinstance(event, QAccessibleAnnouncementEvent):
            messages.append(event.message())

    monkeypatch.setattr(QAccessible, "updateAccessibility", record_event)
    return messages


def accessible_text(widget, kind=QAccessible.Text.Name):
    return QAccessible.queryAccessibleInterface(widget).text(kind)


def test_every_focusable_control_of_the_pages_has_a_name(window):
    from PySide6.QtWidgets import QAbstractButton, QAbstractScrollArea, QLineEdit
    window.search.setText("review")
    assert accessible_text(window.search.findChild(QAbstractButton)) == "Clear search"
    for page in (window.profiles_page, window.settings_page, window.inspector):
        for control in page.findChildren(QAbstractScrollArea) + page.findChildren(QLineEdit):
            if control.window() is window and control.focusPolicy() & Qt.FocusPolicy.TabFocus:
                assert accessible_text(control), control
    assert accessible_text(window.settings_page) == "Settings"


def test_the_form_error_reaches_screen_readers_once(window, qtbot, announced):
    window.new_profile()
    editor = window.editor
    window.activateWindow()
    qtbot.waitUntil(editor.isActiveWindow)
    message = "Enter a name between 1 and 48 characters."
    editor.save_button.setFocus()
    editor.save()
    assert editor.name.hasFocus() and editor.name.accessibleDescription() == message
    assert announced == []  # Moving the focus to the field already reads its description.
    editor.save()
    assert announced == [message]  # The focus did not move, so nothing else would read it.
    editor.show_error("Synthetic failure")
    assert announced == [message, "Synthetic failure"]


def test_details_expose_the_whole_path_and_confirm_a_copy(window, qtbot, announced):
    path = "C:/synthetic/" + "long folder/" * 20 + "client.exe"
    window.detail_executable.set_value(path)
    value = window.detail_executable.value
    assert accessible_text(value) == path
    assert accessible_text(value, QAccessible.Text.Description) == "Executable"
    window.detail_executable.copy_value()
    assert announced == ["Executable copied."]


def test_the_client_note_describes_the_client_field(window):
    window.new_profile()
    editor = window.editor
    for client in range(editor.target.count()):
        editor.target.setCurrentIndex(client)
        assert editor.hint.text()
        assert accessible_text(editor.target, QAccessible.Text.Description) == editor.hint.text()


def test_outcomes_are_announced_and_progress_is_not(window, qtbot, monkeypatch, announced):
    window.new_profile()
    window.editor.name.setText("Announced")
    window.editor.save()
    qtbot.waitUntil(lambda: not window.busy)
    assert "Profile saved. Open it to continue in the client." in announced
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(ui.shortcuts, "create_shortcut", lambda *_: "/synthetic/Shortcut")
    window.make_shortcut("Synthetic", [])
    qtbot.waitUntil(lambda: not window.busy)
    assert "Shortcut created: /synthetic/Shortcut" in announced
    window.transfer_failed(ui.TransferCancelled())
    assert announced[-1] == "Transfer cancelled. Nothing was copied."
    assert not any("…" in message for message in announced)


def test_an_empty_search_is_announced_once(window, announced):
    window.search.setText("zz")
    window.search.setText("zzz")
    assert announced == ["No matching profiles. Try a different search or clear the filters."]
    window.clear_filters()
    window.search.setText("zz")
    assert len(announced) == 2


@pytest.mark.parametrize("leave", ["show_profiles", "show_settings", "new_profile"])
def test_profile_not_saved_disappears_with_the_form(window, monkeypatch, leave):
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Discard)
    window.new_profile()
    window.editor.save()
    assert window.statusBar().currentMessage() == "Profile not saved."
    getattr(window, leave)()
    assert window.statusBar().currentMessage() == ui.READY_MESSAGE


def test_background_batch_remains_responsive_and_retries_only_failures(window, qtbot):
    entered, release = Event(), Event()
    main_thread = get_ident()
    profiles = list(window.model.profiles)
    calls = []
    def launch(selected, login):
        assert get_ident() != main_thread
        calls.append([p.id for p in selected])
        entered.set()
        assert release.wait(5)
        return [OperationResult(p.id, p.name, p == profiles[0], "Synthetic result") for p in selected]
    window.service.launch = launch
    window.table.selectAll()
    window.launch()
    try:
        qtbot.waitUntil(entered.is_set)
        assert not window.open_button.isEnabled()
        window.search.setText("Research")
        assert window.proxy.rowCount() == 1
        window.show_settings()
        assert window.pages.currentWidget() == window.settings_page
        fired = []
        QTimer.singleShot(0, lambda: fired.append(True))
        qtbot.waitUntil(lambda: bool(fired))
    finally:
        release.set()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.last_failed == [profiles[1].id]
    window.retry_failed()
    qtbot.waitUntil(lambda: not window.busy)
    assert set(calls[0]) == {p.id for p in profiles}
    assert calls[1] == [profiles[1].id]


def test_remove_preserves_unselected_profile(window, qtbot, monkeypatch):
    profile = window.model.profiles[0]
    window.select_id(profile.id)
    monkeypatch.setattr(ui.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.remove_profile()
    qtbot.waitUntil(lambda: not window.busy)
    assert len(window.store.profiles()) == 1
    assert window.store.profiles()[0].id != profile.id


def test_incremental_refresh_preserves_selection_and_does_not_reset_model(window, qtbot):
    profile = window.model.profiles[0]
    window.select_id(profile.id)
    resets = []
    window.model.modelReset.connect(lambda: resets.append(True))
    window.store.save(profile.service, "Renamed", profile.mode, previous=profile)
    window.refresh()
    assert window.selected().id == profile.id
    assert window.selected().name == "Renamed"
    assert resets == []


def test_narrow_details_and_settings_theme(window, qtbot):
    window.select_id(window.model.profiles[0].id)
    window.resize(800, 600)
    qtbot.waitUntil(lambda: window.details_button.isVisible())
    window.show_details()
    assert window.pages.currentWidget() == window.details_page
    assert window.inspector.isVisible()
    title = QAccessible.queryAccessibleInterface(window.detail_title)
    assert title.role() == QAccessible.Role.Heading
    assert title.text(QAccessible.Text.Name) == window.selected().name
    window.show_profiles()
    assert window.inspector.isHidden()
    window.resize(1220, 760)
    qtbot.waitUntil(lambda: window.inspector.isVisible())
    window.theme_combo.setCurrentText("Dark")
    assert window.store.setting("theme") == "Dark"
    window.theme_combo.setCurrentText("Light")


def test_thousand_profiles_filter_budget(window, qtbot, record_property):
    profiles = [Profile(f"{n:032x}", "claude" if n % 2 else "chatgpt", f"Synthetic profile {n:04}", "cli") for n in range(1000)]
    window.model.sync(profiles)
    start = perf_counter()
    window.search.setText("profile 099")
    window.product_filter.setCurrentIndex(window.product_filter.findData("claude"))
    qtbot.wait(1)
    duration = perf_counter() - start
    record_property("filter_ms", duration * 1000)
    assert window.proxy.rowCount() == 5
    assert duration < .15


def test_late_discovery_does_not_replace_new_selection(window, qtbot):
    entered, release = Event(), Event()
    original, second = window.model.profiles
    def inspect(profile):
        if profile.id == original.id:
            entered.set()
            assert release.wait(5)
        return Availability(True, "Client available", f"/synthetic/{profile.name}")
    window.service.inspect = inspect
    window.select_id(original.id)
    try:
        qtbot.waitUntil(entered.is_set)
        window.select_id(second.id)
        qtbot.waitUntil(lambda: window.detail_badge.text() == "Available")
    finally:
        release.set()
    qtbot.waitUntil(lambda: not window.jobs)
    assert f"/synthetic/{second.name}" in window.detail_executable.value.full_text()
    assert f"/synthetic/{original.name}" not in window.detail_executable.value.full_text()


@pytest.mark.parametrize("found", [True, False], ids=["found", "missing"])
def test_browser_auto_detection_reports_result(window, qtbot, tmp_path, monkeypatch, found):
    browser = tmp_path / "synthetic Chromium.exe"
    browser.write_bytes(b"MZ")
    browser.chmod(0o700)
    window.store.save_browser(Path("/synthetic/old-browser.exe"))
    monkeypatch.setattr(launch, "browser_candidates", lambda: iter([browser] if found else []))
    window.show_settings()
    window.browser_reset.click()
    assert window.browser_status.isVisible()
    assert window.browser_status.text() == "Checking…"
    qtbot.waitUntil(lambda: not window.busy)
    assert window.store.browser() is None
    assert window.browser_status.text() == ("Found" if found else "Not found")
    assert window.browser_label.text().startswith("Automatic detection")
    assert (browser.name if found else "Install Google Chrome or Chromium") in window.browser_label.text()
    assert window.browser_label.toolTip() == (str(browser) if found else "")


def test_browser_setting_error_leaves_checkable_state(window, qtbot, monkeypatch):
    window.show_settings()
    window.store.clear_browser = Mock(side_effect=OSError("Synthetic settings write failed"))
    window.browser_reset.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.browser_status.text() == "Check failed"
    assert window.browser_reset.isEnabled()
    assert "Synthetic settings write failed" in window.error_message.text()


def test_close_stays_responsive_and_cancels_pending_discovery(window, qtbot):
    started, release = Event(), Event()
    queued, callbacks, ticks = [], [], []
    window.discovery.setMaxThreadCount(1)

    def inspect():
        started.set()
        assert release.wait(4)
        return "Late result"

    window.submit(inspect, callbacks.append, discovery=True)
    try:
        qtbot.waitUntil(started.is_set)
        window.submit(lambda: queued.append(True), callbacks.append, discovery=True)
        assert not window.close()
        assert window.isVisible()
        QTimer.singleShot(0, lambda: ticks.append(True))
        qtbot.waitUntil(lambda: bool(ticks))
    finally:
        release.set()

    qtbot.waitUntil(lambda: not window.isVisible())
    assert not window.close_timer.isActive()
    assert not window.jobs
    assert not queued and not callbacks


def test_empty_state_and_recoverable_error_stay_in_workspace(window, qtbot, monkeypatch):
    window.search.setText("No matching profile")
    assert window.empty_page.isVisible()
    assert not window.splitter.isVisible()
    assert window.reset_filters_button.isVisible()
    assert window.new_button.isVisible()
    assert not window.open_button.isVisible()
    window.reset_filters_button.click()
    assert window.splitter.isVisible()
    assert not window.reset_filters_button.isVisible()
    monkeypatch.setattr(ui.QMessageBox, "warning", lambda *a: pytest.fail("Routine errors must not open a modal"))
    window.show_settings()
    window.report_error(ValueError("Synthetic missing folder. Restore it and retry."))
    assert window.error_banner.isVisible()
    assert "Restore it" in window.error_message.text()


def test_five_second_operation_does_not_block_ui(window, qtbot):
    ticks = []
    timer = QTimer(window)
    timer.setInterval(50)
    timer.timeout.connect(lambda: ticks.append(True))
    timer.start()
    def operation():
        Event().wait(5)
    window.mutate("Synthetic five-second operation", operation, lambda _result: None)
    window.show_settings()
    qtbot.waitUntil(lambda: not window.busy, timeout=6500)
    timer.stop()
    assert len(ticks) >= 40
    assert window.pages.currentWidget() == window.settings_page


class AcceptingDialog:
    def __init__(self, *args):
        pass

    def exec(self):
        return ui.QDialog.DialogCode.Accepted

    def chosen(self):
        return ["mcp"]


def prepare_transfer(window, monkeypatch, free):
    monkeypatch.setattr(ui, "TransferDialog", AcceptingDialog)
    plan = Plan([Estimate("mcp", "MCP servers", 2, 2048)], [Volume(Path("D:/"), free, 1_000_000)])
    window.service.transfer_categories = Mock(return_value=[object()])
    window.service.transfer_plan = Mock(return_value=plan)
    window.service.transfer = Mock(return_value=Report())
    window.select_id(next(p.id for p in window.store.profiles() if p.service == "claude"))
    return plan


def test_transfer_shows_sizes_and_asks_before_copying(window, qtbot, monkeypatch):
    prepare_transfer(window, monkeypatch, free=50_000_000)
    shown = []

    def answer(box):
        shown.append(box.text())
        box.buttons()[0].click()

    monkeypatch.setattr(QMessageBox, "exec", answer)
    window.transfer_settings(ui.IMPORT)
    qtbot.waitUntil(lambda: window.service.transfer.called and not window.busy, timeout=5000)
    assert "Provider: Claude Code" in shown[0] and "MCP servers: 2 files, 2.0 KB" in shown[0]
    assert "47.7 MB free" in shown[0]
    assert window.service.transfer_plan.call_args.args[1:3] == (["mcp"], ui.IMPORT)


def test_transfer_declined_copies_nothing(window, qtbot, monkeypatch):
    prepare_transfer(window, monkeypatch, free=50_000_000)
    monkeypatch.setattr(QMessageBox, "exec", lambda box: box.buttons()[1].click())
    window.transfer_settings(ui.IMPORT)
    qtbot.waitUntil(lambda: window.service.transfer_plan.called and not window.busy, timeout=5000)
    assert not window.service.transfer.called


def test_transfer_is_blocked_when_the_disk_is_too_small(window, qtbot, monkeypatch):
    prepare_transfer(window, monkeypatch, free=1000)
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warned.append(args[2]))
    window.transfer_settings(ui.IMPORT)
    qtbot.waitUntil(lambda: bool(warned), timeout=5000)
    assert "1000 B free" in warned[0]
    assert not window.service.transfer.called


def test_badge_tone_follows_client_availability(window, qtbot):
    cli = next(p for p in window.model.profiles if p.mode == "cli")
    window.select_id(cli.id)
    qtbot.waitUntil(lambda: window.detail_badge.text() == "Available")
    assert window.detail_badge.property("tone") == "success"
    window.service.inspect = Mock(return_value=Availability(False, "Client not found", ""))
    window.service.invalidate()
    window.inspected_profile = None
    window.selection_changed()
    qtbot.waitUntil(lambda: window.detail_badge.text() == "Unavailable")
    assert window.detail_badge.property("tone") == "danger"


def test_experimental_badge_only_for_experimental_clients(window, qtbot):
    for service, mode in (("claude", "desktop"), ("chatgpt", "desktop"), ("gemini", "desktop"), ("gemini", "ide")):
        window.store.save(service, f"{service} {mode}", mode)
    window.store.save("gemini", "Antigravity CLI", "cli")
    window.refresh()
    for profile in window.model.profiles:
        window.select_id(profile.id)
        experimental = (profile.service, profile.mode) == ("gemini", "cli")
        assert window.detail_experimental.isHidden() is not experimental, (profile.service, profile.mode)


def test_more_menu_actions_track_the_selection(window, qtbot):
    window.table.clearSelection()
    window.selection_changed()
    assert not window.more_button.isEnabled()
    web = next(p for p in window.model.profiles if ui.TARGETS[p.service][p.mode].kind == "web")
    cli = next(p for p in window.model.profiles if p.mode == "cli")
    window.select_id(web.id)
    assert window.more_button.isEnabled() and window.refresh_action.isEnabled()
    assert not window.import_action.isEnabled() and not window.export_action.isEnabled()
    window.select_id(cli.id)
    assert window.import_action.isEnabled() and window.export_action.isEnabled()


def test_long_paths_are_shortened_but_keep_the_full_text(qtbot):
    path = "C:\\Users\\Someone\\AppData\\Local\\Vendor\\Application\\Sessions\\0123456789abcdef0123456789abcdef"
    shortened = ElidedLabel(path)
    qtbot.addWidget(shortened)
    shortened.resize(120, 20)
    shortened.show()
    assert shortened.full_text() == path and shortened.toolTip() == path
    assert shortened.text() != path and "\u2026" in shortened.text()


def test_busy_launch_shortcut_keeps_the_retry_mode(window, qtbot):
    window.last_login = True
    window.busy = True
    window.table.selectAll()
    window.launch()
    assert window.last_login is True
    window.busy = False


def test_retry_is_hidden_when_failed_profiles_are_removed(window, qtbot):
    window.last_failed = [window.model.profiles[0].id]
    window.retry_button.show()
    profile = window.model.profiles[0]
    window.store.delete(profile)
    window.removed(profile.id)
    assert window.last_failed == []
    assert not window.retry_button.isVisible()


def launched(profile):
    return OperationResult(profile.id, profile.name, True, "Launch requested. Verify the account in the client.")


@pytest.mark.parametrize("remaining", [[], [4242]])
def test_quit_clears_the_launch_message_unless_the_client_stays_open(window, qtbot, remaining):
    window.resize(760, 560)
    profile = window.model.profiles[0]
    window.select_id(profile.id)
    window.show_details()
    window.launch_finished([launched(profile)])
    assert window.details_result_scroll.isVisible()
    window.service.quit_profile = lambda _profile: remaining
    window.quit_client()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.details_result_scroll.isVisible() == bool(remaining)
    window.show_profiles()
    assert window.result_scroll.isVisible() == bool(remaining)
    assert ("Launch requested" in window.result_text.text()) == bool(remaining)


def test_a_failed_quit_keeps_the_launch_message(window, qtbot, monkeypatch):
    profile = window.model.profiles[0]
    window.select_id(profile.id)
    window.launch_finished([launched(profile)])
    monkeypatch.setattr(window, "report_error", lambda _error: None)
    window.service.quit_profile = Mock(side_effect=OSError("synthetic"))
    window.quit_client()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.result_scroll.isVisible() and "Launch requested" in window.result_text.text()


def test_remove_clears_only_the_launch_entry_of_that_profile(window, qtbot, monkeypatch):
    first, second = window.model.profiles
    window.report_error("Synthetic earlier failure")
    window.launch_finished([launched(first),
                            OperationResult(second.id, second.name, False, "Synthetic failure", "Try again")])
    window.select_id(first.id)
    monkeypatch.setattr(ui.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.remove_profile()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.result_text.text() == f"{second.name}: Synthetic failure\nTry again"
    assert window.result_scroll.isVisible() and window.retry_button.isVisible()
    assert not window.error_banner.isVisible()
    window.removed(second.id)
    assert not window.result_scroll.isVisible() and not window.retry_button.isVisible()


def test_quit_keeps_a_transfer_report(window, qtbot):
    profile = window.model.profiles[0]
    window.select_id(profile.id)
    window.launch_finished([launched(profile)])
    window.transfer_finished(SimpleNamespace(summary=lambda: "3 files copied", conflicts=[], errors=[], cancelled=False))
    window.service.quit_profile = lambda _profile: []
    window.quit_client()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.result_text.text() == "3 files copied" and window.result_scroll.isVisible()


@pytest.mark.parametrize("errors, cancelled, message", [
    ([], False, "Transfer finished. Restart the client to see the changes."),
    (["a: locked"], False, "Transfer finished with 1 error. See the result."),
    ([], True, "Transfer cancelled. Files already copied were kept."),
])
def test_transfer_outcome_is_named_and_shown_on_the_details_page(window, errors, cancelled, message):
    window.select_id(window.model.profiles[0].id)
    window.show_details()
    window.transfer_finished(Report(errors=errors, cancelled=cancelled))
    assert window.statusBar().currentMessage() == message
    assert window.details_result_scroll.isVisible() and "added" in window.details_result.text()


def test_closing_the_window_asks_before_it_discards_a_draft(window, monkeypatch):
    window.new_profile()
    window.editor.name.setText("Draft")
    answer = [QMessageBox.StandardButton.Cancel]
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: answer[0])
    assert not window.close()
    assert window.isVisible() and not window.closing and window.editor.name.text() == "Draft"
    answer[0] = QMessageBox.StandardButton.Discard
    window.close()
    assert window.closing


def test_editor_draft_is_kept_until_discard_is_confirmed(window, qtbot, monkeypatch):
    window.new_profile()
    window.editor.name.setText("Draft")
    answer = [QMessageBox.StandardButton.Cancel]
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: answer[0])
    window.focus_search()
    assert window.pages.currentWidget() == window.editor
    assert window.editor.name.text() == "Draft"
    answer[0] = QMessageBox.StandardButton.Discard
    window.show_profiles()
    assert window.pages.currentWidget() == window.profiles_page


@pytest.mark.parametrize("size", [(760, 560), (1220, 790), (1700, 1000)])
def test_the_client_note_is_never_cut_off(window, qtbot, size):
    window.resize(*size)
    window.new_profile()
    editor = window.editor
    for product in range(editor.product.count()):
        editor.product.setCurrentIndex(product)
        for client in [*range(editor.target.count()), 0]:
            editor.target.setCurrentIndex(client)
            qtbot.wait(10)
            needed = editor.hint.fontMetrics().boundingRect(
                0, 0, editor.hint.width(), 1000, Qt.TextFlag.TextWordWrap, editor.hint.text()).height()
            assert needed <= editor.hint.height() < needed + editor.hint.fontMetrics().height()
            note = editor.hint.geometry().translated(editor.hint.parentWidget().pos())
            assert note.bottom() < editor.name.geometry().top()


def test_the_client_note_is_whole_when_the_form_first_appears(window):
    window.resize(1360, 700)
    window.new_profile()
    editor = window.editor
    editor.product.setCurrentIndex(editor.product.findData("claude"))
    editor.target.setCurrentIndex(editor.target.findData("desktop"))
    QCoreApplication.processEvents()  # One pass only: a later one would hide a first frame that cuts the note.
    note = editor.hint
    assert note.height() > note.fontMetrics().height() * 1.5  # The text needs two lines.
    assert note.geometry().bottom() < note.parentWidget().height()


def test_saved_profile_is_selected_after_find_and_new(window, qtbot):
    window.focus_search()
    window.new_profile()
    window.editor.name.setText("Fresh")
    window.editor.save_button.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert window.selected() is not None and window.selected().name == "Fresh"
    assert window.open_button.isEnabled()


def test_multiple_selection_keeps_open_selected_and_skips_details(window):
    window.resize(760, 560)
    window.show_profiles()
    window.table.selectAll()
    assert window.open_button.text() == "Open selected"
    assert window.open_button.isEnabled()
    assert not window.details_button.isEnabled()
    window.show_details()
    assert window.pages.currentWidget() == window.profiles_page


def test_compact_details_shows_sign_in_failure_and_retry(window, qtbot):
    window.resize(760, 560)
    profile = window.model.profiles[0]
    window.select_id(profile.id)
    window.show_details()
    calls = []
    def launch(selected, login):
        calls.append(login)
        return [OperationResult(p.id, p.name, False, "Synthetic sign-in failure", "Try again") for p in selected]
    window.service.launch = launch
    window.launch(login=True)
    qtbot.waitUntil(lambda: not window.busy)
    assert window.pages.currentWidget() == window.details_page
    assert "Synthetic sign-in failure" in window.details_result.text()
    assert window.details_retry.isVisible() and window.details_retry.isEnabled()
    window.details_retry.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert calls == [True, True]


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_settings_scrolls_with_error_banner_at_minimum_size(window, theme):
    window.resize(760, 560)
    window.theme = "Light" if theme == "light" else "Dark"
    window.apply_appearance()
    window.show_settings()
    window.report_error(OSError("Synthetic " + "long recovery guidance " * 20))
    assert isinstance(window.settings_page, ui.QScrollArea)
    assert window.settings_page.horizontalScrollBar().maximum() == 0


def test_theme_selector_reverts_when_saving_fails(window, monkeypatch):
    window.show_settings()
    monkeypatch.setattr(window.store, "save_setting", Mock(side_effect=OSError("Synthetic write failure")))
    window.theme_combo.setCurrentText("Light")
    assert window.theme_combo.currentText() == window.theme
    assert "Synthetic write failure" in window.error_message.text()


def test_text_file_with_exe_suffix_is_not_an_executable(tmp_path, monkeypatch):
    fake, real = tmp_path / "fake.exe", tmp_path / "real.exe"
    fake.write_text("not a program")
    real.write_bytes(b"MZ\x90\x00")
    script = tmp_path / "client.cmd"
    script.write_text("@echo off")
    for path in (fake, real, script):
        path.chmod(0o700)
    monkeypatch.setattr(launch.sys, "platform", "win32")
    assert not launch.executable(fake)
    assert launch.executable(real)
    assert launch.executable(script)


class FakeRelay:
    """Records arming without opening a local socket or touching the registry."""

    def __init__(self, *args):
        self.armed = []
        self.cleanup = None

    def start(self):
        return True

    def release_if_idle(self):
        pass

    def arm(self, profile_id, cleanup=None):
        self.armed.append(profile_id)
        self.cleanup = cleanup
        return True

    def close(self):
        pass


def saved(window, *args):
    return window.store.profile(window.store.save(*args))


def sign_in_result(profile, **fields):
    return OperationResult(profile.id, profile.name, True, "Sign-in requested.", **fields)


@pytest.fixture
def windows_sign_in(window, monkeypatch):
    """A Launcher that behaves as on Windows, with the handler and the relays replaced by fakes."""
    calls = SimpleNamespace(default_apps=[], created=[])
    monkeypatch.setattr(ui, "sys", SimpleNamespace(platform="win32", argv=[]))
    monkeypatch.setattr(ui, "ClaudeSignInRelay", FakeRelay)
    monkeypatch.setattr(codex_links, "CodexSignInRelay", FakeRelay)
    monkeypatch.setattr(ui, "server_name", lambda: "claude-test")
    monkeypatch.setattr(codex_links, "server_name", lambda: "codex-test")
    monkeypatch.setattr(ui.claude_links, "registered", lambda _name: False)
    monkeypatch.setattr(codex_links, "registered", lambda _name: False)
    monkeypatch.setattr(ui.claude_links, "ensure_handler", lambda: calls.created.append("claude") or True)
    monkeypatch.setattr(codex_links, "ensure_handler", lambda: calls.created.append("codex") or True)
    monkeypatch.setattr(ui.claude_links, "refresh_handler_command", lambda: None)
    monkeypatch.setattr(codex_links, "refresh_handler_command", lambda: None)
    monkeypatch.setattr(ui, "handler_selected", lambda: False)
    monkeypatch.setattr(codex_links, "handler_selected", lambda: False)
    monkeypatch.setattr(ui.claude_links, "open_default_apps", lambda: calls.default_apps.append("claude"))
    monkeypatch.setattr(codex_links, "open_default_apps", lambda: calls.default_apps.append("codex"))
    return calls


def test_claude_sign_in_arms_the_relay_and_points_to_default_apps(window, windows_sign_in):
    profile = saved(window, "claude", "Desktop account", "desktop")
    window.launch_finished([sign_in_result(profile)], claude_sign_in=True, login=True)
    assert window.claude_relay.armed == [profile.id]
    assert window.store.setting(ui.LINK_HANDLERS_SETTING) == "claude"
    assert windows_sign_in.default_apps == ["claude"]
    assert "CLAUDE link type" in window.result_text.text()
    assert window.codex_relay is None


def test_codex_sign_in_arms_the_relay_and_points_to_default_apps(window, windows_sign_in):
    profile = saved(window, "chatgpt", "Codex account", "desktop")
    window.launch_finished([sign_in_result(profile)], login=True)
    assert window.codex_relay.armed == [profile.id]
    assert window.store.setting(ui.LINK_HANDLERS_SETTING) == "codex"
    assert windows_sign_in.default_apps == ["codex"]
    assert "CODEX and CHATGPT link types" in window.result_text.text()
    assert window.claude_relay is None


def test_selected_handler_skips_the_default_apps_hint(window, windows_sign_in, monkeypatch):
    monkeypatch.setattr(codex_links, "handler_selected", lambda: True)
    profile = saved(window, "chatgpt", "Codex account", "desktop")
    window.launch_finished([sign_in_result(profile)], login=True)
    assert window.codex_relay.armed == [profile.id]
    assert windows_sign_in.default_apps == []
    assert "Default apps" not in window.result_text.text()


class LockedRelay(FakeRelay):
    """Another Hub holds the relay lock."""

    def start(self):
        return False


class BrokenRelay(FakeRelay):
    def arm(self, profile_id, cleanup=None):
        raise OSError("socket")


@pytest.mark.parametrize("relay, touched", [(LockedRelay, []), (BrokenRelay, ["claude", "codex"])])
def test_an_unarmed_sign_in_leaves_no_handler_of_its_own(window, windows_sign_in, monkeypatch, relay, touched):
    removed = []
    monkeypatch.setattr(ui, "ClaudeSignInRelay", relay)
    monkeypatch.setattr(codex_links, "CodexSignInRelay", relay)
    monkeypatch.setattr(ui.claude_links, "unregister_handler", lambda: removed.append("claude"))
    monkeypatch.setattr(codex_links, "unregister_handler", lambda: removed.append("codex"))
    claude = saved(window, "claude", "Desktop account", "desktop")
    window.launch_finished([sign_in_result(claude)], claude_sign_in=True)
    codex = saved(window, "chatgpt", "Codex account", "desktop")
    window.launch_finished([sign_in_result(codex)], login=True)
    assert windows_sign_in.created == removed == touched
    assert windows_sign_in.default_apps == []
    assert "Default apps" not in window.result_text.text()


def test_an_existing_handler_is_kept_when_arming_fails(window, windows_sign_in, monkeypatch):
    removed = []
    monkeypatch.setattr(ui, "ClaudeSignInRelay", LockedRelay)
    monkeypatch.setattr(ui.claude_links, "ensure_handler", lambda: False)
    monkeypatch.setattr(ui.claude_links, "unregister_handler", lambda: removed.append("claude"))
    profile = saved(window, "claude", "Desktop account", "desktop")
    window.launch_finished([sign_in_result(profile)], claude_sign_in=True)
    assert removed == []


def test_other_launches_arm_no_relay(window, windows_sign_in):
    cli = saved(window, "claude", "Terminal account", "cli")
    window.launch_finished([sign_in_result(cli)], login=True)
    plain = saved(window, "chatgpt", "Plain launch", "desktop")
    window.launch_finished([sign_in_result(plain)], login=False)
    assert window.claude_relay is None and window.codex_relay is None
    assert windows_sign_in.created == []


def running_result(profile):
    return OperationResult(profile.id, profile.name, False, "Already running.", processes=((4242, "Codex.exe"),))


def test_running_client_lists_processes_and_closes_only_after_yes(window, qtbot, monkeypatch):
    profile = saved(window, "chatgpt", "Codex account", "desktop")
    asked = []

    def question(_parent, title, text, *_buttons):
        asked.append(text)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(ui.QMessageBox, "question", question)
    window.service.close_client = Mock(return_value=[4242])
    window.service.launch = Mock(return_value=[sign_in_result(profile)])
    window.launch_finished([running_result(profile)], login=True)
    qtbot.waitUntil(lambda: window.service.launch.called and not window.busy, timeout=5000)
    assert "Codex.exe (PID 4242)" in asked[0] and "Unsaved work" in asked[0]
    window.service.close_client.assert_called_once_with(profile)
    assert window.service.launch.call_args.args[1] is True


def test_running_client_cancel_closes_nothing(window, qtbot, monkeypatch):
    profile = saved(window, "chatgpt", "Codex account", "desktop")
    monkeypatch.setattr(ui.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Cancel)
    window.service.close_client = Mock()
    window.service.launch = Mock()
    window.launch_finished([running_result(profile)], login=True)
    assert not window.busy
    assert not window.service.close_client.called and not window.service.launch.called


@pytest.mark.parametrize("direction", [ui.IMPORT, ui.EXPORT])
def test_transfer_with_a_running_client_offers_to_close_and_does_not_copy(window, qtbot, monkeypatch, direction):
    prepare_transfer(window, monkeypatch, free=50_000_000)
    window.service.transfer_plan = Mock(side_effect=ClientRunningError("Client running.", [(4242, "Claude.exe")]))
    asked = []
    monkeypatch.setattr(ui.QMessageBox, "question",
                        lambda _p, _t, text, *_b: asked.append(text) or QMessageBox.StandardButton.Cancel)
    window.transfer_settings(direction)
    qtbot.waitUntil(lambda: bool(asked) and not window.busy, timeout=5000)
    assert "Claude.exe (PID 4242)" in asked[0]
    assert not window.service.transfer.called


def test_transfer_closes_the_client_after_yes_and_asks_to_start_again(window, qtbot, monkeypatch):
    prepare_transfer(window, monkeypatch, free=50_000_000)
    window.service.transfer_plan = Mock(side_effect=ClientRunningError("Client running.", [(4242, "Claude.exe")]))
    window.service.close_client = Mock(return_value=[4242])
    monkeypatch.setattr(ui.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.transfer_settings(ui.IMPORT)
    qtbot.waitUntil(lambda: window.service.close_client.called and not window.busy, timeout=5000)
    assert "Start the transfer again" in window.statusBar().currentMessage()
    assert not window.service.transfer.called


def test_restore_links_removes_hub_handlers_and_opens_default_apps(window, qtbot, monkeypatch):
    calls = []
    monkeypatch.setattr(ui.claude_links, "unregister_handler", lambda: calls.append("claude"))
    monkeypatch.setattr(ui.codex_links, "unregister_handler", lambda: calls.append("codex"))
    monkeypatch.setattr(ui.claude_links, "open_default_apps_page", lambda: calls.append("settings"))
    window.restore_links_button.setEnabled(True)

    qtbot.mouseClick(window.restore_links_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.busy)

    assert calls == ["claude", "codex", "settings"]
    assert "Hub entries removed" in window.statusBar().currentMessage()


def test_restore_links_reports_errors(window, qtbot, monkeypatch):
    def fail():
        raise OSError("registry locked")

    monkeypatch.setattr(ui.claude_links, "unregister_handler", fail)
    window.restore_links_button.setEnabled(True)

    qtbot.mouseClick(window.restore_links_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.busy)

    assert "registry locked" in window.error_message.text()


def test_text_and_fixed_sizes_follow_a_larger_system_font(qapp):
    from PySide6.QtGui import QFont
    from profile_switch import qt_support
    original = QFont(qapp.font())
    try:
        qapp.setFont(QFont(original.family(), 21))
        qt_support.apply_theme(qapp, "Dark")
        assert qt_support.THEME["scale"] == 2.0
        assert qt_support.scaled(166) == 332
        assert "font-size: 21.0pt" in qapp.styleSheet() and "min-height: 56px" in qapp.styleSheet()
        qapp.setFont(QFont(original.family(), 8))
        qt_support.apply_theme(qapp, "Dark")
        assert qt_support.THEME["scale"] == 1.0 and qt_support.scaled(166) == 166
    finally:
        qapp.setFont(original)
        qt_support.apply_theme(qapp, "System")


@pytest.mark.parametrize("points", [None, 21])
@pytest.mark.parametrize("screen", [(800, 800), (1024, 500), (3840, 2080)])
def test_transfer_warning_can_be_read_on_any_screen(window, qtbot, qapp, monkeypatch, screen, points):
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QLabel, QScrollArea
    from profile_switch import qt_support, ui_transfer
    from profile_switch.transfer import Category
    original = QFont(qapp.font())
    available = QRect(0, 0, *screen)
    monkeypatch.setattr(window, "screen", lambda: SimpleNamespace(availableGeometry=lambda: available))
    found = [Category(f"key{number}", "Skills, agents, commands and plugins", ()) for number in range(6)]
    try:
        if points:
            qapp.setFont(QFont(original.family(), points))
        qt_support.apply_theme(qapp, "Dark")
        dialog = ui_transfer.TransferDialog(window, window.store.profiles()[0], found, ui.IMPORT)
        qtbot.addWidget(dialog)
        dialog.show()
        qtbot.wait(20)
        warning = next(item for item in dialog.findChildren(QLabel) if item.text() == ui_transfer.DISCLAIMER)
        assert warning.height() >= warning.heightForWidth(warning.width())  # No line is cut off.
        assert dialog.height() < available.height()
        for widget in (dialog.agree, dialog.start):
            assert dialog.rect().contains(QRect(widget.mapTo(dialog, widget.rect().topLeft()), widget.size()))
        scroll = dialog.findChild(QScrollArea)
        bar = scroll.verticalScrollBar()
        if screen != (800, 800):  # Whether everything fits there depends on the fonts of the system.
            assert (bar.maximum() == 0) == (screen == (3840, 2080))
        assert points or scroll.horizontalScrollBar().maximum() == 0
        assert dialog.boxes[0].hasFocus()
        bar.setValue(bar.maximum())
        end = warning.mapTo(scroll.viewport(), warning.rect().bottomLeft()).y()
        assert end <= scroll.viewport().height()
    finally:
        qapp.setFont(original)
        qt_support.apply_theme(qapp, "System")


def test_inspector_badges_wrap_and_nothing_is_clipped(window, qtbot):
    from PySide6.QtCore import QPoint
    window.resize(1100, 600)
    identifier = window.model.profiles[0].id
    window.select_id(identifier)
    qtbot.waitUntil(lambda: window.inspector.isVisible() and window.selected() is not None)
    window.inspection_finished(window.inspect_generation, Availability(True, "ok", "/synthetic/client"))
    # The startup probe would hide a Running badge that is only forced visible, so let the probe report it.
    qtbot.waitUntil(lambda: not window.running_probe)
    window.service.running_profiles = Mock(return_value={identifier})
    window.refresh_running()
    qtbot.waitUntil(lambda: window.detail_running.isVisible())
    badges = (window.detail_badge, window.detail_running, window.detail_experimental)
    window.detail_experimental.show()
    window.detail_folder.set_value("D:/synthetic/AppData/Local/AIProfileHub/sessions/" + "a" * 32)
    # As wide as the badges without gaps and margins, so they cannot share a row with any system font.
    window.inspector.setFixedWidth(sum(badge.sizeHint().width() for badge in badges))
    qtbot.wait(50)
    width = window.inspector.width()
    for widget in (window.detail_badge, window.detail_running, window.detail_experimental,
                   window.detail_folder.copy_button):
        right = widget.mapTo(window.inspector, QPoint(widget.width(), 0)).x()
        assert right <= width, f"{widget.text()} is clipped at {right} of {width}"
    rows = {widget.mapTo(window.inspector, QPoint(0, 0)).y() for widget in
            (window.detail_badge, window.detail_running, window.detail_experimental)}
    assert all(badge.isVisible() for badge in badges)
    assert len(rows) > 1


@pytest.mark.parametrize("column", [0, 2])
def test_the_current_row_bar_is_repainted_whichever_column_was_clicked(window, qtbot, column):
    from PySide6.QtCore import QEvent, QItemSelectionModel, QObject
    from PySide6.QtGui import QRegion

    class Paints(QObject):
        region = QRegion()

        def eventFilter(self, _watched, event):
            if event.type() == QEvent.Type.Paint:
                self.region = self.region.united(event.region())
            return False

    table, paints = window.table, Paints()
    clicked = table.visualRect(window.proxy.index(0, column)).center()
    qtbot.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=clicked)
    qtbot.wait(50)
    table.viewport().installEventFilter(paints)
    # What Ctrl+Down does. A simulated Ctrl would stay pressed for Qt in the tests that follow.
    table.selectionModel().setCurrentIndex(window.proxy.index(1, column), QItemSelectionModel.SelectionFlag.NoUpdate)
    bars = [table.visualRect(window.proxy.index(row, 0)).center() for row in (0, 1)]
    qtbot.waitUntil(lambda: all(paints.region.contains(point) for point in bars))


@pytest.mark.parametrize("entries", [["System", "Light", "Dark"], ["All products", "Claude Code", "Codex", "Gemini"]])
def test_open_lists_show_every_entry(qapp, qtbot, entries):
    from PySide6.QtWidgets import QComboBox
    from profile_switch import qt_support
    qt_support.apply_theme(qapp, "Dark")
    try:
        combo = QComboBox()
        qtbot.addWidget(combo)
        combo.addItems(entries)
        with qtbot.waitExposed(combo):
            combo.show()
        qtbot.wait(50)  # The popup of the Fusion style is too short only once the field has been drawn.
        combo.showPopup()
        view = combo.view()
        qtbot.waitUntil(view.isVisible)
        qtbot.wait(50)
        assert view.viewport().height() >= sum(view.sizeHintForRow(row) for row in range(combo.count()))
        assert view.verticalScrollBar().maximum() == 0
        combo.hidePopup()
    finally:
        qt_support.apply_theme(qapp, "System")


def test_actions_stay_disabled_until_startup_checks_finish(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(services, "process_arguments", lambda: "")
    store = Store(tmp_path / "synthetic data")
    store.save("claude", "Editorial review", "web")
    service = ProfileService(store)
    service.inspect = Mock(return_value=Availability(True, "Synthetic client available", "/synthetic/client"))
    widget = ui.Launcher(store, service, startup_delay_ms=300)
    qtbot.addWidget(widget)
    widget.show()
    widget.select_id(store.profiles()[0].id)
    assert widget.starting and not widget.open_button.isEnabled()
    widget.launch()
    assert not widget.busy
    qtbot.waitUntil(lambda: not widget.starting, timeout=3000)
    assert widget.open_button.isEnabled()
    qtbot.waitUntil(lambda: not widget.busy and not widget.jobs)


def test_theme_arrow_is_cached_in_the_private_data_folder(qapp):
    path = Path(combo_arrow("#123456"))
    assert path.is_file() and path.parent == data_root() / "cache"


class ListeningRelay(FakeRelay):
    def __init__(self, *args):
        super().__init__(*args)
        self.forward, self.route = args[2], args[3]
        self.listening = False

    def listen(self):
        self.listening = True
        return True


def test_link_routing_registers_handlers_while_hub_is_open(window, windows_sign_in, monkeypatch):
    removed = []
    monkeypatch.setattr(ui, "ClaudeSignInRelay", ListeningRelay)
    monkeypatch.setattr(codex_links, "CodexSignInRelay", ListeningRelay)
    monkeypatch.setattr(ui.claude_links, "unregister_handler", lambda: removed.append("claude"))
    monkeypatch.setattr(codex_links, "unregister_handler", lambda: removed.append("codex"))
    window.start_link_routing()
    assert window.claude_relay.listening and window.codex_relay.listening
    assert "Default apps" in window.statusBar().currentMessage()
    assert window.store.setting(ui.LINK_HANDLERS_SETTING) == "claude,codex"
    window.close()
    assert removed == ["claude", "codex"] and window.store.setting(ui.LINK_HANDLERS_SETTING) == ""


def test_link_routing_keeps_a_handler_it_did_not_register(window, windows_sign_in, monkeypatch):
    removed = []
    monkeypatch.setattr(ui, "ClaudeSignInRelay", ListeningRelay)
    monkeypatch.setattr(codex_links, "CodexSignInRelay", ListeningRelay)
    monkeypatch.setattr(ui.claude_links, "ensure_handler", lambda: False)
    monkeypatch.setattr(codex_links, "ensure_handler", lambda: False)
    monkeypatch.setattr(ui.claude_links, "unregister_handler", lambda: removed.append("claude"))
    monkeypatch.setattr(codex_links, "unregister_handler", lambda: removed.append("codex"))
    # A Hub that crashed left its Codex handler behind; this start owns it again.
    window.store.save_setting(ui.LINK_HANDLERS_SETTING, "codex")
    window.start_link_routing()
    window.stop_link_routing()
    assert removed == ["codex"]


def test_a_link_goes_to_the_only_running_profile(window, qtbot, monkeypatch):
    work = saved(window, "claude", "Work desktop", "desktop")
    saved(window, "claude", "Personal desktop", "desktop")
    codex = saved(window, "chatgpt", "Codex desktop", "desktop")
    sent = []
    monkeypatch.setattr(ui, "forward_profile_link", lambda store, profile_id, link: sent.append((profile_id, link)))
    window.service.running_profiles = lambda profiles, **_: {work.id, codex.id}
    answers = []
    window.route_link("claude", "claude://claude.ai/connector", lambda result: answers.append(result) or True)
    qtbot.waitUntil(lambda: sent == [(work.id, "claude://claude.ai/connector")])
    window.service.running_profiles = lambda profiles, **_: set()
    window.route_link("claude", "claude://claude.ai/connector", lambda result: answers.append(result))
    qtbot.waitUntil(lambda: answers == [b"routed", b"fallback"])


def test_several_running_profiles_ask_which_one_gets_the_link(window, qtbot, monkeypatch):
    work = saved(window, "claude", "Work desktop", "desktop")
    personal = saved(window, "claude", "Personal desktop", "desktop")
    sent, asked = [], []
    monkeypatch.setattr(ui, "forward_profile_link", lambda store, profile_id, link: sent.append(profile_id))
    window.service.running_profiles = lambda profiles, **_: {work.id, personal.id}
    answers = [("Work desktop", True), ("", False)]
    monkeypatch.setattr(ui.QInputDialog, "getItem",
                        lambda parent, title, text, items, *rest: asked.append(items) or answers.pop(0))
    window.route_link("claude", "claude://claude.ai/connector", lambda result: result == b"routed")
    qtbot.waitUntil(lambda: sent == [work.id])
    window.route_link("claude", "claude://claude.ai/connector", lambda result: result == b"routed")
    qtbot.waitUntil(lambda: not answers)
    assert sent == [work.id] and "not opened" in window.statusBar().currentMessage()
    assert sorted(asked[0]) == ["Personal desktop", "Work desktop"]


@pytest.mark.parametrize("error", [OSError("denied"), subprocess.TimeoutExpired("powershell", 12)])
def test_a_link_is_not_opened_when_the_process_list_cannot_be_read(window, qtbot, monkeypatch, error):
    saved(window, "claude", "Work desktop", "desktop")
    sent, answers = [], []
    monkeypatch.setattr(ui, "forward_profile_link", lambda store, profile_id, link: sent.append(profile_id))

    def denied():
        raise error

    monkeypatch.setattr(services, "process_arguments", denied)
    window.route_link("claude", "claude://claude.ai/connector", lambda result: answers.append(result))
    qtbot.waitUntil(lambda: bool(answers))
    assert answers == [b"failed"] and not sent


@pytest.fixture
def slow_check(window, qtbot, tmp_path, monkeypatch):
    """A window with the real Claude relay and one running profile, whose check waits for `release`."""
    monkeypatch.setattr(ui.claude_links, "data_root", lambda: tmp_path)
    monkeypatch.setattr(ui, "server_name", lambda: "hub-test-" + uuid4().hex)  # macOS limits a socket path to 104 bytes.
    qtbot.waitUntil(lambda: not window.jobs)
    window.running_timer.stop()
    work = saved(window, "claude", "Work desktop", "desktop")
    case = SimpleNamespace(work=work, sent=[], started=Semaphore(0), release=Event(), result={work.id}, threads=[],
                           clients=[])
    monkeypatch.setattr(ui, "forward_profile_link", lambda store, profile_id, link: case.sent.append((profile_id, link)))

    def check(_profiles, **_):
        case.threads.append(get_ident())
        case.started.release()
        assert case.release.wait(10)
        if isinstance(case.result, Exception):
            raise case.result
        return case.result

    def send(link):
        client = QLocalSocket()
        case.clients.append(client)
        client.connectToServer(window.claude_relay.name)
        assert client.waitForConnected(1000)
        client.write(link.encode() + b"\n")
        return client

    window.service.running_profiles = check
    case.send = send
    assert window.link_relay("claude").listen()
    yield case
    case.release.set()
    window.claude_relay.close()
    for client in case.clients:
        client.abort()


def link_answer(qtbot, client):
    qtbot.waitUntil(client.canReadLine)
    return bytes(client.readAll())


@pytest.mark.parametrize("outcome", ["routed", "fallback", "failed"])
def test_the_window_stays_responsive_while_a_link_is_checked(window, qtbot, slow_check, outcome):
    slow_check.result = {"routed": {slow_check.work.id}, "fallback": set(), "failed": RuntimeError("probe")}[outcome]
    ticks = []
    client = slow_check.send("claude://claude.ai/connector")
    qtbot.waitUntil(lambda: slow_check.started.acquire(blocking=False))
    QTimer.singleShot(0, lambda: ticks.append(True))
    qtbot.waitUntil(lambda: bool(ticks))
    assert get_ident() not in slow_check.threads
    assert not client.bytesAvailable() and not slow_check.sent
    slow_check.release.set()
    assert link_answer(qtbot, client) == outcome.encode() + b"\n"
    qtbot.waitUntil(lambda: not window.jobs)
    expected = [(slow_check.work.id, "claude://claude.ai/connector")] if outcome == "routed" else []
    qtbot.waitUntil(lambda: slow_check.sent == expected)


def test_two_links_are_checked_while_an_operation_runs(window, qtbot, slow_check):
    operation = Event()
    window.mutate("Working", lambda: operation.wait(10), lambda _result: None)
    try:
        links = ["claude://claude.ai/one", "claude://claude.ai/two"]
        clients = [slow_check.send(link) for link in links]
        for _link in links:
            qtbot.waitUntil(lambda: slow_check.started.acquire(blocking=False))
        slow_check.release.set()
        assert [link_answer(qtbot, client) for client in clients] == [b"routed\n"] * 2
        qtbot.waitUntil(lambda: sorted(link for _id, link in slow_check.sent) == links)
        assert window.busy
    finally:
        operation.set()
    qtbot.waitUntil(lambda: not window.busy)  # A busy window refuses to close at teardown.


def test_a_pending_sign_in_is_forwarded_without_a_check(window, qtbot, slow_check):
    link = "claude://login/google-auth?code=synthetic&hop_nonce=synthetic"
    assert window.claude_relay.arm("signing-in")
    assert link_answer(qtbot, slow_check.send(link)) == b"routed\n"
    assert slow_check.sent == [("signing-in", link)] and not slow_check.threads


def test_a_helper_that_leaves_during_the_check_gets_no_delivery(window, qtbot, slow_check):
    client = slow_check.send("claude://claude.ai/connector")
    qtbot.waitUntil(lambda: slow_check.started.acquire(blocking=False))
    deliver = window.deliver_link = Mock()
    client.abort()
    qtbot.waitUntil(lambda: not window.claude_relay.waiting)
    slow_check.release.set()
    qtbot.waitUntil(lambda: not window.jobs)
    qtbot.wait(0)
    deliver.assert_not_called()


def test_closing_hub_during_the_check_fails_the_link(window, qtbot, slow_check, monkeypatch):
    monkeypatch.setattr(window, "stop_link_routing", lambda: None)
    deliver = window.deliver_link = Mock()
    client = slow_check.send("claude://claude.ai/connector")
    qtbot.waitUntil(lambda: slow_check.started.acquire(blocking=False))
    assert not window.close()  # Waits for the running check without blocking the window.
    assert link_answer(qtbot, client) == b"failed\n"
    slow_check.release.set()
    qtbot.waitUntil(lambda: not window.isVisible())
    deliver.assert_not_called()


@pytest.fixture
def hubs(window, qtbot, tmp_path, monkeypatch):
    """Hub windows that share one store, one fake registry and the real relays under names of their own."""
    names = {key: f"hub-test-{key}-{uuid4().hex}" for key in ("claude", "codex")}  # Short for macOS.
    case = SimpleNamespace(registry=set(), changes=[], refreshed=[], logged=[], names=names, store=window.store, clients=[])
    monkeypatch.setattr(ui, "sys", SimpleNamespace(platform="win32", argv=[]))
    monkeypatch.setattr(ui.claude_links, "data_root", lambda: tmp_path)
    monkeypatch.setattr(ui, "log_event", case.logged.append)
    monkeypatch.setattr(ui, "server_name", lambda: names["claude"])
    monkeypatch.setattr(codex_links, "server_name", lambda: names["codex"])
    monkeypatch.setattr(ui, "handler_selected", lambda: False)
    monkeypatch.setattr(codex_links, "handler_selected", lambda: False)

    def fake_registry(key, module):
        def register(open_settings=True):
            case.changes.append(f"+{key}")
            case.registry.add(key)

        def unregister():
            case.changes.append(f"-{key}")
            case.registry.discard(key)

        monkeypatch.setattr(module, "registered", lambda _name: key in case.registry)
        monkeypatch.setattr(module, "register_handler", register)
        monkeypatch.setattr(module, "unregister_handler", unregister)
        monkeypatch.setattr(module, "refresh_handler_command", lambda: case.refreshed.append(key))
        monkeypatch.setattr(module, "open_default_apps", lambda: None)

    fake_registry("claude", ui.claude_links)
    fake_registry("codex", codex_links)
    monkeypatch.setattr(ui.claude_links, "open_default_apps_page", lambda: None)
    opened = []

    def open_window(start=True):
        service = ProfileService(case.store)
        service.inspect = Mock(return_value=Availability(True, "Synthetic client available", "/synthetic/client"))
        service.running_profiles = lambda profiles: set()
        widget = ui.Launcher(case.store, service)
        opened.append(widget)
        qtbot.addWidget(widget)
        widget.show()
        if start:
            widget.start_link_routing()
        return widget

    def close(widget):
        qtbot.waitUntil(lambda: not widget.busy and not widget.jobs)
        assert widget.close()

    case.open, case.close = open_window, close
    case.created = lambda: case.store.setting(ui.LINK_HANDLERS_SETTING)
    case.restored = lambda: bool(case.store.setting(ui.LINKS_RESTORED_SETTING))
    yield case
    for client in case.clients:
        client.abort()
    for widget in opened:
        qtbot.waitUntil(lambda widget=widget: not widget.busy)
        widget.close()


def test_a_second_window_leaves_the_link_handlers_of_the_first(hubs):
    first = hubs.open()
    assert hubs.registry == {"claude", "codex"}
    second = hubs.open()
    assert hubs.changes == ["+claude", "+codex"] and hubs.created() == "claude,codex"
    assert first.claude_relay.persistent and first.codex_relay.persistent
    hubs.close(second)
    assert hubs.registry == {"claude", "codex"} and hubs.created() == "claude,codex"


def test_another_window_takes_over_after_a_close(hubs, qtbot):
    first, second = hubs.open(), hubs.open()
    assert second.link_timer.isActive() and not first.link_timer.isActive() and not second.links_owned
    reminders = []
    second.statusBar().messageChanged.connect(lambda text: reminders.append(text) if "Default apps" in text else None)
    second.link_timer.setInterval(5)
    for _attempt in range(3):  # Attempts while the first window is open change nothing.
        with qtbot.waitSignal(second.link_timer.timeout):
            pass
    assert hubs.changes == ["+claude", "+codex"] and not reminders
    logged = list(hubs.logged)
    assert logged == ["link-routing-started claude", "link-routing-started codex"]
    hubs.close(first)
    qtbot.waitUntil(lambda: second.links_owned == {"claude", "codex"})
    assert hubs.registry == {"claude", "codex"} and hubs.created() == "claude,codex"
    assert second.claude_relay.persistent and second.codex_relay.persistent
    assert len(reminders) == 1 and not second.link_timer.isActive()
    assert hubs.logged == logged * 2
    hubs.close(second)  # The last window removes everything.
    assert not hubs.registry and hubs.created() == ""


def test_another_window_takes_over_after_a_crash(hubs, qtbot):
    hubs.registry.update({"claude", "codex"})
    hubs.store.save_setting(ui.LINK_HANDLERS_SETTING, "claude,codex")
    script = ("import os, sys; from pathlib import Path; from profile_switch.platform_tools import profile_lock\n"
              "with profile_lock(Path(sys.argv[1])), profile_lock(Path(sys.argv[2])):\n"
              "    print('locked', flush=True); sys.stdin.readline(); os._exit(1)")
    locks = [str(hubs.store.root / "locks" / f"{key}-link.lock") for key in ("claude", "codex")]
    with subprocess.Popen([sys.executable, "-c", script, *locks], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as owner:
        assert owner.stdout.readline().strip() == "locked"
        window = hubs.open()
        assert not window.links_owned and hubs.changes == []
        window.link_timer.setInterval(5)
        owner.stdin.write("\n")  # The owner ends here without releasing its locks or removing its handlers.
        owner.stdin.flush()
        qtbot.waitUntil(lambda: window.links_owned == {"claude", "codex"})
    assert hubs.changes == [] and hubs.created() == "claude,codex"
    hubs.close(window)
    assert not hubs.registry and hubs.created() == ""


def test_a_closing_window_cannot_remove_the_handler_of_its_successor(hubs, monkeypatch):
    first, second = hubs.open(), hubs.open()
    second.link_timer.stop()

    def with_attempts(function):
        """The second window tries to take over right before and right after this step of the first one."""
        def step():
            second.claim_links()
            function()
            second.claim_links()
        return step

    for module in (ui.claude_links, codex_links):
        monkeypatch.setattr(module, "unregister_handler", with_attempts(module.unregister_handler))
    for relay in (first.claude_relay, first.codex_relay):
        monkeypatch.setattr(relay.lock, "close", with_attempts(relay.lock.close))
    hubs.close(first)
    assert second.links_owned == {"claude", "codex"}
    assert hubs.changes == ["+claude", "+codex", "-claude", "-codex", "+claude", "+codex"]
    assert hubs.registry == {"claude", "codex"} and hubs.created() == "claude,codex"


def test_a_handler_the_user_registered_survives_every_window(hubs):
    hubs.registry.add("claude")
    first, second = hubs.open(), hubs.open()
    assert hubs.changes == ["+codex"] and hubs.created() == "codex"
    hubs.close(first)
    second.claim_links()
    assert second.links_owned == {"claude", "codex"} and hubs.created() == "codex"
    hubs.close(second)
    assert hubs.registry == {"claude"} and hubs.created() == ""


def test_two_windows_can_each_receive_the_links_of_one_product(hubs):
    first = hubs.open(start=False)
    assert first.link_relay("codex").start()  # Holds the Codex links while the other window starts.
    second = hubs.open()
    assert second.links_owned == {"claude"} and hubs.created() == "claude"
    first.start_link_routing()
    assert first.links_owned == {"codex"} and hubs.created() == "claude,codex"
    hubs.close(second)
    assert hubs.registry == {"codex"} and hubs.created() == "codex"
    first.claim_links()
    assert first.links_owned == {"claude", "codex"} and hubs.created() == "claude,codex"
    hubs.close(first)
    assert not hubs.registry and hubs.created() == ""


def test_the_owner_does_not_register_restored_links_again(hubs, qtbot):
    window = hubs.open()
    window.restore_links()
    qtbot.waitUntil(lambda: not window.busy)
    window.claim_links()
    assert not window.link_timer.isActive() and not hubs.registry and hubs.created() == ""
    hubs.registry.add("claude")  # Registered by the user afterwards, so closing keeps it.
    hubs.close(window)
    assert hubs.registry == {"claude"}


def test_links_restored_from_another_window_stay_restored(hubs, qtbot):
    first, second = hubs.open(), hubs.open()
    second.restore_links()
    qtbot.waitUntil(lambda: not second.busy)
    first.claim_links()
    assert not hubs.registry and not first.link_timer.isActive() and not second.link_timer.isActive()


def test_a_failed_restore_keeps_trying_to_take_over(hubs, qtbot, monkeypatch):
    hubs.open()
    second = hubs.open()
    monkeypatch.setattr(ui.claude_links, "unregister_handler", Mock(side_effect=OSError("registry locked")))
    second.restore_links()
    assert not second.link_timer.isActive()
    qtbot.waitUntil(lambda: not second.busy)
    assert second.link_timer.isActive() and "registry locked" in second.error_message.text()
    assert not hubs.restored() and hubs.created() == "claude,codex"


def restore(window, qtbot):
    window.restore_links()
    qtbot.waitUntil(lambda: not window.busy)


def test_no_window_registers_restored_links_again_until_hub_starts(hubs, qtbot):
    first, second, third = hubs.open(), hubs.open(), hubs.open()
    restore(second, qtbot)
    assert not hubs.registry and hubs.created() == ""
    hubs.close(first)
    changes = list(hubs.changes)
    third.claim_links()
    assert hubs.changes == changes  # Not even for a moment.
    assert not hubs.registry and not third.links_owned and third.link_timer.isActive()
    assert not third.claude_relay.server.isListening()
    fourth = hubs.open()
    assert fourth.links_owned == {"claude", "codex"} == hubs.registry
    hubs.close(fourth)
    third.claim_links()  # The start ended the restore for the windows that were already open too.
    assert third.links_owned == {"claude", "codex"} == hubs.registry


@pytest.mark.parametrize("key, owned", [("claude", set()), ("codex", {"claude"})])
def test_a_restore_during_a_takeover_is_not_undone(hubs, qtbot, monkeypatch, key, owned):
    first, second = hubs.open(), hubs.open()
    second.link_timer.stop()
    hubs.close(first)
    third = hubs.open(start=False)
    relay = second.link_relay(key)
    listen = relay.listen
    monkeypatch.setattr(relay, "listen", lambda: restore(third, qtbot) or listen())
    second.claim_links()
    assert hubs.restored() and not hubs.registry and hubs.created() == ""
    assert second.links_owned == owned and not relay.server.isListening()


def test_a_hub_that_starts_during_a_restore_acts_after_it(hubs, qtbot, monkeypatch):
    hubs.registry.update({"claude", "codex"})
    hubs.store.save_setting(ui.LINK_HANDLERS_SETTING, "claude,codex")
    monkeypatch.setattr(ui, "HANDLER_WAIT_SECONDS", 0.05)
    window, starting = hubs.open(start=False), hubs.open(start=False)
    halfway, release = Event(), Event()
    remove = codex_links.unregister_handler

    def pause():
        halfway.set()
        assert release.wait(10)
        remove()

    monkeypatch.setattr(codex_links, "unregister_handler", pause)
    window.restore_links()
    try:
        assert halfway.wait(10)
        starting.start_link_routing()
        starting.link_timer.stop()
        assert hubs.changes == ["-claude"] and not starting.links_owned
    finally:
        release.set()
    qtbot.waitUntil(lambda: not window.busy)
    assert not hubs.registry and hubs.created() == "" and hubs.restored()
    starting.claim_links()  # The next attempt ends the restore, as any new start does.
    assert starting.links_owned == {"claude", "codex"} == hubs.registry
    assert hubs.created() == "claude,codex" and not hubs.restored()
    assert "link-restore-reset-failed OperationalError" in hubs.logged


def test_a_restore_replaces_a_start_that_is_still_waiting(hubs, qtbot, monkeypatch):
    monkeypatch.setattr(ui, "HANDLER_WAIT_SECONDS", 0.05)
    window = hubs.open(start=False)
    with ui.claude_links.handler_changes(hubs.store.database):
        window.start_link_routing()
    assert window.link_timer.isActive() and not window.links_owned
    restore(window, qtbot)
    window.claim_links()
    assert hubs.restored() and not window.links_owned and not hubs.registry


def test_a_failed_second_restore_keeps_the_first(hubs, qtbot, monkeypatch):
    first, second = hubs.open(), hubs.open()
    second.link_timer.stop()
    restore(first, qtbot)
    monkeypatch.setattr(codex_links, "unregister_handler", Mock(side_effect=OSError("registry locked")))
    restore(first, qtbot)
    assert "registry locked" in first.error_message.text() and hubs.restored()
    hubs.close(first)
    second.claim_links()
    assert not second.links_owned and not hubs.registry


def test_after_a_restore_only_a_handler_of_the_user_is_taken_over(hubs, qtbot):
    first, second = hubs.open(), hubs.open()
    second.link_timer.stop()
    restore(first, qtbot)
    hubs.registry.add("codex")  # Registered by the user.
    hubs.close(first)
    profile = saved(second, "claude", "A", "desktop")
    second.launch_finished([sign_in_result(profile)], claude_sign_in=True, login=True)
    assert "claude" in hubs.registry  # An explicit sign-in still registers its temporary handler.
    second.claim_links()
    assert second.links_owned == {"codex"} and hubs.created() == "claude" and hubs.registry == {"claude", "codex"}
    second.claude_relay.expire()
    assert hubs.registry == {"codex"}
    hubs.close(second)
    assert hubs.registry == {"codex"}


def test_a_handler_of_the_user_is_served_during_a_sign_in_after_a_restore(hubs, qtbot, monkeypatch):
    monkeypatch.setattr(ui.claude_links, "data_root", lambda: hubs.store.root)
    first, second = hubs.open(), hubs.open()
    second.link_timer.stop()
    restore(first, qtbot)
    hubs.close(first)
    arm(second, "claude")
    second.claim_links()
    assert not second.links_owned  # Only registered for the sign-in.
    ui.claude_links.keep_handler("claude")
    second.claim_links()
    assert second.links_owned == {"claude"} and second.claude_relay.persistent and second.claude_relay.pending
    second.claude_relay.expire()
    assert hubs.registry == {"claude"} and second.claude_relay.server.isListening()
    hubs.close(second)
    assert hubs.registry == {"claude"} and hubs.created() == ""


def test_a_handler_left_by_a_sign_in_after_a_restore_is_removed_not_adopted(hubs, qtbot, monkeypatch):
    monkeypatch.setattr(ui, "HANDLER_WAIT_SECONDS", 0.05)
    first, second, third = hubs.open(), hubs.open(), hubs.open()
    second.link_timer.stop()
    third.link_timer.stop()
    restore(first, qtbot)
    hubs.close(first)
    arm(second, "claude")
    third.claim_links()
    assert hubs.registry == {"claude"} and second.claude_relay.pending  # The sign-in of another window goes on.
    with ui.claude_links.handler_changes(hubs.store.database):
        second.claude_relay.expire()
        second.claim_links()
    assert not second.links_owned and hubs.registry == {"claude"} and hubs.created() == "claude"
    third.claim_links()  # Any window that still tries to take over cleans up.
    assert not hubs.registry and hubs.created() == "" and hubs.restored()
    assert not third.links_owned and not third.claude_relay.server.isListening()


def test_a_handler_registered_by_the_user_after_a_restore_elsewhere_is_kept(hubs, qtbot):
    first, second = hubs.open(), hubs.open()
    restore(second, qtbot)
    hubs.registry.add("claude")
    hubs.close(first)
    assert hubs.registry == {"claude"}


def test_a_handler_the_user_registers_while_hub_is_open_is_kept(hubs, monkeypatch):
    monkeypatch.setattr(ui.claude_links, "data_root", lambda: hubs.store.root)
    window = hubs.open()
    ui.claude_links.keep_handler("claude")
    assert hubs.created() == "codex"
    hubs.close(window)
    assert hubs.registry == {"claude"}


@pytest.fixture
def register_flag(hubs, monkeypatch):
    """Runs --register-claude-links beside the open Hub windows."""
    monkeypatch.setattr(ui.claude_links, "data_root", lambda: hubs.store.root)
    monkeypatch.setattr(app, "sys", SimpleNamespace(platform="win32", argv=[], stderr=sys.stderr))
    return lambda: app.main(["--register-claude-links"])


def test_hub_closing_during_the_register_flag_keeps_the_handler(hubs, register_flag, monkeypatch):
    monkeypatch.setattr(ui, "HANDLER_WAIT_SECONDS", 0.05)
    window = hubs.open()
    register = ui.claude_links.register_handler

    def close_after(open_settings=True):
        register(open_settings)
        hubs.close(window)  # Closes although the flag holds the lock.

    with monkeypatch.context() as patched:
        patched.setattr(ui.claude_links, "register_handler", close_after)
        assert register_flag() == 0
    assert "claude" in hubs.registry and hubs.created() == "codex"
    hubs.close(hubs.open())  # Removes what the closing window had to leave.
    assert hubs.registry == {"claude"} and hubs.created() == ""


def test_the_register_flag_waits_for_a_hub_that_removes_the_handler(hubs, register_flag, monkeypatch):
    window = hubs.open()
    register, remove = ui.claude_links.register_handler, ui.claude_links.unregister_handler
    changes = ui.claude_links.handler_changes
    locking, registered, results = Event(), Event(), []
    flag = Thread(target=lambda: results.append(register_flag()))

    def register_and_tell(open_settings=True):
        register(open_settings)
        registered.set()

    def lock_and_tell(*args):
        locking.set()
        return changes(*args)

    def remove_during_flag():
        flag.start()
        assert locking.wait(10)
        registered.wait(0.5)  # Only elapses when the flag waits, as it must.
        remove()

    monkeypatch.setattr(ui.claude_links, "handler_changes", lock_and_tell)  # Only the flag looks it up there.
    monkeypatch.setattr(ui.claude_links, "register_handler", register_and_tell)
    monkeypatch.setattr(ui.claude_links, "unregister_handler", remove_during_flag)
    hubs.close(window)
    flag.join(30)
    assert results == [0] and hubs.registry == {"claude"} and hubs.created() == ""


def arm(window, key):
    service = {"claude": "claude", "codex": "chatgpt"}[key]
    assert window.arm_sign_in(key, saved(window, service, "Sign-in", "desktop").id)


@pytest.mark.parametrize("key", ["claude", "codex"])
@pytest.mark.parametrize("closing", [False, True])
@pytest.mark.parametrize("kept", [False, True])
def test_a_sign_in_ends_without_the_handler_the_user_registered(hubs, monkeypatch, key, closing, kept):
    monkeypatch.setattr(ui.claude_links, "data_root", lambda: hubs.store.root)
    window = hubs.open(start=False)
    arm(window, key)
    assert hubs.registry == {key} and hubs.created() == key
    if kept:
        ui.claude_links.keep_handler(key)
    if closing:
        hubs.close(window)
    else:
        window.link_relay(key).expire()
    assert hubs.registry == ({key} if kept else set()) and hubs.created() == ""


@pytest.mark.parametrize("key", ["claude", "codex"])
def test_taking_over_during_a_sign_in_keeps_a_handler_the_user_registered(hubs, monkeypatch, key):
    monkeypatch.setattr(ui.claude_links, "data_root", lambda: hubs.store.root)
    window = hubs.open(start=False)
    arm(window, key)
    ui.claude_links.keep_handler(key)
    window.start_link_routing()
    assert window.links_owned == {"claude", "codex"} and key not in hubs.created()
    window.link_relay(key).expire()
    hubs.close(window)
    assert hubs.registry == {key} and hubs.created() == ""


def test_a_sign_in_after_a_restore_leaves_nothing_behind(hubs, qtbot):
    window = hubs.open()
    restore(window, qtbot)
    arm(window, "claude")
    assert hubs.registry == {"claude"} and hubs.created() == "claude"
    window.claude_relay.expire()
    assert not hubs.registry and hubs.created() == ""
    assert window.arm_sign_in("claude", "again")
    hubs.close(window)
    assert not hubs.registry and hubs.created() == ""


def test_a_sign_in_needs_no_lock_when_the_handler_is_registered(hubs, monkeypatch):
    monkeypatch.setattr(ui, "HANDLER_WAIT_SECONDS", 0.05)
    window = hubs.open(start=False)
    hubs.registry.add("claude")
    with ui.claude_links.handler_changes(hubs.store.database):  # As while another window removes a profile.
        assert window.arm_sign_in("claude", "any") and window.claude_relay.pending
        assert not window.arm_sign_in("codex", "any")
    assert hubs.logged == ["sign-in-arm-failed codex OperationalError"]
    assert hubs.registry == {"claude"} and hubs.changes == []


@pytest.mark.parametrize("step", ["record", "arm"])
def test_a_failed_sign_in_leaves_no_handler_and_no_record(hubs, monkeypatch, step):
    window = hubs.open(start=False)
    if step == "record":
        monkeypatch.setattr(ui.claude_links.HandlerSettings, "record", Mock(side_effect=sqlite3.OperationalError("full")))
        remove = ui.claude_links.unregister_handler

        def remove_locked():
            with pytest.raises(sqlite3.OperationalError), ui.claude_links.handler_changes(hubs.store.database, 0):
                pass  # A register flag cannot run before the handler is gone.
            remove()

        monkeypatch.setattr(ui.claude_links, "unregister_handler", remove_locked)
    else:
        monkeypatch.setattr(window.link_relay("claude"), "arm", Mock(side_effect=OSError("socket")))
    assert not window.arm_sign_in("claude", "any")
    assert hubs.changes == ["+claude", "-claude"] and hubs.created() == ""
    assert not window.claude_relay.server.isListening()


def test_a_sign_in_that_cannot_change_the_record_leaves_it_to_the_next_owner(hubs, monkeypatch):
    window = hubs.open(start=False)
    arm(window, "claude")
    monkeypatch.setattr(ui, "HANDLER_WAIT_SECONDS", 0.05)
    with ui.claude_links.handler_changes(hubs.store.database):
        window.claude_relay.expire()
    assert not window.claude_relay.server.isListening()
    assert hubs.registry == {"claude"} and hubs.created() == "claude"
    owner = hubs.open()
    hubs.close(owner)
    assert not hubs.registry and hubs.created() == ""


def test_a_restore_stands_when_default_apps_cannot_be_opened(hubs, qtbot, monkeypatch):
    _first, second = hubs.open(), hubs.open()
    monkeypatch.setattr(ui.claude_links, "open_default_apps_page", Mock(side_effect=OSError("no settings app")))
    restore(second, qtbot)
    assert "no settings app" in second.error_message.text()
    assert hubs.restored() and not second.link_timer.isActive()
    assert not hubs.registry and hubs.created() == ""


def test_only_the_window_that_receives_the_links_updates_the_path(hubs):
    first, second = hubs.open(), hubs.open()
    assert hubs.refreshed == ["claude", "codex"]
    hubs.close(first)
    second.claim_links()
    assert hubs.refreshed == ["claude", "codex"] * 2


def test_a_failed_path_update_does_not_stop_the_routing(hubs, monkeypatch):
    monkeypatch.setattr(ui.claude_links, "refresh_handler_command", Mock(side_effect=PermissionError("denied")))
    window = hubs.open()
    assert window.links_owned == {"claude", "codex"} and window.claude_relay.persistent
    assert "handler-path-update-failed PermissionError winerror=None" in hubs.logged


@pytest.mark.parametrize("smoke_test, started", [(True, 0), (False, 1)])
def test_run_leaves_the_link_handlers_to_the_routing(hubs, monkeypatch, smoke_test, started):
    starts = []
    application = Mock()
    application.exec.return_value = 0
    launcher = Mock()
    launcher.start_link_routing.side_effect = lambda: starts.append(1)
    launcher.warn_if_elevated.side_effect = lambda: starts.append(2)
    launcher.windowIcon.return_value.pixmap.return_value.isNull.return_value = False
    monkeypatch.setattr(ui, "QApplication", Mock(instance=lambda: application))
    monkeypatch.setattr(ui, "QTimer", Mock())
    monkeypatch.setattr(ui, "Store", Mock())
    monkeypatch.setattr(ui, "Launcher", Mock(return_value=launcher))
    assert ui.run(smoke_test=smoke_test) == 0
    assert starts == [1, 2] * started and not hubs.refreshed and not hubs.changes


def test_closing_stops_the_attempts_to_take_over(hubs, qtbot):
    first, second = hubs.open(), hubs.open()
    qtbot.waitUntil(lambda: not second.jobs)
    started, release = Event(), Event()

    def check(_profiles):
        started.set()
        release.wait(10)
        return set()

    second.service.running_profiles = check
    second.refresh_running()
    try:
        assert started.wait(10)  # A check still in the queue is dropped, and the window would close at once.
        assert not second.close()  # Still waits for the check, so the window lives on.
        assert not second.link_timer.isActive()
        hubs.close(first)
        second.claim_links()
        assert not second.links_owned and not hubs.registry
    finally:
        release.set()
    qtbot.waitUntil(lambda: not second.isVisible())


@pytest.mark.parametrize("step", ["register_handler", "record"])
def test_a_failed_registration_leaves_the_links_to_a_later_attempt(hubs, monkeypatch, step):
    target = ui.claude_links.HandlerSettings if step == "record" else ui.claude_links
    works = getattr(target, step)
    monkeypatch.setattr(target, step, Mock(side_effect=OSError("synthetic")))
    first = hubs.open()
    first.claim_links()
    assert "claude" not in first.links_owned and "claude" not in hubs.registry
    assert first.link_timer.isActive() and not first.claude_relay.server.isListening()
    assert hubs.logged.count("link-routing-failed claude OSError") == 1
    monkeypatch.setattr(target, step, works)
    second = hubs.open()  # The failed window does not keep the links for itself.
    assert "claude" in second.links_owned and "claude" in hubs.created()


def test_sign_in_never_changes_the_handler_of_another_window(hubs):
    first, second = hubs.open(), hubs.open()
    second.link_timer.stop()
    claude, codex = saved(second, "claude", "A", "desktop"), saved(second, "chatgpt", "B", "desktop")

    def sign_in(window):
        window.launch_finished([sign_in_result(claude)], claude_sign_in=True, login=True)
        window.launch_finished([sign_in_result(codex)], login=True)

    sign_in(second)
    hubs.registry.clear()
    sign_in(second)  # Also when the handler is missing: only the other window may register it.
    assert hubs.changes == ["+claude", "+codex"] and second.claude_relay.pending is None
    hubs.registry.update({"claude", "codex"})
    sign_in(first)
    assert first.claude_relay.pending and first.codex_relay.pending
    first.claude_relay.expire()
    first.codex_relay.expire()
    assert hubs.registry == {"claude", "codex"} and first.claude_relay.persistent


def test_taking_over_during_a_sign_in_keeps_its_handler(hubs):
    window = hubs.open(start=False)
    profile = saved(window, "claude", "A", "desktop")
    window.launch_finished([sign_in_result(profile)], claude_sign_in=True, login=True)
    assert hubs.registry == {"claude"} and hubs.created() == "claude"
    window.start_link_routing()
    assert window.claude_relay.pending and hubs.created() == "claude,codex"
    window.claude_relay.expire()
    assert hubs.registry == {"claude", "codex"}
    hubs.close(window)
    assert not hubs.registry


def test_a_link_that_arrives_while_hub_closes_gets_an_end(hubs, qtbot, monkeypatch):
    window = hubs.open()
    remove = ui.claude_links.unregister_handler

    def arrive():
        client = QLocalSocket()
        hubs.clients.append(client)
        client.connectToServer(hubs.names["claude"])
        assert client.waitForConnected(1000)
        client.write(b"claude://claude.ai/connector\n")
        client.flush()
        remove()

    monkeypatch.setattr(ui.claude_links, "unregister_handler", arrive)
    hubs.close(window)
    client = hubs.clients[0]
    qtbot.waitUntil(lambda: client.state() == QLocalSocket.LocalSocketState.UnconnectedState, timeout=2000)
    assert not client.bytesAvailable()


def test_one_primary_action_and_count_text(window):
    assert window.model.rowCount() > 1
    assert not window.new_button.property("primary") and window.open_button.property("primary")
    assert window.count_label.text() == f"{window.model.rowCount()} profiles"
    window.search.setText("No matching profile")
    assert window.count_label.text() == f"0 of {window.model.rowCount()} profiles"
    for profile in list(window.model.profiles):
        window.store.delete(profile)
    window.clear_filters()
    window.refresh()
    assert window.new_button.property("primary") and window.count_label.isHidden()


def test_more_menu_lists_only_what_the_profile_can_do(window):
    expected = {"web": set(), "cli": {window.import_action, window.export_action},
                "desktop": {window.import_action, window.export_action, window.quit_action}}
    optional = {window.import_action, window.export_action, window.quit_action, window.repair_action}
    for service, mode in (("claude", "web"), ("claude", "cli"), ("claude", "desktop"), ("chatgpt", "cli")):
        identifier = window.store.save(service, f"Menu {service} {mode}", mode)
        window.refresh(identifier)
        wanted = expected[ui.TARGETS[service][mode].kind] | ({window.repair_action} if service == "chatgpt" else set())
        assert {action for action in optional if action.isVisible()} == wanted, (service, mode)
        assert window.delete_action.isVisible() and window.delete_action.isEnabled()
    assert window.more_button.menu().actions()[-1] is window.delete_action


def test_details_page_can_open_the_profile(window, qtbot, monkeypatch):
    window.resize(800, 600)
    window.select_id(window.model.profiles[0].id)
    window.show_details()
    opened = []
    monkeypatch.setattr(window.service, "launch", lambda profiles, login: opened.extend(profiles) or [])
    window.details_open.click()
    qtbot.waitUntil(lambda: not window.busy)
    assert [profile.id for profile in opened] == [window.model.profiles[0].id]
