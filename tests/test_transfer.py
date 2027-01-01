import pytest
from contextlib import closing, contextmanager
import json
import os
from threading import Event
import sqlite3
import tomllib
from types import SimpleNamespace
from unittest.mock import patch

from profile_switch import transfer
from profile_switch.store import Profile


@contextmanager
def open_database(path):
    """Commit on success and always close; sqlite3's own context manager never closes."""
    with closing(sqlite3.connect(path)) as db, db:
        yield db


def profile(service, mode):
    return Profile("d" * 32, service, "Test", mode)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def pick(home, folder, service, mode, key):
    return [c for c in transfer.categories(profile(service, mode), folder, home) if c.key == key]


def scope(home, folder, service, mode):
    return transfer.restore_scope(profile(service, mode), folder, home)


def test_claude_mcp_import_is_additive_and_skips_identity(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".claude.json", json.dumps({
        "oauthAccount": {"email": "a@example.test"}, "userID": "u",
        "mcpServers": {"one": {"command": "x"}, "two": {"command": "y"}},
        "projects": {"/repo": {"mcpServers": {"p": {"command": "z"}}, "history": ["secret prompt"],
                               "hasTrustDialogAccepted": True}}}))
    write(folder / "claude-code" / ".claude.json", json.dumps({"mcpServers": {"one": {"command": "different"}}}))
    report = transfer.transfer(pick(home, folder, "claude", "cli", "mcp"), transfer.IMPORT, tmp_path / "backups")
    result = json.loads((folder / "claude-code" / ".claude.json").read_text(encoding="utf-8"))
    assert result["mcpServers"]["one"] == {"command": "different"}
    assert result["mcpServers"]["two"] == {"command": "y"}
    assert result["projects"]["/repo"] == {"mcpServers": {"p": {"command": "z"}}, "hasTrustDialogAccepted": True}
    assert "oauthAccount" not in result and "userID" not in result
    assert any("mcpServers.one" in item for item in report.conflicts)
    assert report.backup is not None


@pytest.mark.parametrize("direction", [transfer.IMPORT, transfer.EXPORT])
def test_claude_settings_transfer_skips_credential_helpers(tmp_path, direction):
    home, folder = tmp_path / "home", tmp_path / "profile"
    native, profiled = home / ".claude" / "settings.json", folder / "claude-code" / "settings.json"
    source, target = (native, profiled) if direction == transfer.IMPORT else (profiled, native)
    write(source, json.dumps({"theme": "dark", "apiKeyHelper": "get-key",
                              "customHeadersHelper": "print-gateway-headers"}))
    transfer.transfer(pick(home, folder, "claude", "cli", "settings"), direction, tmp_path / "backups")
    assert json.loads(target.read_text(encoding="utf-8")) == {"theme": "dark"}


def test_history_copy_skips_credentials_and_existing_files(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".claude" / "projects" / "repo" / "a.jsonl", "new")
    write(home / ".claude" / "projects" / "repo" / ".credentials.json", "token")
    write(home / ".claude" / "history.jsonl", "source")
    write(folder / "claude-code" / "history.jsonl", "kept")
    report = transfer.transfer(pick(home, folder, "claude", "cli", "history"), transfer.IMPORT, tmp_path / "b")
    assert (folder / "claude-code" / "projects" / "repo" / "a.jsonl").read_text(encoding="utf-8") == "new"
    assert not (folder / "claude-code" / "projects" / "repo" / ".credentials.json").exists()
    assert (folder / "claude-code" / "history.jsonl").read_text(encoding="utf-8") == "kept"
    assert report.skipped


