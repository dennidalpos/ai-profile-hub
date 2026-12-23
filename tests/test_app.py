"""Entry point branches of profile_switch.app, run on every platform by patching sys.platform."""

from contextlib import closing
import sqlite3
from unittest.mock import MagicMock, patch

import pytest

from profile_switch import app, claude_links, codex_links
from profile_switch.store import Store


@pytest.fixture
def win32():
    # A real QCoreApplication would collide with the QApplication of the UI tests.
    with (patch.object(app.sys, "platform", "win32"), patch("PySide6.QtCore.QCoreApplication"),
          patch.object(claude_links, "open_default_apps"), patch.object(codex_links, "open_default_apps")):
        yield


@pytest.mark.parametrize("flag", ["--claude-link", "--codex-link"])
def test_link_flag_needs_windows_and_one_url(flag):
    with patch.object(app.sys, "platform", "linux"):
        assert app.main([flag, "x://y"]) == 2
    with patch.object(app.sys, "platform", "win32"):
        assert app.main([flag]) == 2
        assert app.main([flag, "a", "b"]) == 2


@pytest.mark.parametrize("flag, module, event", [("--claude-link", claude_links, "activation-failed"),
                                                 ("--codex-link", codex_links, "codex-activation-failed")])
def test_link_flag_forwards_and_reports(win32, flag, module, event):
    with patch.object(module, "forward_link") as forward, patch.object(claude_links, "log_event") as log:
        assert app.main([flag, "secret://code"]) == 0
        forward.assert_called_once_with("secret://code")
        forward.side_effect = OSError("boom")
        assert app.main([flag, "secret://code"]) == 1
    message = log.call_args.args[0]
    assert message.startswith(event) and "secret" not in message


def test_register_and_unregister_flags(win32):
    with patch.object(claude_links, "unregister_handler") as claude, patch.object(codex_links, "unregister_handler") as codex:
        assert app.main(["--unregister-claude-links"]) == 0
        assert app.main(["--unregister-codex-links"]) == 0
    claude.assert_called_once_with()
    codex.assert_called_once_with()
    for flag, module in (("--unregister-claude-links", claude_links), ("--unregister-codex-links", codex_links)):
        with patch.object(module, "unregister_handler", side_effect=PermissionError("denied")):
            assert app.main([flag]) == 1
    for flag, module in (("--register-claude-links", claude_links), ("--register-codex-links", codex_links)):
        with patch.object(module, "register_handler") as register:
            assert app.main([flag]) == 0
            register.assert_called_once_with(open_settings=False)
            module.open_default_apps.assert_called_once_with()
        with patch.object(module, "register_handler", side_effect=OSError("denied")):
            assert app.main([flag]) == 1


@pytest.mark.parametrize("flag, module, kept", [("--register-claude-links", claude_links, "codex"),
                                                ("--register-codex-links", codex_links, "claude")])
def test_a_registered_handler_becomes_the_users(win32, tmp_path, capsys, flag, module, kept):
    root = tmp_path / "data"
    with patch.object(claude_links, "data_root", return_value=root), patch.object(module, "register_handler") as register:
        assert app.main([flag]) == 0
        assert not root.exists()  # Nothing is created without Hub data.
        store = Store(root)
        store.save_setting(claude_links.LINK_HANDLERS_SETTING, "claude,codex")
        register.side_effect = OSError("denied")
        assert app.main([flag]) == 1 and store.setting(claude_links.LINK_HANDLERS_SETTING) == "claude,codex"
        register.side_effect = None
        capsys.readouterr()
        assert app.main([flag]) == 0 and store.setting(claude_links.LINK_HANDLERS_SETTING) == kept
        assert capsys.readouterr().err == ""
        with patch.object(claude_links.sqlite3, "connect", side_effect=sqlite3.OperationalError("locked")):
            assert app.main([flag]) == 0
        assert "is registered, but closing" in capsys.readouterr().err
        store.save_setting(claude_links.LINK_HANDLERS_SETTING, "claude,codex")
        module.open_default_apps.side_effect = OSError("no settings app")
        assert app.main([flag]) == 1 and store.setting(claude_links.LINK_HANDLERS_SETTING) == kept
        assert "is registered, but Windows Default apps" in capsys.readouterr().err


