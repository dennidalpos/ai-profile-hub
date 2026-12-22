from pathlib import Path
import subprocess
import sys
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from PySide6.QtNetwork import QLocalSocket

from profile_switch import claude_links
from profile_switch.launch import Command
from profile_switch.store import Store


GOOGLE_LINK = "claude://login/google-auth?code=synthetic&hop_nonce=synthetic"
CONNECTOR_LINK = "claude://claude.ai/mcp/oauth/callback?code=synthetic&state=synthetic"


@pytest.mark.parametrize("state", ["moved", "current", "unregistered", "source"])
def test_launch_refreshes_only_an_existing_stale_portable_registration(state, monkeypatch):
    current = r"C:\New Folder\ai-profile-hub.exe"
    command = f'"{current}" --claude-link "%1"'
    registry = MagicMock(HKEY_CURRENT_USER=object(), REG_SZ=1, KEY_SET_VALUE=2)
    registry.OpenKey.side_effect = [MagicMock(), MagicMock(), MagicMock()]
    if state == "unregistered":
        registry.QueryValueEx.side_effect = FileNotFoundError
    else:
        registry.QueryValueEx.side_effect = [(claude_links.CAPABILITIES, registry.REG_SZ),
                                              (command if state == "current" else "old path", registry.REG_SZ)]
    monkeypatch.setitem(sys.modules, "winreg", registry)
    monkeypatch.setattr(claude_links, "application_command", lambda: [sys.executable, "main.py"] if state == "source" else [current])
    notify = MagicMock()
    monkeypatch.setattr(claude_links, "_notify_handler_change", notify)
    monkeypatch.setattr(claude_links, "log_event", lambda event: None)

    claude_links.refresh_handler_command()

    if state == "moved":
        registry.OpenKey.assert_called_with(registry.HKEY_CURRENT_USER, claude_links.COMMAND_KEY, 0, registry.KEY_SET_VALUE)
        assert registry.SetValueEx.call_args.args[1:] == ("", 0, registry.REG_SZ, command)
        notify.assert_called_once_with()
    else:
        registry.SetValueEx.assert_not_called()
        notify.assert_not_called()
    registry.CreateKey.assert_not_called()


def test_sign_in_ticket_is_single_use_and_closing_discards_it(qtbot, tmp_path, monkeypatch):
    name = "ai-profile-hub-test-" + uuid4().hex
    forwarded = []
    monkeypatch.setattr(claude_links, "data_root", lambda: tmp_path)
    relay = claude_links.ClaudeSignInRelay(name, tmp_path / "claude-link.lock", lambda *args: forwarded.append(args))
    other = claude_links.ClaudeSignInRelay(name, tmp_path / "claude-link.lock", lambda *_: pytest.fail("Competing relay received a link"))
    profile_id = uuid4().hex
    now = 100
    monkeypatch.setattr(claude_links, "monotonic", lambda: now)
    def send():
        script = ("import sys; from PySide6.QtCore import QCoreApplication; "
                  "from profile_switch import claude_links; claude_links.log_event = lambda _: None; "
                  "app = QCoreApplication([]); print(claude_links.send_to_relay(*sys.argv[1:]).decode())")
        with subprocess.Popen([sys.executable, "-c", script, name, GOOGLE_LINK], stdout=subprocess.PIPE, text=True) as helper:
            qtbot.waitUntil(lambda: helper.poll() is not None, timeout=4000)
            return helper.communicate()[0].strip()

    try:
        assert relay.arm(profile_id)
        assert not other.arm(uuid4().hex)
        assert send() == "routed"
        assert forwarded == [(profile_id, GOOGLE_LINK)]
        assert send() == "fallback"
        assert relay.arm(profile_id)
        now += claude_links.SIGN_IN_SECONDS
        assert send() == "fallback"
        assert relay.arm(profile_id)
        relay.close()
        assert send() == "fallback"
        assert GOOGLE_LINK not in (tmp_path / "diagnostics" / "claude-links.log").read_text()
    finally:
        relay.close()
        other.close()


