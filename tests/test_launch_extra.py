from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import tomllib
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from profile_switch import launch, platform_tools, shortcuts, store, transfer
from profile_switch.store import Profile


# ---------------------------------------------------------------- shortcuts


def test_desktop_directory_prefers_the_system_answer_and_falls_back_to_home(tmp_path):
    with patch.object(shortcuts.sys, "platform", "win32"), patch.object(shortcuts, "powershell", return_value=f" {tmp_path}\n"):
        assert shortcuts.desktop_directory() == tmp_path
    with patch.object(shortcuts.sys, "platform", "win32"), patch.object(shortcuts, "powershell", side_effect=OSError):
        assert shortcuts.desktop_directory() == Path.home() / "Desktop"
    done = subprocess.CompletedProcess([], 0, stdout=f"{tmp_path}\n")
    with patch.object(shortcuts.sys, "platform", "linux"), patch.object(shortcuts.subprocess, "run", return_value=done):
        assert shortcuts.desktop_directory() == tmp_path
    done = subprocess.CompletedProcess([], 0, stdout=f"{Path.home()}\n")
    with patch.object(shortcuts.sys, "platform", "linux"), patch.object(shortcuts.subprocess, "run", return_value=done):
        assert shortcuts.desktop_directory() == Path.home() / "Desktop"
    with patch.object(shortcuts.sys, "platform", "linux"), patch.object(shortcuts.subprocess, "run", side_effect=OSError):
        assert shortcuts.desktop_directory() == Path.home() / "Desktop"
    with patch.object(shortcuts.sys, "platform", "darwin"):
        assert shortcuts.desktop_directory() == Path.home() / "Desktop"


def test_desktop_entry_escapes_arguments_and_never_overwrites(tmp_path):
    # Quoting rules first, then the string escape: \ becomes four backslashes and $ becomes \\$.
    assert shortcuts.exec_escape('a"b$c`d\\e%f') == 'a\\\\"b\\\\$c\\\\`d\\\\\\\\e%%f'
    assert shortcuts.exec_escape("line\nnext\ttab") == "line\\nnext\\ttab"
    assert shortcuts.profile_arguments("x") == ["--launch", "x"]
    with patch.object(shortcuts.sys, "platform", "linux"):
        first = shortcuts.create_shortcut("Work", ["--launch", "id"], tmp_path, ["/opt/hub app"])
        second = shortcuts.create_shortcut("Work", [], tmp_path, ["/opt/hub"])
    assert first.name == "Work.desktop" and second.name == "Work (2).desktop"
    text = first.read_text(encoding="utf-8")
    assert 'Exec="/opt/hub app" "--launch" "id"' in text and "Terminal=false" in text


def parse_desktop_exec(value):
    """Decode an Exec= value as the Desktop Entry spec does: string escapes, then quoted arguments."""
    import re
    value = re.sub(r"\\(.)", lambda m: {"s": " ", "n": "\n", "t": "\t", "r": "\r"}.get(m[1], m[1]), value)
    arguments = re.findall(r'"((?:[^"\\]|\\.)*)"', value)
    return [re.sub(r'\\(["`$\\])', r"\1", argument).replace("%%", "%") for argument in arguments]


def test_desktop_entry_round_trips_special_characters(tmp_path):
    argv = ["/opt/My $HOME `app`\\bin/hub", "--launch", 'id "quoted" 100%', "two\nlines"]
    with patch.object(shortcuts.sys, "platform", "linux"):
        path = shortcuts.create_shortcut("Back\\slash\nTitle", argv[1:], tmp_path, argv[:1])
    lines = dict(line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines()[1:])
    assert parse_desktop_exec(lines["Exec"]) == argv
    assert lines["Name"] == "Back\\\\slash Title"


def test_macos_shortcut_is_an_executable_script(tmp_path):
    with patch.object(shortcuts.sys, "platform", "darwin"):
        path = shortcuts.create_shortcut("Mac", ["--launch", "id"], tmp_path, ["/Apps/Hub app"])
    assert path.suffix == ".command"
    assert path.read_text(encoding="utf-8") == "#!/bin/sh\nexec '/Apps/Hub app' --launch id\n"