def test_codex_config_merge_keeps_credential_store_and_adds_servers(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".codex" / "config.toml", 'model = "m"\napi_token = "x"\n\n[mcp_servers.alpha]\ncommand = "a"\n'
          '[mcp_servers.alpha.env]\nKEY = "v"\n\n[mcp_servers.beta]\ncommand = "b"\n')
    write(folder / "codex" / "config.toml", 'cli_auth_credentials_store = "file"\n\n[mcp_servers.beta]\ncommand = "own"\n')
    transfer.transfer(pick(home, folder, "chatgpt", "cli", "mcp"), transfer.IMPORT, tmp_path / "b")
    merged = tomllib.loads((folder / "codex" / "config.toml").read_text(encoding="utf-8"))
    assert merged["cli_auth_credentials_store"] == "file"
    assert merged["model"] == "m" and "api_token" not in merged
    assert merged["mcp_servers"]["alpha"] == {"command": "a", "env": {"KEY": "v"}}
    assert merged["mcp_servers"]["beta"] == {"command": "own"}


def test_export_merges_into_original_and_backup_can_restore(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".claude.json", json.dumps({"mcpServers": {"old": {"command": "o"}}, "oauthAccount": {"a": 1}}))
    write(folder / "claude-code" / ".claude.json", json.dumps({"mcpServers": {"new": {"command": "n"}}}))
    before = (home / ".claude.json").read_text(encoding="utf-8")
    report = transfer.transfer(pick(home, folder, "claude", "cli", "mcp"), transfer.EXPORT, tmp_path / "b")
    merged = json.loads((home / ".claude.json").read_text(encoding="utf-8"))
    assert set(merged["mcpServers"]) == {"old", "new"} and merged["oauthAccount"] == {"a": 1}
    transfer.restore(report.backup, scope(home, folder, "claude", "cli"))
    assert (home / ".claude.json").read_text(encoding="utf-8") == before


def test_codex_export_adds_servers_keeps_original_credentials_and_restores(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".codex" / "config.toml", 'model = "m"\napi_token = "keep"\n\n[mcp_servers.old]\ncommand = "o"\n')
    write(folder / "codex" / "config.toml", 'model = "other"\n\n[mcp_servers.new]\ncommand = "n"\n')
    before = (home / ".codex" / "config.toml").read_text(encoding="utf-8")
    report = transfer.transfer(pick(home, folder, "chatgpt", "cli", "mcp"), transfer.EXPORT, tmp_path / "b")
    merged = tomllib.loads((home / ".codex" / "config.toml").read_text(encoding="utf-8"))
    assert set(merged["mcp_servers"]) == {"old", "new"} and merged["api_token"] == "keep" and merged["model"] == "m"
    transfer.restore(report.backup, scope(home, folder, "chatgpt", "cli"))
    assert (home / ".codex" / "config.toml").read_text(encoding="utf-8") == before