def test_every_link_is_offered_to_the_relay_and_a_fallback_opens_the_default_app(tmp_path, monkeypatch):
    store = Store(tmp_path / "hub")
    target = store.save("claude", "Synthetic A", "desktop")
    store.save("claude", "Synthetic B", "desktop")
    selected = []
    offered = []
    commands = []
    binary = Path("Claude.exe")
    monkeypatch.setattr(claude_links, "data_root", lambda: store.root)
    monkeypatch.setattr(claude_links, "server_name", lambda: "synthetic")
    def send(name, link):
        offered.append(link)
        if selected and link == GOOGLE_LINK:
            claude_links.forward_profile_link(store, selected.pop(), link)
            return b"routed"
        return b"fallback"
    monkeypatch.setattr(claude_links, "send_to_relay", send)
    monkeypatch.setattr(claude_links, "find_binary", lambda profile: binary)
    monkeypatch.setattr(claude_links, "local_command", lambda store, profile: Command(
        [str(binary), f"--user-data-dir={store.directory(profile) / 'claude-desktop'}"], {}, tmp_path))
    monkeypatch.setattr(claude_links, "start_claude_desktop", commands.append)

    selected.append(target)
    ordinary = "claude://claude.ai/new"
    claude_links.forward_link(ordinary)
    claude_links.forward_link(GOOGLE_LINK)
    claude_links.forward_link(GOOGLE_LINK)
    assert offered == [ordinary, GOOGLE_LINK, GOOGLE_LINK]
    assert commands[0].argv == [str(binary), ordinary]
    assert commands[1].argv == [str(binary), f"--user-data-dir={store.directory(store.profile(target)) / 'claude-desktop'}", GOOGLE_LINK]
    assert commands[2].argv == [str(binary), GOOGLE_LINK]


@pytest.mark.parametrize("outcome", [b"routed", b"fallback"])
def test_connector_link_opens_the_default_app_only_on_fallback(outcome, tmp_path, monkeypatch):
    binary = Path("Claude.exe")
    offered = []
    commands = []
    monkeypatch.setattr(claude_links, "data_root", lambda: tmp_path)
    monkeypatch.setattr(claude_links, "server_name", lambda: "synthetic")
    monkeypatch.setattr(claude_links, "send_to_relay", lambda name, link: offered.append((name, link)) or outcome)
    monkeypatch.setattr(claude_links, "find_binary", lambda profile: binary)
    monkeypatch.setattr(claude_links, "client_environment", lambda service: {})
    monkeypatch.setattr(claude_links, "start_claude_desktop", commands.append)

    claude_links.forward_link(CONNECTOR_LINK)

    assert offered == [("synthetic", CONNECTOR_LINK)]
    assert [command.argv for command in commands] == ([[str(binary), CONNECTOR_LINK]] if outcome == b"fallback" else [])
    log = (tmp_path / "diagnostics" / "claude-links.log").read_text(encoding="utf-8")
    assert "activation-received" in log
    assert "google-activation" not in log
    assert "claude://" not in log and "synthetic" not in log


@pytest.mark.parametrize("link", [GOOGLE_LINK, CONNECTOR_LINK])
@pytest.mark.parametrize("outcome", [b"failed", b""])
def test_relay_failure_does_not_dispatch_the_link_to_another_profile(outcome, link, tmp_path, monkeypatch):
    monkeypatch.setattr(claude_links, "data_root", lambda: tmp_path)
    monkeypatch.setattr(claude_links, "server_name", lambda: "synthetic")
    monkeypatch.setattr(claude_links, "send_to_relay", lambda *args: outcome)
    monkeypatch.setattr(claude_links, "find_binary", lambda *_: pytest.fail("Unexpected default launch"))
    monkeypatch.setattr(claude_links, "start_claude_desktop", lambda *_: pytest.fail("Unexpected default launch"))
    with pytest.raises(OSError, match="could not be delivered"):
        claude_links.forward_link(link)


@pytest.mark.parametrize("link", ["https://claude.ai/", 'claude://login/google-auth?code=" --login', "claude://"])
def test_invalid_link_is_rejected(link):
    with pytest.raises(ValueError, match="Invalid Claude link"):
        claude_links.parse_claude_link(link)


@pytest.mark.parametrize("link", ["codex://settings/connections", "chatgpt://dots-entry", "codex://threads/abc?x=1"])
def test_codex_links_are_accepted(link):
    from profile_switch import codex_links
    assert codex_links.parse_codex_link(link).scheme in codex_links.SCHEMES


@pytest.mark.parametrize("link", ["claude://login/google-auth", "https://example.com", "codex://", 'codex://a"b', "codex://a b"])
def test_other_links_are_rejected_by_the_codex_handler(link):
    from profile_switch import codex_links
    with pytest.raises(ValueError):
        codex_links.parse_codex_link(link)