# ---------------------------------------------------------------- launch helpers


def test_windows_executable_needs_a_program_header(tmp_path):
    real, fake, script = tmp_path / "a.exe", tmp_path / "b.exe", tmp_path / "c.cmd"
    real.write_bytes(b"MZ\x90")
    fake.write_bytes(b"text")
    script.write_text("@echo off", encoding="utf-8")
    for path in (real, fake, script):
        path.chmod(0o755)  # POSIX runners also require the execute bit
    with patch.object(launch.sys, "platform", "win32"):
        assert launch.executable(real) and launch.executable(script) and not launch.executable(fake)
        assert not launch.executable(tmp_path / "missing.exe")


def test_browser_candidates_per_platform(tmp_path, monkeypatch):
    with patch.object(launch.sys, "platform", "darwin"):
        assert any("Google Chrome" in str(path) for path in launch.browser_candidates())
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    with patch.object(launch.sys, "platform", "win32"):
        assert any(str(tmp_path) in str(path) for path in launch.browser_candidates())
    with patch.object(launch.sys, "platform", "linux"), patch.object(launch.shutil, "which", side_effect=lambda n: f"/bin/{n}"):
        assert Path("/bin/chromium") in list(launch.browser_candidates())


def test_browser_path_reports_missing_or_stale_browsers(tmp_path):
    database = store.Store(tmp_path / "s")
    with patch.object(launch, "browser_candidates", return_value=[]), pytest.raises(OSError, match="Install"):
        launch.browser_path(database)
    database.save_browser(tmp_path / "gone")
    with pytest.raises(OSError, match="unavailable"):
        launch.browser_path(database)


def test_client_environment_drops_credentials_and_refuses_google_gateways(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    assert "ANTHROPIC_API_KEY" not in launch.client_environment("claude")
    assert "OPENAI_API_KEY" not in launch.client_environment("chatgpt")
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "https://gateway.test")
    with pytest.raises(ValueError, match="GOOGLE_GEMINI_BASE_URL"):
        launch.client_environment("gemini")


def test_resolve_executable_and_workdir_errors(tmp_path):
    with pytest.raises(OSError, match="unavailable"):
        launch.resolve_executable(tmp_path / "missing")
    with pytest.raises(OSError, match="Working directory"):
        launch.resolve_workdir(str(tmp_path / "missing"))
    assert launch.resolve_workdir("") == Path.home()
    with pytest.raises(OSError, match="Client not found"), patch.object(launch, "binary_candidates", return_value=[]):
        launch.find_binary(Profile("a" * 32, "claude", "n", "cli"))