def test_gemini_export_adds_servers_and_restores(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    original = home / ".gemini" / "antigravity" / "mcp_config.json"
    write(original, json.dumps({"mcpServers": {"old": {"command": "o"}}}))
    write(folder / "google-home" / ".gemini" / "antigravity" / "mcp_config.json",
          json.dumps({"mcpServers": {"new": {"command": "n"}}}))
    before = original.read_text(encoding="utf-8")
    report = transfer.transfer(pick(home, folder, "gemini", "cli", "mcp"), transfer.EXPORT, tmp_path / "b")
    assert set(json.loads(original.read_text(encoding="utf-8"))["mcpServers"]) == {"old", "new"}
    transfer.restore(report.backup, scope(home, folder, "gemini", "cli"))
    assert original.read_text(encoding="utf-8") == before


def test_sqlite_history_is_copied_with_backup_api(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    (home / ".codex").mkdir(parents=True)
    with open_database(home / ".codex" / "state_5.sqlite") as db:
        db.execute("CREATE TABLE t (v)")
        db.execute("INSERT INTO t VALUES (1)")
    db.close()
    transfer.transfer(pick(home, folder, "chatgpt", "cli", "history"), transfer.IMPORT, tmp_path / "b")
    with open_database(folder / "codex" / "state_5.sqlite") as copied:
        assert copied.execute("SELECT v FROM t").fetchone() == (1,)
    copied.close()


def test_empty_startup_database_is_replaced_but_a_used_one_is_kept(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    for base, rows in ((home / ".codex", 3), (folder / "codex", 0)):
        base.mkdir(parents=True)
        db = sqlite3.connect(base / "state_5.sqlite")
        db.execute("CREATE TABLE threads (id)")
        db.execute("CREATE TABLE thread_sections (id)")
        db.execute("INSERT INTO thread_sections VALUES (1)")
        db.executemany("INSERT INTO threads VALUES (?)", [(n,) for n in range(rows)])
        db.commit()
        db.close()
    plan = transfer.measure(pick(home, folder, "chatgpt", "cli", "history"), transfer.IMPORT, tmp_path / "b")
    assert plan.files == 1
    transfer.transfer(pick(home, folder, "chatgpt", "cli", "history"), transfer.IMPORT, tmp_path / "b")
    with open_database(folder / "codex" / "state_5.sqlite") as copied:
        assert copied.execute("SELECT COUNT(*) FROM threads").fetchone() == (3,)
    copied.close()
    with open_database(folder / "codex" / "state_5.sqlite") as used:
        used.execute("INSERT INTO threads VALUES (99)")
    used.close()
    report = transfer.transfer(pick(home, folder, "chatgpt", "cli", "history"), transfer.IMPORT, tmp_path / "b")
    assert not report.added
    with open_database(folder / "codex" / "state_5.sqlite") as kept:
        assert kept.execute("SELECT COUNT(*) FROM threads").fetchone() == (4,)
    kept.close()


def test_web_profiles_have_nothing_to_transfer(tmp_path):
    assert transfer.categories(profile("claude", "chat"), tmp_path, tmp_path) == []


def test_launch_adds_credential_store_to_an_imported_codex_config(tmp_path):
    from profile_switch import launch
    home = tmp_path / "codex"
    write(home / "config.toml", 'model = "m"\n\n[mcp_servers.a]\ncommand = "x"\n')
    launch.codex_home(tmp_path)
    saved = tomllib.loads((home / "config.toml").read_text(encoding="utf-8"))
    assert saved["cli_auth_credentials_store"] == "file" and saved["mcp_servers"]["a"]["command"] == "x"


def history_setup(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".claude" / "history.jsonl", "x" * 100)
    write(home / ".claude" / "plans" / "a.md", "y" * 50)
    write(home / ".claude" / "plans" / "b.md", "z" * 25)
    write(folder / "claude-code" / "plans" / "b.md", "already here")
    return home, folder


def test_measure_counts_only_missing_files_per_category(tmp_path):
    home, folder = history_setup(tmp_path)
    plan = transfer.measure(pick(home, folder, "claude", "cli", "history"), transfer.IMPORT, tmp_path / "backups")
    assert (plan.files, plan.size) == (2, 150)
    assert plan.estimates[0].key == "history" and plan.enough
    assert all(volume.required >= int(150 * transfer.SAFETY_FACTOR) for volume in plan.volumes)


def test_measure_reports_insufficient_disk_space(tmp_path):
    home, folder = history_setup(tmp_path)
    usage = type("Usage", (), {"free": 1024})()
    with patch.object(transfer.shutil, "disk_usage", return_value=usage):
        plan = transfer.measure(pick(home, folder, "claude", "cli", "history"), transfer.IMPORT, tmp_path / "backups")
    assert not plan.enough and plan.volumes[0].free == 1024


def test_measure_can_be_cancelled(tmp_path):
    home, folder = history_setup(tmp_path)
    stop = Event()
    stop.set()
    try:
        transfer.measure(pick(home, folder, "claude", "cli", "history"), transfer.IMPORT, tmp_path / "b", cancel=stop)
    except transfer.TransferCancelled:
        return
    raise AssertionError("measure ignored the cancel event")


def test_transfer_reports_progress_for_every_copied_file(tmp_path):
    home, folder = history_setup(tmp_path)
    seen = []
    report = transfer.transfer(pick(home, folder, "claude", "cli", "history"), transfer.IMPORT, tmp_path / "b",
                               progress=lambda files, size: seen.append((files, size)))
    assert seen == [(1, 100), (2, 150)]
    assert (report.files, report.size) == (2, 150)


def test_transfer_stops_between_files_when_cancelled(tmp_path):
    home, folder = history_setup(tmp_path)
    stop = Event()
    report = transfer.transfer(pick(home, folder, "claude", "cli", "history"), transfer.IMPORT, tmp_path / "b",
                               progress=lambda files, size: stop.set(), cancel=stop)
    assert report.cancelled and report.files == 1 and "Cancelled" in report.summary()
    transfer.restore(report.backup, scope(home, folder, "claude", "cli"))
    assert not (folder / "claude-code" / "history.jsonl").exists()


def codex_state(base, rows):
    base.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(base / "state_5.sqlite")
    db.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT NOT NULL)")
    db.executemany("INSERT INTO threads VALUES (?, ?)", rows)
    db.commit()
    db.close()


def thread_paths(path):
    db = sqlite3.connect(path)
    try:
        return dict(db.execute("SELECT id, rollout_path FROM threads"))
    finally:
        db.close()


def test_imported_threads_point_at_the_profile_rollouts_and_ghosts_are_dropped(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    native = home / ".codex"
    write(native / "sessions" / "2026" / "a.jsonl", "{}")
    write(native / "archived_sessions" / "b.jsonl", "{}")
    codex_state(native, [("a", str(native / "sessions" / "2026" / "a.jsonl")),
                         ("b", "\\\\?\\" + str(native / "archived_sessions" / "b.jsonl")),
                         ("gone", str(native / "sessions" / "missing.jsonl"))])
    report = transfer.transfer(pick(home, folder, "chatgpt", "cli", "history"), transfer.IMPORT, tmp_path / "b")
    assert not report.errors
    paths = thread_paths(folder / "codex" / "state_5.sqlite")
    assert paths == {"a": str(folder / "codex" / "sessions" / "2026" / "a.jsonl"),
                     "b": str(folder / "codex" / "archived_sessions" / "b.jsonl")}


def test_repair_fixes_an_already_imported_profile(tmp_path):
    home = tmp_path / "codex"
    write(home / "sessions" / "a.jsonl", "{}")
    codex_state(home, [("a", r"E:\original-home\.codex\sessions\a.jsonl"), ("ghost", r"C:\x\sessions\nope.jsonl")])
    rewritten, removed, backup = transfer.repair_codex_home(home, tmp_path / "b")
    assert (rewritten, removed) == (1, 1) and backup
    assert thread_paths(home / "state_5.sqlite") == {"a": str(home / "sessions" / "a.jsonl")}
    assert transfer.repair_codex_home(home, tmp_path / "b")[:2] == (0, 0)


def test_new_database_numbers_and_session_index_are_imported_and_merged(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    native, config = home / ".codex", folder / "codex"
    codex_state(native, [])
    (native / "state_5.sqlite").rename(native / "state_6.sqlite")
    write(native / "session_index.jsonl", '{"id": "a"}\n{"id": "b"}\n')
    write(config / "session_index.jsonl", '{"id": "a"}\n')
    report = transfer.transfer(pick(home, folder, "chatgpt", "cli", "history"), transfer.IMPORT, tmp_path / "b")
    assert (config / "state_6.sqlite").exists()
    assert (config / "session_index.jsonl").read_text(encoding="utf-8").splitlines() == ['{"id": "a"}', '{"id": "b"}']
    assert str(config / "session_index.jsonl") in report.merged


def test_environment_overrides_locate_the_original_folders(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "custom-codex"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "custom-claude"))
    codex = transfer.categories(profile("chatgpt", "cli"), tmp_path / "p")
    claude = transfer.categories(profile("claude", "cli"), tmp_path / "p")
    assert codex[0].items[0].native == tmp_path / "custom-codex" / "config.toml"
    assert claude[0].items[0].native == tmp_path / "custom-claude" / ".claude.json"


def test_toml_with_a_byte_order_mark_is_merged(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    (home / ".codex").mkdir(parents=True)
    (home / ".codex" / "config.toml").write_bytes(b"\xef\xbb\xbfmodel = \"x\"\n")
    (folder / "codex").mkdir(parents=True)
    (folder / "codex" / "config.toml").write_bytes(b"\xef\xbb\xbf[mcp_servers.a]\ncommand = \"a\"\n")
    report = transfer.transfer(pick(home, folder, "chatgpt", "cli", "mcp"), transfer.IMPORT, tmp_path / "b")
    assert not report.errors


def test_toml_merge_keeps_dotted_quoted_and_multi_line_top_level_keys():
    source = ('model = "a"\nfeatures.web_search = true\n"quoted key" = 1\n'
              'list = [\n  "x",\n  "y",\n]\nnotes = """\nline = not a key\n"""\n'
              'tools.github_token = "secret"\n\n[mcp_servers.x]\ncommand = "y"\n')
    merged, changed = transfer.merge_toml(source, 'model = "b"\n')
    data = tomllib.loads(merged)
    assert changed and data["model"] == "b"
    assert data["features"] == {"web_search": True} and data["quoted key"] == 1
    assert data["list"] == ["x", "y"] and data["notes"] == "line = not a key\n"
    assert "tools" not in data and data["mcp_servers"]["x"]["command"] == "y"


def test_toml_merge_leaves_a_table_the_target_already_defines():
    target = 'model = "b"\n\n[features]\nother = 1\n'
    merged, changed = transfer.merge_toml('features.web_search = true\n', target)
    assert (merged, changed) == (target, False)


def test_toml_merge_ignores_table_like_lines_inside_multi_line_strings():
    source = ('model = "a"\nprompt = """\n[not.a.table]\nkey = 1\n"""\nliteral = \'\'\'\n[[also.not]]\n\'\'\'\n'
              'quoted = """two "" quotes [x] """\n\n[mcp_servers.x]\ncommand = "y"\n')
    target = 'note = """\n[mcp_servers.y]\n"""\n\n[mcp_servers.z]\ncommand = "z"\n'
    merged, changed = transfer.merge_toml(source, target)
    data = tomllib.loads(merged)
    assert changed and data["prompt"] == "[not.a.table]\nkey = 1\n" and data["literal"] == "[[also.not]]\n"
    assert data["note"] == "[mcp_servers.y]\n" and set(data["mcp_servers"]) == {"x", "z"}
    assert data["model"] == "a" and data["quoted"] == 'two "" quotes [x] '


def test_toml_merge_reads_brackets_and_escapes_in_table_names():
    source = ('model = "a"\n[features]\na = true\n[projects."/a/[x]"]\ntrust_level = "trusted"\n'
              '[projects."C:\\\\work"]\ntrust_level = "trusted"\n[mcp_servers.n]\ncommand = "c"\n')
    target = '[features]\nb = true\n[projects.\'C:\\work\']\ntrust_level = "untrusted"\n'
    data = tomllib.loads(transfer.merge_toml(source, target)[0])
    assert data["projects"] == {"/a/[x]": {"trust_level": "trusted"}, "C:\\work": {"trust_level": "untrusted"}}
    assert data["features"] == {"b": True} and data["mcp_servers"]["n"]["command"] == "c" and data["model"] == "a"


def test_toml_merge_keeps_nested_arrays_and_numeric_token_limits():
    source = 'matrix = [\n  ["a"]\n]\nmodel_auto_compact_token_limit = 1000\nbearer_token = "x"\n[[hooks]]\nname = "h"\n'
    data = tomllib.loads(transfer.merge_toml(source, "")[0])
    assert data == {"matrix": [["a"]], "model_auto_compact_token_limit": 1000, "hooks": [{"name": "h"}]}


def test_merges_split_lines_only_at_line_feeds():
    title = '{"id": "1", "thread_name": "a\u2028b"}'
    merged, changed = transfer.merge_index('{"id": "2", "thread_name": "c\x85d"}\n', title + "\n")
    assert changed and merged == title + '\n{"id": "2", "thread_name": "c\x85d"}\n'
    assert tomllib.loads(transfer.merge_toml('a = "x\u2028y"\n', 'b = "z\u2028"\n')[0]) == {"a": "x\u2028y", "b": "z\u2028"}


@pytest.mark.parametrize("projects", [None, {"/r": None}])
def test_unexpected_project_data_is_a_conflict_and_the_backup_is_kept(tmp_path, projects):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".claude.json", json.dumps({"mcpServers": {"a": {}}, "projects": {"/r": {"mcpServers": {"b": {}}}}}))
    target = folder / "claude-code" / ".claude.json"
    write(target, json.dumps({"projects": projects}))
    report = transfer.transfer(pick(home, folder, "claude", "cli", "mcp"), transfer.IMPORT, tmp_path / "b")
    assert json.loads(target.read_text()) == {"projects": projects, "mcpServers": {"a": {}}}
    assert len(report.conflicts) == 1 and not report.errors and (report.backup / "manifest.json").is_file()


def test_an_unexpected_error_still_saves_the_backup(tmp_path):
    home, folder = history_setup(tmp_path)
    with (patch.object(transfer, "rebase_copied_databases", side_effect=RuntimeError("bug")), pytest.raises(RuntimeError)):
        transfer.transfer(pick(home, folder, "claude", "cli", "history"), transfer.IMPORT, tmp_path / "b")
    assert len(list((tmp_path / "b").glob("*/manifest.json"))) == 1


def test_restore_leaves_a_database_with_changes_in_its_log(tmp_path):
    source, target = tmp_path / "source.sqlite", tmp_path / "profile" / "state_1.sqlite"
    with open_database(source) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("CREATE TABLE notes (text)")
    backup = transfer.Backup(tmp_path / "b")
    transfer.copy_file(source, target, backup, transfer.Report())
    saved = backup.save()
    allowed = transfer.RestoreScope((target.parent,))
    with open_database(target) as db:
        db.execute("INSERT INTO notes VALUES ('later')")
        db.commit()
        assert transfer.fingerprint(target) == backup.entries[0]["after"]  # Only the log has changed.
        result = transfer.restore(saved, allowed)
    assert result == 0 and result.skipped == (str(target),)
    with open_database(target) as db:
        assert db.execute("SELECT text FROM notes").fetchall() == [("later",)]


@pytest.mark.skipif(os.name == "nt", reason="needs POSIX permissions and symlinks")
def test_atomic_write_keeps_permissions_and_links(tmp_path):
    backup = transfer.Backup(tmp_path / "b")
    real, link, new = tmp_path / "dotfiles.json", tmp_path / "settings.json", tmp_path / "new.json"
    write(real, "{}")
    real.chmod(0o640)
    link.symlink_to(real)
    transfer.write_atomic(link, '{"a": 1}', backup)
    transfer.write_atomic(new, "{}", backup)
    assert link.is_symlink() and real.read_text() == '{"a": 1}'
    assert real.stat().st_mode & 0o777 == 0o640 and new.stat().st_mode & 0o777 == 0o600


def test_linux_settings_follow_the_config_variable(tmp_path):
    with patch.object(transfer.sys, "platform", "linux"), patch.dict(os.environ, {"XDG_CONFIG_HOME": str(tmp_path)}):
        assert transfer.system_paths()[1] == tmp_path
        assert transfer.system_paths(tmp_path / "home")[1] == tmp_path / "home" / ".config"


def test_a_failed_atomic_write_leaves_no_temporary_file(tmp_path):
    target = tmp_path / "config.toml"
    with patch.object(transfer.os, "replace", side_effect=OSError("locked")), pytest.raises(OSError, match="locked"):
        transfer.write_atomic(target, "x = 1\n", transfer.Backup(tmp_path / "backup"))
    assert list(tmp_path.iterdir()) == []


def test_a_failed_file_copy_leaves_no_temporary_file(tmp_path):
    source, target = tmp_path / "a" / "notes.md", tmp_path / "b" / "notes.md"
    write(source, "text")
    report = transfer.Report()

    def partial_copy(_, destination):
        destination.write_text("par", encoding="utf-8")
        raise OSError("disk full")

    with patch.object(transfer.shutil, "copy2", side_effect=partial_copy), pytest.raises(OSError, match="disk full"):
        transfer.copy_file(source, target, transfer.Backup(tmp_path / "backup"), report)
    assert list(target.parent.iterdir()) == [] and not report.added


def test_restore_keeps_files_changed_after_the_transfer(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".claude.json", json.dumps({"mcpServers": {"old": {"command": "o"}}}))
    write(folder / "claude-code" / ".claude.json", json.dumps({"mcpServers": {"new": {"command": "n"}}}))
    report = transfer.transfer(pick(home, folder, "claude", "cli", "mcp"), transfer.EXPORT, tmp_path / "b")
    (home / ".claude.json").write_text('{"edited": true}', encoding="utf-8")
    result = transfer.restore(report.backup, scope(home, folder, "claude", "cli"))
    assert result == 0 and result.skipped == (str(home / ".claude.json"),)
    assert (home / ".claude.json").read_text(encoding="utf-8") == '{"edited": true}'


def test_restore_rejects_a_damaged_manifest_without_touching_files(tmp_path):
    target = tmp_path / "keep.txt"
    target.write_text("x", encoding="utf-8")
    backup = tmp_path / "b"
    backup.mkdir()
    (backup / "manifest.json").write_text(json.dumps([{"path": str(target), "backup": None},
                                                      {"path": str(target), "backup": "../missing"}]), encoding="utf-8")
    with pytest.raises(ValueError):
        transfer.restore(backup, transfer.RestoreScope((tmp_path,)))
    assert target.exists()


def test_restore_refuses_a_manifest_that_names_a_file_outside_the_profile(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    write(home / ".claude.json", json.dumps({"mcpServers": {"old": {"command": "o"}}}))
    write(folder / "claude-code" / ".claude.json", json.dumps({"mcpServers": {"new": {"command": "n"}}}))
    report = transfer.transfer(pick(home, folder, "claude", "cli", "mcp"), transfer.EXPORT, tmp_path / "b")
    merged = (home / ".claude.json").read_text(encoding="utf-8")
    planted = tmp_path / "elsewhere" / "important.txt"
    write(planted, "keep")
    manifest = report.backup / "manifest.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    for path in (planted, home / ".claude" / ".." / ".." / "elsewhere" / "important.txt", "relative.txt"):
        manifest.write_text(json.dumps(entries + [{"path": str(path), "backup": None}]), encoding="utf-8")
        with pytest.raises(ValueError, match="outside"):
            transfer.restore(report.backup, scope(home, folder, "claude", "cli"))
    assert planted.read_text(encoding="utf-8") == "keep"
    assert (home / ".claude.json").read_text(encoding="utf-8") == merged  # nothing restored either


def test_restore_scope_covers_profile_files_and_codex_databases_only(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "profile"
    allowed = scope(home, folder, "chatgpt", "cli")
    assert allowed.allows(home / ".codex" / "config.toml") and allowed.allows(home / ".codex" / "sessions" / "a.jsonl")
    assert allowed.allows(home / ".codex" / "state_9.sqlite") and allowed.allows(folder / "codex" / "state_9.sqlite")
    assert not allowed.allows(home / ".codex" / "auth.json.sqlite.bak") and not allowed.allows(home / ".codex" / "auth.json")
    assert not allowed.allows(home / ".codexother" / "config.toml") and not allowed.allows(home / ".bashrc")


def test_rebase_keeps_rows_when_removal_is_disabled(tmp_path):
    home = tmp_path / "codex"
    home.mkdir()
    database = home / "state_5.sqlite"
    with open_database(database) as db:
        db.execute("CREATE TABLE threads (id TEXT, rollout_path TEXT)")
        db.execute("INSERT INTO threads VALUES ('a', ?)", (str(tmp_path / "sessions" / "x.jsonl"),))
    assert transfer.rebase_threads(database, home, remove=False) == (0, 0)
    with open_database(database) as db:
        assert db.execute("SELECT COUNT(*) FROM threads").fetchone()[0] == 1
    assert transfer.rebase_threads(database, home) == (0, 1)


MOVED = "local/Claude-Data/claude_pzs8sxrjxfjjc"
PACKAGED = "local/Packages/Claude_pzs8sxrjxfjjc/LocalCache/Roaming/Claude"
OTHER_MOVED = "local/Claude-Data/anthropicpbc.claude_fnn82j28hfe8t"  # The second Store identity of the app.
OTHER_PACKAGED = "local/Packages/AnthropicPBC.Claude_fnn82j28hfe8t/LocalCache/Roaming/Claude"


@pytest.fixture
def windows_folders(tmp_path, monkeypatch):
    """Windows lookup on every system, with both AppData folders inside tmp_path."""
    monkeypatch.setattr(transfer, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    return tmp_path


@pytest.mark.parametrize("files, expected", [
    ((f"{MOVED}/claude_desktop_config.json", "roaming/Claude/claude_desktop_config.json"), MOVED),
    ((f"{MOVED}/ant-did", "roaming/Claude/claude_desktop_config.json"), MOVED),
    (("local/Claude-Data/claude_desktop_config.json",), "local/Claude-Data"),
    ((f"{MOVED}/notes.txt", "roaming/Claude/claude_desktop_config.json"), "roaming/Claude"),
    (("roaming/Claude/claude_desktop_config.json", f"{PACKAGED}/claude_desktop_config.json"), "roaming/Claude"),
    ((f"{PACKAGED}/claude_desktop_config.json",), PACKAGED),
    ((), "roaming/Claude"),
    ((f"{OTHER_MOVED}/ant-did", "roaming/Claude/claude_desktop_config.json"), OTHER_MOVED),
    ((f"{OTHER_MOVED}/ant-did", f"{MOVED}/ant-did"), MOVED),
    ((f"{OTHER_PACKAGED}/claude_desktop_config.json",), OTHER_PACKAGED),
    ((f"{OTHER_PACKAGED}/claude_desktop_config.json", f"{PACKAGED}/claude_desktop_config.json"), PACKAGED),
], ids=["moved", "moved-without-config", "network-appdata", "not-moved-yet", "roaming", "package", "none",
        "other-moved", "both-moved", "other-package", "both-packages"])
def test_original_claude_desktop_folder_on_windows(windows_folders, files, expected):
    (windows_folders / "local" / "Claude-Data").mkdir(parents=True)  # Claude creates it empty before it moves
    for name in files:
        write(windows_folders / name, "{}")
    assert transfer.claude_desktop_root(windows_folders, windows_folders / "roaming") == windows_folders / expected


def test_claude_desktop_transfer_uses_the_moved_folder(windows_folders):
    folder, moved, old = (windows_folders / name for name in ("profile", MOVED, "roaming/Claude"))
    write(moved / "claude_desktop_config.json", json.dumps({"mcpServers": {"new": {"command": "n"}}}))
    write(old / "claude_desktop_config.json", json.dumps({"mcpServers": {"old": {"command": "o"}}}))
    write(moved / "claude-code-sessions" / "s.json", "{}")
    selected = [c for key in ("desktop-mcp", "desktop-history")
                for c in pick(windows_folders, folder, "claude", "desktop", key)]
    transfer.transfer(selected, transfer.IMPORT, windows_folders / "backups")
    imported = folder / "claude-desktop"
    assert json.loads((imported / "claude_desktop_config.json").read_text(encoding="utf-8"))["mcpServers"] == {
        "new": {"command": "n"}}
    assert (imported / "claude-code-sessions" / "s.json").is_file()

    write(imported / "claude_desktop_config.json", json.dumps({"mcpServers": {"mine": {"command": "m"}}}))
    before = (old / "claude_desktop_config.json").read_text(encoding="utf-8")
    report = transfer.transfer(pick(windows_folders, folder, "claude", "desktop", "desktop-mcp"),
                               transfer.EXPORT, windows_folders / "backups")
    assert set(json.loads((moved / "claude_desktop_config.json").read_text(encoding="utf-8"))["mcpServers"]) == {
        "new", "mine"}
    assert (old / "claude_desktop_config.json").read_text(encoding="utf-8") == before
    transfer.restore(report.backup, scope(windows_folders, folder, "claude", "desktop"))
    assert set(json.loads((moved / "claude_desktop_config.json").read_text(encoding="utf-8"))["mcpServers"]) == {"new"}