def test_codex_link_is_forwarded_to_the_pending_profile(qtbot, tmp_path, monkeypatch):
    from profile_switch import codex_links
    forwarded = []
    monkeypatch.setattr(claude_links, "data_root", lambda: tmp_path)
    name = "ai-profile-hub-test-" + uuid4().hex
    relay = codex_links.CodexSignInRelay(name, tmp_path / "codex-link.lock", lambda *args: forwarded.append(args))
    try:
        assert relay.arm("profile")
        script = ("import sys; from PySide6.QtCore import QCoreApplication; "
                  "from profile_switch import claude_links; claude_links.log_event = lambda _: None; "
                  "app = QCoreApplication([]); print(claude_links.send_to_relay(*sys.argv[1:]).decode())")
        with subprocess.Popen([sys.executable, "-c", script, name, "codex://settings/connections"],
                              stdout=subprocess.PIPE, text=True) as helper:
            qtbot.waitUntil(lambda: helper.poll() is not None, timeout=4000)
            assert helper.communicate()[0].strip() == "routed"
        assert forwarded == [("profile", "codex://settings/connections")]
    finally:
        relay.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows registry")
def test_sign_in_registration_is_created_and_removed(monkeypatch):
    import winreg
    app = "AI Profile Hub Test Links"
    prog = "AIProfileHubTest.Link"
    capabilities = r"Software\AIProfileHubTest\Links\Capabilities"
    monkeypatch.setattr(claude_links, "_notify_handler_change", lambda: None)
    monkeypatch.setattr(claude_links, "log_event", lambda _: None)
    try:
        for path, name, value in ((rf"Software\Classes\{prog}\shell\open\command", "", "cmd"),
                                  (capabilities + r"\URLAssociations", "codex", prog),
                                  (claude_links.REGISTERED_APPLICATIONS, app, capabilities)):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        assert claude_links.registered(app)
        claude_links.unregister_handler_keys(prog, capabilities, app)
        assert not claude_links.registered(app)
        for path in (rf"Software\Classes\{prog}", r"Software\AIProfileHubTest"):
            with pytest.raises(FileNotFoundError):
                winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)
    finally:
        claude_links.unregister_handler_keys(prog, capabilities, app)