def test_a_handler_registered_while_hub_first_starts_is_the_users(win32, tmp_path):
    root = tmp_path / "data"

    def first_start(open_settings):
        Store(root).save_setting(claude_links.LINK_HANDLERS_SETTING, "claude,codex")

    with (patch.object(claude_links, "data_root", return_value=root),
          patch.object(claude_links, "register_handler", side_effect=first_start)):
        assert app.main(["--register-claude-links"]) == 0
    assert Store(root).setting(claude_links.LINK_HANDLERS_SETTING) == "codex"


def test_registering_a_handler_does_not_upgrade_an_older_database(win32, tmp_path, capsys):
    database = tmp_path / "profiles.sqlite3"
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("PRAGMA user_version = 1")
        db.execute("CREATE TABLE profiles (id TEXT PRIMARY KEY)")
    before = database.read_bytes()
    with patch.object(claude_links, "data_root", return_value=tmp_path), patch.object(claude_links, "register_handler"):
        assert app.main(["--register-claude-links"]) == 0
    assert database.read_bytes() == before and list(tmp_path.iterdir()) == [database]
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("argv", [["--login"], ["--smoke-test", "--session", "x"]])
def test_invalid_option_combinations_exit(argv):
    with pytest.raises(SystemExit) as info:
        app.main(argv)
    assert info.value.code == 2


def test_session_runs_client_and_reports_exit_code(capsys):
    store = MagicMock()
    with (patch.object(app, "Store", return_value=store), patch.object(app, "data_root"),
          patch("profile_switch.platform_tools.prepare_session_console"),
          patch.object(app, "run_cli", return_value=0) as run_cli):
        assert app.main(["--session", "p1", "--login"]) == 0
    run_cli.assert_called_once_with(store, store.profile.return_value, True)
    with (patch.object(app, "Store", return_value=store), patch.object(app, "data_root"),
          patch("profile_switch.platform_tools.prepare_session_console"),
          patch.object(app, "run_cli", return_value=3), patch.object(app.sys, "stdin", None)):
        assert app.main(["--session", "p1"]) == 3
    assert "exited with code 3" in capsys.readouterr().err


def test_session_error_waits_for_enter_on_a_terminal(capsys):
    stdin = MagicMock()
    stdin.isatty.return_value = True
    with (patch.object(app, "Store", side_effect=sqlite3.Error("bad")), patch.object(app, "data_root"),
          patch("profile_switch.platform_tools.prepare_session_console"),
          patch.object(app.sys, "stdin", stdin), patch("builtins.input") as prompt):
        assert app.main(["--session", "p1"]) == 1
    prompt.assert_called_once()
    assert "Error: bad" in capsys.readouterr().err


def test_gui_start_restores_environment_on_windows(win32, tmp_path):
    with (patch.object(app, "data_root", return_value=tmp_path), patch("profile_switch.ui.run", return_value=0) as run,
          patch("profile_switch.platform_tools.restore_user_environment", return_value=True),
          patch.object(claude_links, "log_event") as log):
        assert app.main(["--smoke-test"]) == 0
        log.assert_called_once_with("user-environment-restored")
        run.assert_called_once_with(smoke_test=True)
    with (patch.object(app, "data_root", return_value=tmp_path), patch("profile_switch.ui.run", return_value=0),
          patch("profile_switch.platform_tools.restore_user_environment", side_effect=OSError("x")),
          patch.object(claude_links, "log_event") as log):
        assert app.main([]) == 0
        log.assert_called_once_with("user-environment-restore-failed OSError")