def test_macos_app_bundle_resolves_to_its_executable(tmp_path):
    bundle = tmp_path / "Claude.app"
    binary = bundle / "Contents" / "MacOS" / "Claude"
    binary.parent.mkdir(parents=True)
    binary.touch()
    binary.chmod(0o755)
    import plistlib
    (bundle / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": "Claude"}))
    with patch.object(launch.sys, "platform", "darwin"), patch.object(launch, "executable", return_value=True):
        assert launch.resolve_executable(str(bundle)) == binary
    (bundle / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": "../evil"}))
    with patch.object(launch.sys, "platform", "darwin"), pytest.raises(ValueError):
        launch.resolve_executable(str(bundle))


def test_codex_home_creates_repairs_and_refuses_conflicting_config(tmp_path):
    home = Path(launch.codex_home(tmp_path / "p"))
    assert 'cli_auth_credentials_store = "file"' in (home / "config.toml").read_text(encoding="utf-8")
    launch.codex_home(tmp_path / "p")  # idempotent
    (home / "config.toml").write_text('model = "m"\n[mcp_servers.a]\ncommand = "a"\n', encoding="utf-8")
    launch.codex_home(tmp_path / "p")
    assert (home / "config.toml").read_text(encoding="utf-8").startswith('cli_auth_credentials_store = "file"\nmodel')
    (home / "config.toml").write_text('cli_auth_credentials_store = "keyring"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="file"):
        launch.codex_home(tmp_path / "p")
    (home / "config.toml").write_text("= broken", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid TOML"):
        launch.codex_home(tmp_path / "p")


def test_codex_home_keeps_a_config_saved_with_a_byte_order_mark_valid(tmp_path):
    home = Path(launch.codex_home(tmp_path / "p"))
    (home / "config.toml").write_text('model = "m"\n', encoding="utf-8-sig")  # as Windows editors may save it
    launch.codex_home(tmp_path / "p")
    text = (home / "config.toml").read_text(encoding="utf-8")
    assert "﻿" not in text
    assert tomllib.loads(text) == {"cli_auth_credentials_store": "file", "model": "m"}


# ---------------------------------------------------------------- desktop conflicts


def test_posix_conflicts_ignore_the_terminal_client_and_helpers(tmp_path):
    desktop = tmp_path / "app" / "Claude"
    cli = tmp_path / "bin" / "claude"
    for path in (desktop, cli):
        path.parent.mkdir()
        path.touch()
    profile = Profile("a" * 32, "claude", "n", "desktop")
    rows = [(1, "", str(desktop)), (2, "", str(cli) + " --resume"), (3, "", str(desktop) + " --type=renderer")]
    with (patch.object(launch.sys, "platform", "linux"), patch.object(launch, "desktop_processes", return_value=rows),
          patch.object(launch, "binary_candidates", side_effect=lambda key: [cli] if key == ("claude", "cli") else [])):
        found = launch.desktop_conflicts(profile, desktop)
    assert [pid for pid, _ in found] == [1]


def test_windows_conflicts_ignore_the_terminal_client_by_path(tmp_path):
    cli = tmp_path / "claude.exe"
    cli.touch()
    desktop = tmp_path / "app" / "Claude.exe"
    profile = Profile("a" * 32, "claude", "n", "desktop")
    rows = [(1, "claude.exe", str(cli)), (2, "Claude.exe", str(desktop)), (3, "Claude.exe", "")]
    with (patch.object(launch.sys, "platform", "win32"), patch.object(launch, "desktop_processes", return_value=rows),
          patch.object(launch, "binary_candidates", side_effect=lambda key: [cli] if key == ("claude", "cli") else [])):
        found = launch.desktop_conflicts(profile, desktop)
    assert [pid for pid, _ in found] == [2, 3]


@pytest.mark.parametrize("service, path, listed", [
    ("claude", r"C:\Users\u\.vscode\extensions\anthropic.claude-code-2.1.3-win32-x64\resources\native-binary\claude.exe", False),
    ("claude", r"C:\hub\sessions\a\claude-desktop\claude-code\2.1.358\f\claude.exe", False),
    ("claude", r"C:\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe", False),
    ("claude", r"C:\Program Files\WindowsApps\Claude_20.1_x64__p\app\Claude.exe", True),
    ("chatgpt", r"C:\Users\u\.vscode\extensions\openai.chatgpt-1.2\bin\windows-x86_64\codex.exe", False),
    ("chatgpt", r"C:\Program Files\WindowsApps\OpenAI.Codex_26\app\resources\codex.exe", False),
    ("chatgpt", r"C:\Program Files\WindowsApps\OpenAI.Codex_26\app\Codex.exe", True),
])
def test_conflicts_leave_out_embedded_terminal_clients(service, path, listed):
    profile = Profile("a" * 32, service, "n", "desktop")
    with (patch.object(launch.sys, "platform", "win32"), patch.object(launch, "binary_candidates", return_value=[]),
          patch.object(launch, "desktop_processes", return_value=[(7, path.rsplit("\\", 1)[1], path)])):
        assert bool(launch.desktop_conflicts(profile, Path("C:/other/Client.exe"))) is listed


def test_posix_conflicts_leave_out_an_embedded_terminal_client():
    desktop = "/Applications/Claude.app/Contents/MacOS/Claude"
    rows = [(1, "", desktop), (2, "", "/Users/u/Library/Application Support/Claude/claude-code/2.1/claude --print x")]
    profile = Profile("a" * 32, "claude", "n", "desktop")
    with (patch.object(launch.sys, "platform", "darwin"), patch.object(launch, "binary_candidates", return_value=[]),
          patch.object(launch, "desktop_processes", return_value=rows)):
        assert [pid for pid, _ in launch.desktop_conflicts(profile, Path(desktop))] == [1]


def test_windows_process_listing_reports_executable_paths():
    output = "5\tClaude.exe\tC:\\Apps\\Claude.exe\r\n6\tx.exe\r\n"
    with patch.object(platform_tools.sys, "platform", "win32"), patch.object(platform_tools, "powershell", return_value=output):
        assert platform_tools.desktop_processes() == [(5, "Claude.exe", "C:\\Apps\\Claude.exe"), (6, "x.exe", "")]


# ---------------------------------------------------------------- store and transfer hardening


def test_a_newer_schema_number_is_left_alone(tmp_path):
    data = store.Store(tmp_path)
    with data.connection() as db:
        db.execute(f"PRAGMA user_version = {store.SCHEMA_VERSION + 1}")
    with store.Store(tmp_path).connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == store.SCHEMA_VERSION + 1


def test_old_profile_database_is_copied_before_it_is_upgraded(tmp_path):
    database = tmp_path / "profiles.sqlite3"
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("CREATE TABLE profiles (id TEXT PRIMARY KEY, service TEXT, name TEXT, name_key TEXT, mode TEXT)")
        db.execute("INSERT INTO profiles VALUES ('a', 'claude', 'Work', 'work', 'web')")
        db.execute("PRAGMA user_version = 2")
    profiles = store.Store(tmp_path).profiles()
    assert [p.name for p in profiles] == ["Work"]
    backup = tmp_path / "profiles.sqlite3.v2.bak"
    with closing(sqlite3.connect(backup)) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
    store.Store(tmp_path)  # current schema: no new copy
    assert [p.name for p in tmp_path.glob("*.bak")] == [backup.name]


def test_database_copy_is_atomic_and_refuses_a_target_in_use(tmp_path):
    source, target = tmp_path / "s.sqlite", tmp_path / "t.sqlite"
    for path, value in ((source, "new"), (target, "old")):
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE t (v)")
            db.execute("INSERT INTO t VALUES (?)", (value,))
    holder = sqlite3.connect(target)
    holder.execute("BEGIN EXCLUSIVE")
    try:
        with pytest.raises(OSError, match="in use"):
            transfer.copy_database(source, target)
    finally:
        holder.rollback()
        holder.close()
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT v FROM t").fetchone()[0] == "old"
    assert not list(tmp_path.glob("*.tmp"))
    transfer.copy_database(source, target)
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT v FROM t").fetchone()[0] == "new"


def test_claude_msix_activation_needs_the_start_menu_identity():
    with patch.object(launch, "powershell", return_value="Other_abc!App\r\n"), pytest.raises(OSError, match="app identity"):
        launch.activate_claude_msix(["Claude.exe", "--user-data-dir=x"])


CLAUDE_APP, OTHER_CLAUDE_APP = "Claude_pzs8sxrjxfjjc!Claude", "AnthropicPBC.Claude_fnn82j28hfe8t!Claude"


@pytest.mark.parametrize("entries, folder, expected", [
    ([CLAUDE_APP], "Claude_2.0_x64__pzs8sxrjxfjjc", CLAUDE_APP),
    ([OTHER_CLAUDE_APP], "AnthropicPBC.Claude_2.0_x64__fnn82j28hfe8t", OTHER_CLAUDE_APP),
    ([OTHER_CLAUDE_APP, CLAUDE_APP], "Claude_2.0_x64__pzs8sxrjxfjjc", CLAUDE_APP),
    ([CLAUDE_APP, OTHER_CLAUDE_APP], "AnthropicPBC.Claude_2.0_x64__fnn82j28hfe8t", OTHER_CLAUDE_APP),
    ([OTHER_CLAUDE_APP, CLAUDE_APP], "Claude", CLAUDE_APP),
    ([CLAUDE_APP], "AnthropicPBC.Claude_2.0_x64__fnn82j28hfe8t", None),
], ids=["current", "other", "both-current-runs", "both-other-runs", "unknown-folder", "never-the-other-app"])
def test_claude_activation_uses_the_identity_of_the_detected_program(tmp_path, entries, folder, expected):
    program = tmp_path / "WindowsApps" / folder / "app" / "Claude.exe"
    assert launch.claude_app_id("Other_abc!App\r\n" + "\r\n".join(entries), program) == expected


@pytest.mark.parametrize("found", [
    ["Claude_20.1.0.0_x64__pzs8sxrjxfjjc"],
    ["AnthropicPBC.Claude_20.1.0.0_x64__fnn82j28hfe8t"],
    ["Claude_20.1.0.0_x64__pzs8sxrjxfjjc", "AnthropicPBC.Claude_21.0.0.0_x64__fnn82j28hfe8t"],
], ids=["current", "other", "both"])
def test_windows_package_finds_either_claude_identity(tmp_path, found):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "Claude.exe").touch()
    with (patch.object(launch, "powershell", return_value="\r\n".join(found) + "\r\n") as powershell,
          patch.object(launch, "windows_package_path", return_value=tmp_path) as package_path):
        assert launch.windows_package(("claude", "desktop")) == tmp_path / "app" / "Claude.exe"
    package_path.assert_called_once_with(found[0])
    script = powershell.call_args.args[0]
    assert script.index("-Name 'Claude'") < script.index("-Name 'AnthropicPBC.Claude'")


def test_windows_package_blocks_the_known_bad_claude_version():
    for name in ("Claude", "AnthropicPBC.Claude"):
        with (patch.object(launch, "powershell", return_value=f"{name}_2.42304.1.0_x64__publisher\n"),
              pytest.raises(ValueError, match="Update Claude Desktop")):
            launch.windows_package(("claude", "desktop"))
    with patch.object(launch, "powershell", return_value=""):
        assert launch.windows_package(("claude", "desktop")) is None
    assert launch.windows_package(("gemini", "ide")) is None


@pytest.mark.parametrize("name", ["ChatGPT.exe", "Codex.exe"])
def test_windows_package_uses_package_identity_without_reading_install_location(tmp_path, name):
    full_name = "OpenAI.Codex_26.1120.6357.0_x64__publisher"
    binary = tmp_path / "app" / name
    binary.parent.mkdir()
    binary.touch()
    with (patch.object(launch, "powershell", return_value=f"{full_name}\n") as powershell,
          patch.object(launch, "windows_package_path", return_value=tmp_path) as package_path):
        assert launch.windows_package(("chatgpt", "desktop")) == binary
    package_path.assert_called_once_with(full_name)
    assert "Sort-Object Version -Descending" in powershell.call_args.args[0]
    assert "-ExpandProperty PackageFullName" in powershell.call_args.args[0]
    assert "InstallLocation" not in powershell.call_args.args[0]
    assert powershell.call_args.kwargs["timeout"] == 30


def test_store_detection_timeout_keeps_standalone_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("ProgramFiles", raising=False)
    profile = Profile("", "chatgpt", "Audit", "desktop")
    standalone = tmp_path / "Programs" / "Codex" / "Codex.exe"
    with (patch.object(launch.sys, "platform", "win32"),
          patch.object(launch, "powershell", side_effect=subprocess.TimeoutExpired(["powershell"], 30))):
        with pytest.raises(OSError, match="Windows Store detection for OpenAI.Codex timed out after 30 seconds"):
            launch.find_binary(profile)
        standalone.parent.mkdir(parents=True)
        standalone.write_bytes(b"MZ")
        standalone.chmod(0o755)  # executable() checks X_OK, which Linux enforces.
        assert launch.find_binary(profile) == standalone


def test_local_command_isolates_each_product(tmp_path):
    data = store.Store(tmp_path / "s")
    client = tmp_path / "client"
    client.touch()
    client.chmod(0o755)
    cases = {("claude", "cli"): "CLAUDE_CONFIG_DIR", ("chatgpt", "cli"): "CODEX_HOME", ("gemini", "gemini-cli"): "GEMINI_CLI_HOME"}
    for (service, mode), variable in cases.items():
        profile = data.profile(data.save(service, "P", mode, executable=str(client), workdir=str(tmp_path)))
        command = launch.local_command(data, profile)
        assert variable in command.env and str(data.directory(profile)) in command.env[variable]
    login = data.profile(data.save("claude", "Login", "cli", executable=str(client)))
    assert launch.local_command(data, login, login=True).argv[1:] == ["auth", "login"]
    desktop = data.profile(data.save("claude", "D", "desktop", executable=str(client)))
    assert launch.local_command(data, desktop).argv[1].startswith("--user-data-dir=")
    with pytest.raises(ValueError, match="desktop client"):
        launch.local_command(data, desktop, login=True)
    ide = data.profile(data.save("gemini", "I", "ide", executable=str(client), workdir=str(tmp_path)))
    assert any(arg.startswith("--extensions-dir=") for arg in launch.local_command(data, ide).argv)


def test_run_cli_wraps_windows_scripts_and_reports_the_exit_code(tmp_path):
    data = store.Store(tmp_path / "s")
    profile = data.profile(data.save("claude", "P", "cli", executable=str(tmp_path / "x"), workdir=str(tmp_path)))
    command = launch.Command([str(tmp_path / "claude.cmd"), "auth", "login"], {}, tmp_path)
    done = subprocess.CompletedProcess([], 3)
    # Simulate Windows in the CLI wrapper while the store uses the host's file lock.
    with (patch.object(launch, "local_command", return_value=command),
          patch.object(launch, "sys", SimpleNamespace(platform="win32")),
          patch.object(launch.subprocess, "run", return_value=done) as run, patch("builtins.print")):
        assert launch.run_cli(data, profile, True) == 3
    argv = run.call_args.args[0]
    assert "AI_HUB_PROGRAM" in run.call_args.kwargs["env"] and argv[1:3] == ["-NoProfile", "-Command"]
    with pytest.raises(ValueError, match="terminal client"):
        launch.run_cli(data, data.profile(data.save("claude", "W", "web")), False)


def test_open_profile_dispatches_each_desktop_starter(tmp_path):
    data = store.Store(tmp_path / "s")
    client = tmp_path / "client"
    client.touch()
    client.chmod(0o755)
    for service, starter in (("claude", "start_claude_desktop"), ("chatgpt", "start_chatgpt_desktop"), ("gemini", "detached")):
        profile = data.profile(data.save(service, "D", "desktop", executable=str(client)))
        with patch.object(launch, starter) as start:
            launch.open_profile(data, profile)
        start.assert_called_once()
    cli = data.profile(data.save("claude", "C", "cli", executable=str(client)))
    with patch.object(launch, "open_terminal") as terminal:
        launch.open_profile(data, cli, login=True)
    terminal.assert_called_once_with(cli.id, True)


def test_chatgpt_desktop_publishes_the_environment_only_for_the_windows_package(tmp_path):
    names = ("CODEX_HOME", "CODEX_SQLITE_HOME", "CODEX_ELECTRON_USER_DATA_PATH")
    command = launch.Command(["C:/Program Files/WindowsApps/Codex/Codex.exe"], dict.fromkeys(names, "x"), tmp_path)
    with (patch.object(launch.sys, "platform", "win32"), patch.object(launch, "temporary_user_environment") as scope,
          patch.object(launch, "detached") as spawn):
        launch.start_chatgpt_desktop(command)
    scope.assert_called_once()
    spawn.assert_called_once()
    plain = launch.Command(["/opt/codex"], {}, tmp_path)
    with patch.object(launch, "temporary_user_environment") as scope, patch.object(launch, "detached") as spawn:
        launch.start_chatgpt_desktop(plain)
    scope.assert_not_called()
    spawn.assert_called_once()


# ---------------------------------------------------------------- Codex CLI installed by WinGet


CODEX_CLI = Profile("synthetic", "chatgpt", "Work", "cli")


def program(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"MZ")
    path.chmod(0o755)  # executable() checks X_OK, which Linux enforces.
    return path


@pytest.fixture
def winget(tmp_path, monkeypatch):
    """A synthetic Windows user with no `codex` anywhere else; returns the WinGet packages folder."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setattr(launch.sys, "platform", "win32")
    monkeypatch.setattr(launch.Path, "home", lambda: tmp_path / "home")
    monkeypatch.setattr(launch.shutil, "which", lambda name: None)
    return tmp_path / "local" / "Microsoft" / "WinGet" / "Packages"


@pytest.mark.parametrize("arch", ["x86_64", "aarch64"])
def test_codex_cli_is_found_in_the_winget_package_folder_without_its_helpers(winget, arch):
    package = winget / "OpenAI.Codex_Microsoft.Winget.Source_publisher"
    for helper in ("codex-code-mode-host.exe", "codex-command-runner.exe", "codex-windows-sandbox-setup.exe",
                   f"codex-command-runner-{arch}-pc-windows-msvc.exe"):
        program(package / helper)
    program(winget / "Other.Package_publisher" / f"codex-{arch}-pc-windows-msvc.exe")
    with pytest.raises(OSError, match="Client not found"):
        launch.find_binary(CODEX_CLI)
    binary = program(package / f"codex-{arch}-pc-windows-msvc.exe")
    assert launch.find_binary(CODEX_CLI) == binary
    # The desktop app's process checks must know this terminal client despite its file name.
    desktop = Profile("synthetic", "chatgpt", "Work", "desktop")
    assert launch.os.path.normcase(str(binary.resolve())) in launch.cli_executables(desktop)


def test_several_winget_codex_packages_have_a_fixed_order(winget):
    name = "codex-x86_64-pc-windows-msvc.exe"
    second = program(winget / "OpenAI.Codex_b" / name)
    first = program(winget / "OpenAI.Codex_a" / name)
    assert launch.winget_codex() == [first, second]
    assert launch.find_binary(CODEX_CLI) == first


def test_codex_elsewhere_keeps_priority_over_the_winget_folder(winget, tmp_path, monkeypatch):
    packaged = program(winget / "OpenAI.Codex_a" / "codex-x86_64-pc-windows-msvc.exe")
    for other in (tmp_path / "roaming" / "npm" / "codex.cmd",
                  tmp_path / "local" / "Programs" / "OpenAI" / "Codex" / "bin" / "codex.exe",
                  tmp_path / "home" / ".local" / "bin" / "codex.exe"):
        program(other)
        assert launch.find_binary(CODEX_CLI) == other
    on_path = program(tmp_path / "path" / "codex.exe")
    monkeypatch.setattr(launch.shutil, "which", lambda name: str(on_path))
    assert launch.find_binary(CODEX_CLI) == on_path
    assert list(launch.binary_candidates(("chatgpt", "cli")))[-1] == packaged


@pytest.mark.parametrize("state", ["missing", "empty", "unreadable"])
def test_an_unusable_winget_folder_reports_the_usual_client_not_found(winget, monkeypatch, state):
    if state != "missing":
        (winget / "OpenAI.Codex_a").mkdir(parents=True)
    if state == "unreadable":
        def denied(*_):
            raise PermissionError("synthetic")
        monkeypatch.setattr(launch.Path, "glob", denied)
    with pytest.raises(OSError, match="Client not found. Install it"):
        launch.find_binary(CODEX_CLI)


def test_the_winget_codex_folder_serves_only_the_codex_cli_on_windows(winget, monkeypatch):
    binary = program(winget / "OpenAI.Codex_a" / "codex-x86_64-pc-windows-msvc.exe")
    for key in (("claude", "cli"), ("gemini", "cli"), ("gemini", "gemini-cli")):
        assert binary not in list(launch.binary_candidates(key))
    for system in ("linux", "darwin"):
        monkeypatch.setattr(launch.sys, "platform", system)
        assert binary not in list(launch.binary_candidates(("chatgpt", "cli")))