def test_relay_runs_the_cleanup_once_when_it_closes(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(claude_links, "data_root", lambda: tmp_path)
    calls = []
    relay = claude_links.ClaudeSignInRelay("ai-profile-hub-test-" + uuid4().hex, tmp_path / "lock", lambda *_: None)
    assert relay.arm("profile", lambda: calls.append(1))
    relay.close()
    relay.close()
    assert calls == [1]


def test_default_apps_page_opens_the_generic_windows_page(monkeypatch):
    opened = []
    monkeypatch.setattr(claude_links.os, "startfile", opened.append, raising=False)

    claude_links.open_default_apps_page()

    assert opened == ["ms-settings:defaultapps"]


def relay_send(qtbot, name, link):
    script = ("import sys; from PySide6.QtCore import QCoreApplication; "
              "from profile_switch import claude_links; claude_links.log_event = lambda _: None; "
              "app = QCoreApplication([]); print(claude_links.send_to_relay(*sys.argv[1:]).decode())")
    with subprocess.Popen([sys.executable, "-c", script, name, link], stdout=subprocess.PIPE, text=True) as helper:
        qtbot.waitUntil(lambda: helper.poll() is not None, timeout=4000)
        return helper.communicate()[0].strip()


def test_a_listening_relay_routes_every_link_to_the_running_profile(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(claude_links, "data_root", lambda: tmp_path)
    name = "ai-profile-hub-test-" + uuid4().hex
    forwarded, routed, running = [], [], [True]
    relay = claude_links.ClaudeSignInRelay(name, tmp_path / "claude-link.lock", lambda *args: forwarded.append(args),
                                           lambda link, answer: routed.append(link) or answer(
                                               b"routed" if running[0] else b"fallback"))
    connector = "claude://claude.ai/mcp/oauth/callback?code=synthetic&state=synthetic"
    try:
        assert relay.listen()
        assert relay_send(qtbot, name, connector) == "routed"
        assert relay.arm("signing-in")
        assert relay_send(qtbot, name, GOOGLE_LINK) == "routed"
        assert forwarded == [("signing-in", GOOGLE_LINK)] and relay.pending is None
        # The sign-in is over, but the relay keeps routing links while Hub is open.
        assert relay_send(qtbot, name, GOOGLE_LINK) == "routed"
        running[0] = False
        assert relay_send(qtbot, name, connector) == "fallback"
        assert routed == [connector, GOOGLE_LINK, connector]
        assert relay_send(qtbot, name, 'claude://x"') == "failed"
        relay.close()
        assert relay_send(qtbot, name, connector) == "fallback"
    finally:
        relay.close()


def test_a_relay_that_only_serves_a_sign_in_does_not_route_other_links(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(claude_links, "data_root", lambda: tmp_path)
    name = "ai-profile-hub-test-" + uuid4().hex
    relay = claude_links.ClaudeSignInRelay(name, tmp_path / "claude-link.lock", lambda *_: pytest.fail("forwarded"),
                                           lambda *_: pytest.fail("routed"))
    try:
        assert relay.arm("signing-in")
        assert relay_send(qtbot, name, "claude://claude.ai/new") == "fallback"
        assert relay.pending is not None
    finally:
        relay.close()


def test_codex_ticket_accepts_any_codex_link():
    from profile_switch import codex_links
    relay = codex_links.CodexSignInRelay("n", Path("l"), lambda *_: None)
    assert relay.ticket_accepts("chatgpt://auth/callback?code=1")
    with pytest.raises(ValueError):
        relay.ticket_accepts("claude://login/google-auth")


@pytest.fixture
def held_route(qtbot, tmp_path, monkeypatch):
    """A listening relay whose route keeps every (link, answer) for the test to settle later."""
    monkeypatch.setattr(claude_links, "data_root", lambda: tmp_path)
    offers = []
    relay = claude_links.ClaudeSignInRelay("ai-profile-hub-test-" + uuid4().hex, tmp_path / "claude-link.lock",
                                           lambda *_: pytest.fail("forwarded"), lambda *offer: offers.append(offer))
    assert relay.listen()
    clients = []

    def send(link=CONNECTOR_LINK):
        client = QLocalSocket()
        clients.append(client)
        client.connectToServer(relay.name)
        assert client.waitForConnected(1000)
        client.write(link.encode() + b"\n")
        count = len(offers)
        qtbot.waitUntil(lambda: len(offers) > count)
        return client, offers[-1][1]

    yield relay, send
    relay.close()
    for client in clients:
        client.abort()


def received(qtbot, client):
    qtbot.waitUntil(client.canReadLine)
    return bytes(client.readAll())


@pytest.mark.parametrize("result", [b"routed", b"fallback", b"failed"])
def test_a_link_is_answered_once_after_the_check(result, held_route, qtbot):
    _relay, send = held_route
    client, answer = send()
    assert not client.bytesAvailable()
    assert answer(result) is (result == b"routed")
    assert answer(b"routed") is False
    assert received(qtbot, client) == result + b"\n"


def test_two_links_wait_for_their_own_answers(held_route, qtbot):
    _relay, send = held_route
    first, answer_first = send()
    second, answer_second = send(GOOGLE_LINK)
    assert answer_second(b"fallback") is False
    assert received(qtbot, second) == b"fallback\n"
    assert not first.bytesAvailable()
    assert answer_first(b"routed") is True
    assert received(qtbot, first) == b"routed\n"


def test_a_check_that_outlasts_the_helper_does_not_deliver(held_route, qtbot, monkeypatch):
    _relay, send = held_route
    now = 100
    monkeypatch.setattr(claude_links, "monotonic", lambda: now)
    client, answer = send()
    now += claude_links.ROUTE_SECONDS
    assert answer(b"routed") is False
    assert received(qtbot, client) == b"failed\n"


def test_a_helper_that_disconnects_during_the_check_gets_no_delivery(held_route, qtbot):
    relay, send = held_route
    client, answer = send()
    socket, = relay.waiting
    with qtbot.waitSignal(socket.destroyed):
        client.abort()
    assert not relay.waiting
    assert answer(b"routed") is False


def test_closing_the_relay_during_the_check_reports_failure(held_route, qtbot):
    relay, send = held_route
    client, answer = send()
    relay.close()
    assert answer(b"routed") is False
    assert received(qtbot, client) == b"failed\n"


def test_a_route_that_raises_reports_failure(held_route, qtbot):
    relay, _send = held_route
    relay.route = Mock(side_effect=OSError("store"))
    client = QLocalSocket()
    client.connectToServer(relay.name)
    assert client.waitForConnected(1000)
    client.write(CONNECTOR_LINK.encode() + b"\n")
    assert received(qtbot, client) == b"failed\n"
    assert not relay.waiting
