from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from profile_switch import launch, platform_tools, store
from profile_switch.catalog import CLI_NAMES, TARGETS, URLS


@contextmanager
def open_database(path):
    """Commit on success and always close; sqlite3's own context manager never closes."""
    with closing(sqlite3.connect(path)) as db, db:
        yield db


class HubTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.store = store.Store(self.root / "data with spaces")
        self.client = self.root / "Client executable"
        self.client.touch()

    def add(self, service, mode, name="Lavoro", **kwargs):
        return self.store.profile(self.store.save(service, name, mode, **kwargs))

    def test_each_web_target_opens_an_isolated_browser_directory(self):
        profiles = [self.add(*key) for key in URLS]
        with (patch.object(launch, "browser_path", return_value=self.client),
              patch.object(launch, "detached") as spawn):
            for profile in profiles:
                launch.open_profile(self.store, profile)
        commands = [call.args[0] for call in spawn.call_args_list]
        for profile, command in zip(profiles, commands, strict=True):
            self.assertIn(f"--user-data-dir={self.store.directory(profile) / 'browser'}", command)
            self.assertIn(f"--app={URLS[profile.service, profile.mode]}", command)
        self.assertEqual(len(set(p.id for p in profiles)), len(profiles))

    def test_browser_reset_restores_detection_without_saving_the_detected_path(self):
        stale = self.root / "missing browser"
        self.store.save_browser(stale)
        with (patch.object(launch, "browser_candidates", return_value=[self.client]) as candidates,
              patch.object(launch, "executable", side_effect=lambda path: path == self.client)):
            with self.assertRaisesRegex(OSError, "use browser auto-detection"):
                launch.browser_path(self.store)
            candidates.assert_not_called()

            self.store.clear_browser()
            self.assertEqual(launch.browser_path(self.store), self.client)
            self.assertIsNone(self.store.browser())
            self.assertEqual(launch.browser_path(self.store), self.client)
            self.assertEqual(candidates.call_count, 2)

    def test_documented_cli_homes_and_independent_codex_login(self):
        first = self.add("chatgpt", "cli", "Lavoro", workdir=str(self.root))
        second = self.add("chatgpt", "cli", "Personale")
        claude = self.add("claude", "cli")
        gemini = self.add("gemini", "gemini-cli")
        with (patch.object(launch, "find_binary", return_value=self.client),
              patch.dict(os.environ, {"ANTHROPIC_API_KEY": "example", "OPENAI_API_KEY": "example", "GEMINI_API_KEY": "example"})):
            work = launch.local_command(self.store, first, login=True)
            personal = launch.local_command(self.store, second)
            anthropic = launch.local_command(self.store, claude, login=True)
            google = launch.local_command(self.store, gemini, login=True)
        self.assertEqual(work.argv[1:], ["login", "--device-auth"])
        self.assertEqual(work.cwd, self.root)
        self.assertNotEqual(work.env["CODEX_HOME"], personal.env["CODEX_HOME"])
        for command in (work, personal):
            self.assertNotIn("OPENAI_API_KEY", command.env)
            self.assertEqual(command.env["CODEX_HOME"], command.env["CODEX_SQLITE_HOME"])
            self.assertIn('cli_auth_credentials_store = "file"', (Path(command.env["CODEX_HOME"]) / "config.toml").read_text())
        self.assertEqual(anthropic.argv[1:], ["auth", "login"])
        self.assertEqual(Path(anthropic.env["CLAUDE_CONFIG_DIR"]), self.store.directory(claude) / "claude-code")
        self.assertNotIn("ANTHROPIC_API_KEY", anthropic.env)
        self.assertEqual(Path(google.env["GEMINI_CLI_HOME"]), self.store.directory(gemini) / "google-home")
        self.assertEqual(google.env["GEMINI_FORCE_FILE_STORAGE"], "true")
        self.assertNotIn("GEMINI_API_KEY", google.env)

    def test_all_desktop_targets_build_a_command_on_each_platform(self):
        for system in ("win32", "darwin", "linux"):
            for service, entries in TARGETS.items():
                for mode, target in entries.items():
                    if target.kind != "desktop":
                        continue
                    with self.subTest(system=system, service=service, mode=mode):
                        profile = self.add(service, mode, system, workdir=str(self.root))
                        with (patch.object(launch, "find_binary", return_value=self.client),
                              patch.object(launch.sys, "platform", system)):
                            command = launch.local_command(self.store, profile)
                        folder = self.store.directory(profile)
                        state = folder / ("claude-desktop" if service == "claude" else "desktop")
                        self.assertIn(f"--user-data-dir={state}", command.argv)
                        self.assertTrue(state.is_dir())
                        if service == "claude" and system == "darwin":
                            self.assertEqual(command.env["CLAUDE_USER_DATA_DIR"], str(state))
                        if service == "chatgpt":
                            self.assertEqual(command.env["CODEX_ELECTRON_USER_DATA_PATH"], str(state))
                            self.assertEqual(command.env["CODEX_HOME"], str(folder / "codex"))
                        if mode == "ide":
                            self.assertIn(f"--extensions-dir={folder / 'extensions'}", command.argv)
                            self.assertEqual(command.argv[-1], str(self.root))

    def test_google_advanced_clients_use_a_per_profile_home(self):
        first = self.add("gemini", "cli", "Personale")
        second = self.add("gemini", "cli", "Lavoro")
        with patch.object(launch, "find_binary", return_value=self.client):
            a = launch.local_command(self.store, first)
            b = launch.local_command(self.store, second)
        self.assertNotEqual(a.env["HOME"], b.env["HOME"])
        self.assertEqual(Path(a.env["HOME"]), self.store.directory(first) / "google-home")
        self.assertIn(("gemini", "cli"), CLI_NAMES)

    def test_migrates_existing_web_and_desktop_sessions_without_changing_paths(self):
        old = self.root / "previous"
        old.mkdir()
        first_id, second_id = "a" * 32, "b" * 32
        with open_database(old / "profiles.sqlite3") as db:
            db.executescript("""
                CREATE TABLE profiles (id TEXT PRIMARY KEY, service TEXT, name TEXT, name_key TEXT,
                    mode TEXT CHECK (mode IN ('web','desktop')), archived INTEGER DEFAULT 0);
                CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT);
                INSERT INTO settings VALUES ('browser', '/old/chrome');
            """)
            db.execute("INSERT INTO profiles VALUES (?, 'claude', 'Personale', 'personale', 'web', 1)", (first_id,))
            db.execute("INSERT INTO profiles VALUES (?, 'claude', 'Desktop', 'desktop', 'desktop', 0)", (second_id,))
        db.close()
        browser = old / "sessions" / first_id / "browser"
        browser.mkdir(parents=True)
        (browser / "state").touch()
        migrated = store.Store(old)
        self.assertEqual(migrated.profile(first_id).mode, "chat")
        self.assertEqual(migrated.profile(second_id).mode, "desktop")
        self.assertTrue((migrated.directory(migrated.profile(first_id)) / "browser" / "state").is_file())
        self.assertEqual(migrated.browser(), Path("/old/chrome"))
        self.assertEqual(store.Store(old).profiles(), migrated.profiles())
        self.assertTrue(migrated.save("claude", "Personale", "web"))

    def test_obsolete_duo_column_is_dropped_and_profiles_are_kept(self):
        old = self.root / "v2"
        old.mkdir()
        identifier = "c" * 32
        with open_database(old / "profiles.sqlite3") as db:
            db.executescript("""
                CREATE TABLE profiles (id TEXT PRIMARY KEY, service TEXT NOT NULL, name TEXT NOT NULL,
                    name_key TEXT NOT NULL, mode TEXT NOT NULL, executable TEXT NOT NULL DEFAULT '',
                    workdir TEXT NOT NULL DEFAULT '', legacy_duo INTEGER NOT NULL DEFAULT 0);
                CREATE UNIQUE INDEX one_duo_profile ON profiles(legacy_duo) WHERE legacy_duo = 1;
            """)
            db.execute("INSERT INTO profiles VALUES (?, 'claude', 'Work', 'work', 'desktop', '', ?, 1)",
                       (identifier, str(self.root)))
        db.close()
        migrated = store.Store(old)
        self.assertEqual(migrated.profile(identifier).workdir, str(self.root))
        with open_database(old / "profiles.sqlite3") as db:
            self.assertNotIn("legacy_duo", [row[1] for row in db.execute("PRAGMA table_info(profiles)")])
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], store.SCHEMA_VERSION)
        db.close()

    def test_upgrade_adds_the_developer_flag_to_older_profiles(self):
        old = self.root / "v3"
        old.mkdir()
        identifier = "d" * 32
        with open_database(old / "profiles.sqlite3") as db:
            db.executescript("""
                CREATE TABLE profiles (id TEXT PRIMARY KEY, service TEXT NOT NULL, name TEXT NOT NULL,
                    name_key TEXT NOT NULL, mode TEXT NOT NULL, executable TEXT NOT NULL DEFAULT '',
                    workdir TEXT NOT NULL DEFAULT '', UNIQUE (service, mode, name_key));
                PRAGMA user_version = 3;
            """)
            db.execute("INSERT INTO profiles VALUES (?, 'claude', 'Work', 'work', 'desktop', '', '')", (identifier,))
        db.close()
        migrated = store.Store(old)
        profile = migrated.profile(identifier)
        self.assertEqual(profile.name, "Work")
        self.assertFalse(profile.developer)
        with open_database(old / "profiles.sqlite3") as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], store.SCHEMA_VERSION)
        db.close()

    def test_developer_flag_round_trips_and_is_limited_to_claude_desktop(self):
        profile = self.add("claude", "desktop", developer=True)
        self.assertTrue(profile.developer)
        self.assertFalse(self.add("claude", "desktop", "Plain").developer)
        for service, mode in (("claude", "cli"), ("chatgpt", "desktop")):
            with self.assertRaisesRegex(ValueError, "Only a Claude Desktop profile"):
                self.store.save(service, "Marked", mode, developer=True)
        self.store.save("claude", profile.name, "desktop", developer=False, previous=profile)
        self.assertFalse(self.store.profile(profile.id).developer)

    def test_upgrade_adds_the_devtools_flag_to_older_profiles(self):
        old = self.root / "v4"
        old.mkdir()
        identifier = "e" * 32
        with open_database(old / "profiles.sqlite3") as db:
            db.executescript("""
                CREATE TABLE profiles (id TEXT PRIMARY KEY, service TEXT NOT NULL, name TEXT NOT NULL,
                    name_key TEXT NOT NULL, mode TEXT NOT NULL, executable TEXT NOT NULL DEFAULT '',
                    workdir TEXT NOT NULL DEFAULT '', developer INTEGER NOT NULL DEFAULT 0,
                    UNIQUE (service, mode, name_key));
                PRAGMA user_version = 4;
            """)
            db.execute("INSERT INTO profiles VALUES (?, 'claude', 'Work', 'work', 'desktop', '', '', 1)", (identifier,))
        db.close()
        migrated = store.Store(old)
        profile = migrated.profile(identifier)
        self.assertTrue(profile.developer)
        self.assertFalse(profile.devtools)
        with open_database(old / "profiles.sqlite3") as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], store.SCHEMA_VERSION)
        db.close()

    def test_devtools_flag_round_trips_and_is_limited_to_claude_desktop(self):
        profile = self.add("claude", "desktop", devtools=True)
        self.assertTrue(profile.devtools)
        self.assertFalse(self.add("claude", "desktop", "Plain").devtools)
        for service, mode in (("claude", "cli"), ("chatgpt", "desktop")):
            with self.assertRaisesRegex(ValueError, "Only a Claude Desktop profile"):
                self.store.save(service, "Marked", mode, devtools=True)
        self.store.save("claude", profile.name, "desktop", devtools=False, previous=profile)
        self.assertFalse(self.store.profile(profile.id).devtools)

    def test_open_writes_the_devtools_setting_of_claude_desktop(self):
        enabled = self.add("claude", "desktop", "On", devtools=True)
        disabled = self.add("claude", "desktop", "Off")
        codex = self.add("chatgpt", "desktop", "Codex")
        data = self.store.directory(enabled) / "claude-desktop"
        data.mkdir(parents=True)
        (data / "developer_settings.json").write_text(json.dumps({"other": 1, "allowDevTools": False}), encoding="utf-8")
        with (patch.object(launch, "find_binary", return_value=self.client),
              patch.object(launch, "start_claude_desktop"),
              patch.object(launch, "start_chatgpt_desktop")):
            launch.open_profile(self.store, enabled)
            launch.open_profile(self.store, disabled)
            launch.open_profile(self.store, codex)
        saved = json.loads((data / "developer_settings.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, {"other": 1, "allowDevTools": True})
        off = self.store.directory(disabled) / "claude-desktop" / "developer_settings.json"
        self.assertEqual(json.loads(off.read_text(encoding="utf-8")), {"allowDevTools": False})
        self.assertFalse((self.store.directory(codex) / "desktop" / "developer_settings.json").exists())

    def test_devtools_setting_replaces_a_corrupt_file_and_keeps_other_keys(self):
        data = self.root / "claude-desktop"
        data.mkdir()
        path = data / "developer_settings.json"
        for text in ("not json", json.dumps(["allowDevTools"])):
            path.write_text(text, encoding="utf-8")
            launch.write_claude_devtools(data, True)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"allowDevTools": True})
        path.write_text(json.dumps({"other": 1}), encoding="utf-8-sig")
        launch.write_claude_devtools(data, False)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"other": 1, "allowDevTools": False})

    def test_third_party_settings_are_read_only_from_a_valid_shared_config(self):
        config = self.root / "config.json"
        self.assertIsNone(launch.read_claude_third_party(None))
        self.assertIsNone(launch.read_claude_third_party(config))
        config.write_text(json.dumps({"deploymentMode": "3p"}), encoding="utf-8-sig")
        self.assertEqual(launch.read_claude_third_party(config), {"deploymentMode": "3p"})
        for text in ("not json", json.dumps(["3p"])):
            config.write_text(text, encoding="utf-8")
            self.assertIsNone(launch.read_claude_third_party(config))

    def test_third_party_config_location_follows_the_platform(self):
        name = "Claude-3p/claude_desktop_config.json"
        with (patch.object(launch.sys, "platform", "win32"),
              patch.dict(os.environ, {"LOCALAPPDATA": str(self.root / "local")})):
            self.assertEqual(launch.claude_third_party_config(), self.root / "local" / name)
        with (patch.object(launch.sys, "platform", "win32"), patch.dict(os.environ, {"LOCALAPPDATA": ""})):
            self.assertIsNone(launch.claude_third_party_config())
        with patch.object(launch.sys, "platform", "darwin"):
            self.assertEqual(launch.claude_third_party_config(),
                             Path.home() / "Library" / "Application Support" / name)
        with (patch.object(launch.sys, "platform", "linux"),
              patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.root / "xdg")})):
            self.assertEqual(launch.claude_third_party_config(), self.root / "xdg" / name)

    def third_party_open(self, mode, profile, running=(), login=False):
        """Open a profile with the shared config in this mode; return the config text afterwards and the start mock."""
        config = self.root / "claude_desktop_config.json"
        config.write_text(json.dumps({"deploymentMode": mode, "preferences": {"name": "è"}}), encoding="utf-8")
        with (patch.object(launch, "claude_third_party_config", return_value=config),
              patch.object(launch, "find_binary", return_value=self.client),
              patch.object(launch, "desktop_conflicts", return_value=list(running)),
              patch.object(launch, "start_chatgpt_desktop"),
              patch.object(launch, "start_claude_desktop") as start):
            try:
                launch.open_profile(self.store, profile, login=login)
            except (launch.ThirdPartyModeError, launch.ClientRunningError) as error:
                start.assert_not_called()
                return config.read_text(encoding="utf-8"), error
        self.assertEqual([path.name for path in self.root.glob("*.hub-tmp")], [])
        return config.read_text(encoding="utf-8"), None

    def test_open_switches_the_third_party_mode_while_claude_desktop_is_closed(self):
        plain = self.add("claude", "desktop", "Plain")
        developer = self.add("claude", "desktop", "Developer", developer=True)
        for before, profile, after in (("3p", plain, "1p"), ("1p", developer, "3p")):
            for login in (False, True):
                with self.subTest(before=before, login=login):
                    text, error = self.third_party_open(before, profile, login=login)
                    self.assertIsNone(error)
                    self.assertEqual(json.loads(text), {"deploymentMode": after, "preferences": {"name": "è"}})

    def test_third_party_mode_never_changes_while_claude_desktop_runs(self):
        plain = self.add("claude", "desktop", "Plain")
        developer = self.add("claude", "desktop", "Developer", developer=True)
        running = [(41, "Claude.exe")]
        for before, profile, message in (("3p", plain, "until that instance is closed"),
                                         ("1p", developer, "normal mode")):
            # Sign-in already requires a closed client, and its refusal offers to close the processes.
            for login, expected in ((False, message), (True, "Quit the other desktop instances")):
                with self.subTest(before=before, login=login):
                    text, error = self.third_party_open(before, profile, running, login)
                    self.assertRegex(str(error), expected)
                    self.assertEqual(json.loads(text)["deploymentMode"], before)
        for before, profile in (("3p", developer), ("1p", plain), ("3p", self.add("chatgpt", "desktop", "Codex"))):
            with self.subTest(before=before, matching=profile.name):
                text, error = self.third_party_open(before, profile, running)
                self.assertIsNone(error)
                self.assertEqual(json.loads(text)["deploymentMode"], before)

    def test_third_party_mode_is_not_written_without_a_readable_shared_config(self):
        developer = self.add("claude", "desktop", "Developer", developer=True)
        config = self.root / "claude_desktop_config.json"
        with (patch.object(launch, "claude_third_party_config", return_value=config),
              patch.object(launch, "desktop_conflicts") as conflicts):
            launch.set_claude_third_party(developer, self.client)
            self.assertFalse(config.exists())
            config.write_text("not json", encoding="utf-8")
            launch.set_claude_third_party(developer, self.client)
            self.assertEqual(config.read_text(encoding="utf-8"), "not json")
        conflicts.assert_not_called()

    def test_cannot_delete_a_cli_profile_while_its_lock_is_held(self):
        profile = self.add("claude", "cli")
        with self.store.lock(profile), self.assertRaisesRegex(OSError, "Close the terminal"):
            self.store.delete(profile)
        self.store.delete(profile)
        self.assertEqual(self.store.profiles(), [])

    def test_open_cli_hands_profile_to_terminal(self):
        profile = self.add("chatgpt", "cli")
        with (patch.object(launch, "find_binary", return_value=self.client),
              patch.object(launch, "open_terminal") as terminal):
            launch.open_profile(self.store, profile, login=True)
        terminal.assert_called_once_with(profile.id, True)

    def test_open_cli_reports_invalid_paths_before_opening_terminal(self):
        missing = self.root / "missing"
        cases = (
            ({"executable": str(missing)}, "Executable unavailable"),
            ({"workdir": str(missing)}, "Working directory unavailable"),
        )
        for index, (paths, message) in enumerate(cases):
            with self.subTest(message=message):
                profile = self.add("chatgpt", "cli", f"Profile {index}")
                self.store.save(profile.service, profile.name, profile.mode, previous=profile, **paths)
                with (patch.object(launch, "binary_candidates", return_value=[self.client]),
                      patch.object(launch, "executable", side_effect=lambda path: path == self.client),
                      patch.object(launch, "open_terminal") as terminal,
                      self.assertRaisesRegex(OSError, message)):
                    launch.open_profile(self.store, profile)
                terminal.assert_not_called()

    def test_desktop_login_refuses_another_instance_of_same_product(self):
        profile = self.add("claude", "desktop")
        with (patch.object(launch.sys, "platform", "linux"),
              patch.object(launch, "find_binary", return_value=self.client),
              patch.object(launch, "desktop_processes", return_value=[(7, "", '"C:\\Apps\\Claude.exe"')]),
              patch.object(launch, "detached") as spawn, self.assertRaisesRegex(OSError, "other desktop instances")):
            launch.open_profile(self.store, profile, login=True)
        spawn.assert_not_called()

    def test_windows_desktop_login_detects_claude_by_process_name(self):
        profile = self.add("claude", "desktop")
        with (patch.object(launch.sys, "platform", "win32"),
              patch.object(launch, "cli_executables", return_value=set()),
              patch.object(launch, "find_binary", return_value=self.client),
              patch.object(platform_tools, "powershell", return_value="10\tchrome.exe\r\n42\tclaude.exe\r\n"),
              patch.object(launch, "detached") as spawn,
              self.assertRaisesRegex(OSError, "Windows notification area")):
            launch.open_profile(self.store, profile, login=True)
        spawn.assert_not_called()

    @unittest.skipUnless(sys.platform == "win32", "Windows process list")
    def test_windows_process_list_reports_real_pids(self):
        self.assertIn(os.getpid(), [pid for pid, _name, _command in platform_tools.desktop_processes()])

    def test_running_client_error_lists_name_and_pid(self):
        profile = self.add("claude", "desktop")
        with (patch.object(launch.sys, "platform", "win32"),
              patch.object(launch, "cli_executables", return_value=set()),
              patch.object(platform_tools, "powershell", return_value="10\tchrome.exe\r\n42\tclaude.exe\r\n"),
              self.assertRaises(launch.ClientRunningError) as raised):
            launch.ensure_only_desktop_profile(profile, self.client)
        self.assertEqual(((42, "claude.exe"),), raised.exception.processes)

    def test_close_desktop_client_terminates_only_detected_pids(self):
        profile = self.add("claude", "desktop")
        with (patch.object(launch.sys, "platform", "win32"),
              patch.object(launch, "cli_executables", return_value=set()),
              patch.object(launch, "desktop_processes",
                           side_effect=[[(42, "claude.exe", ""), (10, "chrome.exe", "")], []]),
              patch.object(launch, "terminate_processes", return_value=[]) as kill):
            closed = launch.close_desktop_client(profile, self.client)
        kill.assert_called_once_with([42])
        self.assertEqual([(42, "claude.exe")], closed)

    @unittest.skipUnless(sys.platform == "win32", "Windows user environment")
    def test_temporary_user_environment_is_removed_after_start(self):
        import winreg
        name = "AIPROFILEHUB_TEST_VARIABLE"
        with platform_tools.temporary_user_environment({name: "1"}, hold=0):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                self.assertEqual("1", winreg.QueryValueEx(key, name)[0])
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            with self.assertRaises(FileNotFoundError):
                winreg.QueryValueEx(key, name)

    @unittest.skipUnless(sys.platform == "win32", "Windows user environment")
    def test_user_environment_left_by_a_crash_is_restored_at_next_start(self):
        import winreg
        name = "AIPROFILEHUB_TEST_LEFTOVER"
        journal = self.root / "journal.json"
        with self.assertRaises(KeyboardInterrupt):
            cm = platform_tools.temporary_user_environment({name: "1"}, hold=0, journal=journal)
            cm.__enter__()
            # Simulate a kill: the finally block never runs, so the journal and the value stay.
            raise KeyboardInterrupt
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                self.assertEqual("1", winreg.QueryValueEx(key, name)[0])
            self.assertTrue(journal.exists())
            self.assertTrue(platform_tools.restore_user_environment(journal))
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                with self.assertRaises(FileNotFoundError):
                    winreg.QueryValueEx(key, name)
            self.assertFalse(journal.exists())
            self.assertFalse(platform_tools.restore_user_environment(journal))
        finally:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass

    @unittest.skipUnless(sys.platform == "win32", "Windows user environment")
    def test_leftover_journal_is_restored_before_a_new_one_is_written(self):
        import winreg
        name = "AIPROFILEHUB_TEST_JOURNALED"
        journal = self.root / "journal.json"
        with self.assertRaises(KeyboardInterrupt):
            platform_tools.temporary_user_environment({name: "1"}, hold=0, journal=journal).__enter__()
            raise KeyboardInterrupt
        try:
            with platform_tools.temporary_user_environment({name: "2"}, hold=0, journal=journal):
                pass
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                with self.assertRaises(FileNotFoundError):
                    winreg.QueryValueEx(key, name)
        finally:
            platform_tools.restore_user_environment(journal)
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass

    @unittest.skipUnless(sys.platform == "win32", "Windows user environment")
    def test_main_restores_leftover_user_environment_before_the_ui(self):
        from types import SimpleNamespace
        from profile_switch import app, claude_links
        for restored, logged in ((True, ["user-environment-restored"]), (False, [])):
            calls = []
            fake_ui = SimpleNamespace(run=lambda smoke_test=False, calls=calls: calls.append("ui") or 0)

            def fake_restore(journal, restored=restored, calls=calls):
                calls.append(("restore", Path(journal)))
                return restored

            with (patch.object(app, "data_root", return_value=self.root),
                  patch.object(platform_tools, "restore_user_environment", side_effect=fake_restore),
                  patch.object(claude_links, "log_event", side_effect=lambda m, calls=calls: calls.append(("log", m))),
                  patch.dict(sys.modules, {"profile_switch.ui": fake_ui})):
                self.assertEqual(0, app.main([]))
            self.assertEqual(("restore", self.root / platform_tools.USER_ENVIRONMENT_JOURNAL), calls[0])
            self.assertEqual(logged, [c[1] for c in calls if c[0:1] == ("log",)])
            self.assertEqual("ui", calls[-1])

    @unittest.skipUnless(sys.platform == "win32", "Windows profile directory ACL")
    def test_windows_private_directory_grants_access_to_the_user_sid(self):
        folder = self.root / "sessions" / "profile"
        platform_tools.private_directory(folder)
        platform_tools.private_directory(folder)
        path = str(folder).replace("'", "''")
        # Compare resolved SIDs: SDDL shortens well-known accounts (for example RID 500 to "LA").
        rules = platform_tools.powershell(
            f"$acl = [IO.Directory]::GetAccessControl('{path}'); $acl.AreAccessRulesProtected; "
            "$acl.GetAccessRules($true, $false, [Security.Principal.SecurityIdentifier]) | "
            "ForEach-Object { '{0}|{1}|{2}|{3}' -f $_.IdentityReference.Value, $_.AccessControlType, "
            "$_.FileSystemRights, $_.InheritanceFlags }").splitlines()
        self.assertEqual("True", rules[0])
        entries = [line.split("|") for line in rules[1:]]
        self.assertIn([platform_tools.windows_user_sid(), "Allow", "FullControl", "ContainerInherit, ObjectInherit"], entries)
        self.assertNotIn("S-1-3-4", [entry[0] for entry in entries])  # Owner Rights

    @unittest.skipUnless(sys.platform == "win32", "Windows profile directory ACL")
    def test_windows_private_directory_repairs_a_folder_from_an_older_hub(self):
        import subprocess
        folder = self.root / "sessions" / "legacy"
        child = folder / "codex"
        child.mkdir(parents=True)
        (child / "config.toml").write_text("", encoding="utf-8")
        # The ACL older builds created: SYSTEM, Administrators and Owner Rights, no user entry.
        subprocess.run(["icacls", str(folder), "/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F",
                        "*S-1-5-32-544:(OI)(CI)F", "*S-1-3-4:(OI)(CI)F", "/Q"], check=True, capture_output=True)
        subprocess.run(["icacls", str(folder), "/remove:g", f"*{platform_tools.windows_user_sid()}", "/T", "/Q"],
                       check=True, capture_output=True)
        sid = platform_tools.windows_user_sid()
        aliases = {sid} | ({"LA"} if sid.endswith("-500") else set())  # SDDL shortens RID 500 (CI runners)

        def has_user(path):
            sddl = platform_tools.windows_directory_sddl(path)
            return any(f";;;{alias})" in sddl for alias in aliases)

        self.assertFalse(has_user(child / "config.toml"))
        platform_tools.private_directory(folder)
        self.assertTrue(has_user(folder))
        self.assertTrue(has_user(child / "config.toml"))  # inherited
        self.assertFalse(platform_tools.repair_windows_private_directory(folder))  # checked once

    def test_claude_msix_falls_back_to_activation_when_direct_start_is_denied(self):
        binary = self.root / "WindowsApps" / "Claude" / "app" / "Claude.exe"
        args = [str(binary), f"--user-data-dir={self.root / 'profile'}"]
        command = launch.Command(args, {}, self.root)
        with (patch.object(launch.sys, "platform", "win32"),
              patch.object(launch, "cli_executables", return_value=set()),
              patch.object(launch, "detached", side_effect=PermissionError),
              patch.object(launch, "activate_claude_msix") as activate):
            launch.start_claude_desktop(command)
        activate.assert_called_once_with(args[1:])

    def test_native_codex_settings_are_not_overwritten(self):
        profile = self.add("chatgpt", "cli")
        folder = self.store.directory(profile)
        home = Path(launch.codex_home(folder))
        config = home / "config.toml"
        config.write_text('cli_auth_credentials_store = "keyring"\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "cli_auth_credentials_store"):
            launch.codex_home(folder)
        self.assertIn('"keyring"', config.read_text())

    def test_terminal_commands_preserve_arguments_and_spaces(self):
        argv = [str(self.client), "--session", "a" * 32, "--login"]
        with patch.object(platform_tools.sys, "platform", "win32"):
            self.assertEqual(platform_tools.terminal_command(argv), argv)
        with patch.object(platform_tools.sys, "platform", "darwin"):
            self.assertIn(f"'{self.client}'", platform_tools.terminal_command(argv)[-1])
        with (patch.object(platform_tools.sys, "platform", "linux"),
              patch.object(platform_tools.shutil, "which", side_effect=lambda name: "/usr/bin/xterm" if name == "xterm" else None)):
            self.assertEqual(platform_tools.terminal_command(argv), ["/usr/bin/xterm", "-e", *argv])


if __name__ == "__main__":
    unittest.main()
