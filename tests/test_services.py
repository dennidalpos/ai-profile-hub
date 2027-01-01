from contextlib import contextmanager
from functools import partial
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from textwrap import dedent
from unittest.mock import patch
from uuid import uuid4

import pytest

from profile_switch import launch, platform_tools, services
from profile_switch.services import ProfileService
from profile_switch.store import Profile, Store


def test_windows_claude_desktop_sign_in_shows_the_email_code_flow(tmp_path):
    service = ProfileService(Store(tmp_path / 'hub'))
    profile = Profile('synthetic', 'claude', 'Work', 'desktop')
    with (patch.object(services.sys, 'platform', 'win32'), patch.object(services, 'open_profile') as launch_profile):
        sign_in, = service.launch([profile], login=True)
        opened, = service.launch([profile])
    assert sign_in.succeeded and 'Continue with email' in sign_in.message
    assert 'enter the code in this window' in sign_in.message
    assert opened.succeeded and 'Continue with email' not in opened.message
    launch_profile.assert_any_call(service.store, profile, True)


def test_third_party_refusal_says_how_to_continue(tmp_path):
    service = ProfileService(Store(tmp_path / 'hub'))
    profile = Profile('synthetic', 'claude', 'Work', 'desktop')
    refusal = launch.ThirdPartyModeError('one shared instance serves the whole account')
    with patch.object(services, 'open_profile', side_effect=refusal):
        result, = service.launch([profile])
    assert not result.succeeded
    assert 'shared instance' in result.message
    assert 'Quit every Claude Desktop window' in result.recovery
    assert 'Hub switches the mode' in result.recovery


def test_transfer_with_a_desktop_client_running_raises_before_copying(tmp_path):
    service = ProfileService(Store(tmp_path / 'hub'))
    profile = Profile('synthetic', 'claude', 'Work', 'desktop')
    running = launch.ClientRunningError('Quit the client.', [(42, 'claude.exe')])
    with (patch.object(services, 'find_binary', return_value=Path('claude.exe')),
          patch.object(services, 'ensure_only_desktop_profile', side_effect=running),
          patch.object(services, 'transfer') as copy):
        with pytest.raises(launch.ClientRunningError) as raised:
            service.transfer(profile, {'mcp'}, 'import')
    assert raised.value.processes == ((42, 'claude.exe'),)
    copy.assert_not_called()


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows standard handles')
def test_windows_powershell_works_with_invalid_parent_stdin():
    # Change the OS handle in an isolated process, not in the test runner.
    script = dedent('''
        from ctypes import WinDLL, wintypes
        from profile_switch.platform_tools import powershell

        kernel = WinDLL("kernel32", use_last_error=True)
        kernel.SetStdHandle.argtypes = (wintypes.DWORD, wintypes.HANDLE)
        kernel.SetStdHandle.restype = wintypes.BOOL
        assert kernel.SetStdHandle(wintypes.DWORD(-10), wintypes.HANDLE(0x12341234))
        print(powershell("Write-Output 'synthetic-powershell-ok'").strip())
    ''')
    result = subprocess.run([sys.executable, '-B', '-c', script], capture_output=True,
                            text=True, timeout=20, cwd=Path(__file__).resolve().parents[1])
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'synthetic-powershell-ok'


def test_windows_cli_discovery_without_local_app_data(tmp_path, monkeypatch):
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    expected = tmp_path / "roaming" / "npm" / "codex.cmd"
    profile = Profile("synthetic", "chatgpt", "Work", "cli")
    with (patch.object(launch.sys, "platform", "win32"),
          patch.object(launch.Path, "home", return_value=tmp_path),
          patch.object(launch.shutil, "which", return_value=None),
          patch.object(launch, "executable", side_effect=lambda path: path == expected)):
        assert launch.find_binary(profile) == expected
        with pytest.raises(OSError, match="Client not found. Install it"):
            launch.find_binary(Profile("synthetic", "gemini", "Work", "cli"))


@pytest.mark.parametrize("argument", [
    '--user-data-dir="C:\\Data With Spaces\\sessions\\aaa\\browser"',
    '"--user-data-dir=C:/Data With Spaces/sessions/aaa/browser"',
    '--user-data-dir "c:/data with spaces/sessions/aaa/browser"',
    '--user-data-dir=C:/Data/../Data/sessions/aaa/browser',
])
def test_windows_process_paths(argument):
    folder = "C:/Data/sessions/aaa" if "With Spaces" not in argument and "with spaces" not in argument else "C:/Data With Spaces/sessions/aaa"
    with patch.object(platform_tools.sys, "platform", "win32"):
        assert platform_tools.uses_profile_directory('client.exe ' + argument, folder)


def test_unrelated_profile_and_case_sensitive_unix_paths():
    with patch.object(platform_tools.sys, "platform", "linux"):
        assert not platform_tools.uses_profile_directory('client --user-data-dir=/data/aaab/browser', '/data/aaa')
        assert not platform_tools.uses_profile_directory('client --user-data-dir=/Data/aaa/browser', '/data/aaa')
        assert platform_tools.uses_profile_directory('client --user-data-dir="/data/with spaces/aaa/browser"', '/data/with spaces/aaa')


def test_unquoted_ps_path_with_spaces_is_detected():
    # ps prints no quotes; the macOS data folder is ~/Library/Application Support/AI Profile Hub.
    folder = '/Users/u/Library/Application Support/AI Profile Hub/sessions/aaa'
    with patch.object(platform_tools.sys, "platform", "darwin"):
        assert platform_tools.uses_profile_directory(
            f'/Applications/Claude.app/Contents/MacOS/Claude --user-data-dir={folder}/claude-desktop --flag', folder)
        assert platform_tools.uses_profile_directory(f'Claude --user-data-dir {folder}', folder)
        assert not platform_tools.uses_profile_directory(
            '/Applications/Claude.app/Contents/MacOS/Claude --user-data-dir=/Users/u/Library/Application Support/AI '
            'Profile Hub/sessions/aaab/claude-desktop', folder)
        assert not platform_tools.uses_profile_directory('Claude --user-data-dir=/Users/u/Library/Application x', folder)


def test_removal_refuses_normalized_active_path(tmp_path):
    store = Store(tmp_path / 'synthetic')
    profile = store.profile(store.save('claude', 'Synthetic', 'web'))
    folder = store.directory(profile)
    folder.mkdir(parents=True)
    state = folder / 'marker'
    state.touch()
    with patch('profile_switch.store.process_arguments', return_value=f'client --user-data-dir="{folder.as_posix()}/browser"'):
        with pytest.raises(OSError, match='Close all windows'):
            store.delete(profile)
    assert state.exists() and store.profile(profile.id) == profile


def test_google_inherited_credentials_removed_without_mutating_parent():
    overrides = {'GOOGLE_CLOUD_ACCESS_TOKEN': 'synthetic', 'GOOGLE_GENAI_USE_GCA': 'true',
                 'GOOGLE_GENAI_USE_VERTEXAI': 'true', 'GEMINI_CLI_USE_COMPUTE_ADC': 'true',
                 'CLOUD_SHELL': 'true', 'AGY_ADC_AUTH': 'true',
                 'GEMINI_CLI_AUTH_OVERRIDE': 'compute-default-credentials'}
    with patch.dict(os.environ, overrides):
        env = launch.client_environment('gemini')
        assert not set(overrides).intersection(env)
        assert os.environ['GOOGLE_CLOUD_ACCESS_TOKEN'] == 'synthetic'


def test_google_lowercase_adc_override_is_removed_on_unix():
    with patch.object(launch.os, 'environ', {'google_application_credentials': '/synthetic/adc.json'}):
        assert 'google_application_credentials' not in launch.client_environment('gemini')


@pytest.mark.parametrize('name', [
    'GOOGLE_GEMINI_BASE_URL', 'GOOGLE_VERTEX_BASE_URL', 'GEMINI_CLI_CUSTOM_HEADERS',
])
def test_google_gateway_conflict_blocks_launch_without_disclosing_value(name):
    value = 'synthetic-private-value'
    with patch.dict(os.environ, {name: value}):
        with pytest.raises(ValueError, match=name) as error:
            launch.client_environment('gemini')
        assert value not in str(error.value)
        assert os.environ[name] == value
        assert launch.client_environment('claude')[name] == value


@pytest.mark.parametrize('service, name', [
    ('claude', 'ANTHROPIC_BASE_URL'), ('claude', 'CLAUDE_CODE_USE_BEDROCK'), ('claude', 'CLAUDE_CODE_USE_VERTEX'),
    ('claude', 'CLAUDE_CODE_USE_FOUNDRY'), ('claude', 'CLAUDE_CODE_USE_MANTLE'),
    ('claude', 'CLAUDE_CODE_USE_ANTHROPIC_AWS'), ('claude', 'CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD'),
    ('chatgpt', 'OPENAI_BASE_URL'), ('chatgpt', 'OPENAI_API_BASE'),
])
def test_claude_and_codex_gateway_overrides_block_launch_without_disclosing_value(service, name):
    value = 'synthetic-private-value'
    with patch.dict(os.environ, {name: value}):
        with pytest.raises(ValueError, match=name) as error:
            launch.client_environment(service)
        assert value not in str(error.value)
        assert os.environ[name] == value


def test_claude_provider_credentials_are_removed_and_an_empty_provider_switch_is_allowed():
    credentials = {name: 'synthetic' for name in (
        'CLAUDE_CODE_OAUTH_REFRESH_TOKEN', 'ANTHROPIC_PROFILE', 'ANTHROPIC_FOUNDRY_API_KEY',
        'ANTHROPIC_FOUNDRY_AUTH_TOKEN', 'AWS_BEARER_TOKEN_BEDROCK', 'ANTHROPIC_AWS_API_KEY')}
    with patch.dict(os.environ, {**credentials, 'CLAUDE_CODE_USE_FOUNDRY': ''}):
        env = launch.client_environment('claude')
        assert not set(credentials).intersection(env)
        assert os.environ['ANTHROPIC_FOUNDRY_API_KEY'] == 'synthetic'


@pytest.mark.parametrize('system', ['win32', 'darwin', 'linux'])
def test_google_profile_homes_isolate_adc_and_preserve_system_policy(tmp_path, system):
    policy = tmp_path / 'managed-settings.json'
    policy.write_text('{"security":{"auth":{"enforcedType":"oauth-personal"}}}', encoding='utf-8')
    policy_content = policy.read_bytes()
    store = Store(tmp_path / 'hub')
    parent = {'CLOUDSDK_CONFIG': str(tmp_path / 'external-credentials'),
              'GEMINI_CLI_SYSTEM_SETTINGS_PATH': str(policy),
              'GEMINI_CLI_SYSTEM_DEFAULTS_PATH': str(tmp_path / 'managed-defaults.json'),
              'GOOGLE_CLOUD_PROJECT': 'synthetic-managed-project'}
    with (patch.dict(os.environ, parent),
          patch.object(launch.sys, 'platform', system),
          patch.object(launch, 'find_binary', return_value=Path('/synthetic/client'))):
        commands = []
        for mode in ('gemini-cli', 'cli'):
            profile = store.profile(store.save('gemini', mode, mode, workdir=str(tmp_path)))
            command = launch.local_command(store, profile)
            home = store.directory(profile) / 'google-home'
            assert Path(command.env['HOME']) == home
            assert Path(command.env['GEMINI_CLI_HOME']) == home
            assert Path(command.env['CLOUDSDK_CONFIG']) == home / 'gcloud'
            if system == 'win32':
                assert Path(command.env['USERPROFILE']) == home
                assert Path(command.env['APPDATA']) == home / 'AppData' / 'Roaming'
            else:
                assert Path(command.env['XDG_CONFIG_HOME']) == home / 'config'
            for name in parent.keys() - {'CLOUDSDK_CONFIG'}:
                assert command.env[name] == parent[name]
            commands.append(command)
        assert commands[0].env['CLOUDSDK_CONFIG'] != commands[1].env['CLOUDSDK_CONFIG']
        assert os.environ['CLOUDSDK_CONFIG'] == parent['CLOUDSDK_CONFIG']
    assert policy.read_bytes() == policy_content


def test_frozen_terminal_reenters_executable_without_source_file():
    with patch.object(platform_tools.sys, 'frozen', True, create=True):
        assert platform_tools.application_command() == [platform_tools.sys.executable]


def test_nuitka_terminal_reenters_bundle_and_preserves_session_arguments(tmp_path):
    binary = tmp_path / 'AI Profile Hub' / 'ai-profile-hub.exe'
    with (patch.object(platform_tools, '__compiled__', object(), create=True),
          patch.object(platform_tools.sys, 'argv', [str(binary)]),
          patch.object(platform_tools, 'terminal_command', side_effect=lambda command: command),
          patch.object(platform_tools, 'detached') as spawn):
        platform_tools.open_terminal('a' * 32, login=True)
    assert spawn.call_args.args[0] == [str(binary.resolve()), '--session', 'a' * 32, '--login']


def test_discovery_cached_and_invalidated(tmp_path):
    store = Store(tmp_path / 'data')
    profile = store.profile(store.save('claude', 'Synthetic', 'cli'))
    service = ProfileService(store)
    with patch.object(services, 'find_binary', return_value=Path('/synthetic/client')) as detect:
        assert service.inspect(profile).available
        assert service.inspect(profile).available
        assert detect.call_count == 1
        service.invalidate()
        service.inspect(profile)
        assert detect.call_count == 2


def test_detached_explains_windows_elevation_error():
    error = OSError(22, 'requires elevation')
    error.winerror = 740
    with patch.object(platform_tools.subprocess, 'Popen', side_effect=error):
        with pytest.raises(OSError, match='administrator rights.*app.exe'):
            platform_tools.detached(['C:/x/app.exe'])
    with patch.object(platform_tools.subprocess, 'Popen', side_effect=FileNotFoundError('missing')):
        with pytest.raises(FileNotFoundError):
            platform_tools.detached(['C:/x/app.exe'])


@pytest.mark.skipif(sys.platform == 'win32', reason='POSIX permission bits')
def test_private_directory_tightens_an_existing_loose_folder(tmp_path):
    folder = tmp_path / 'sessions'
    folder.mkdir(mode=0o755)
    folder.chmod(0o755)
    platform_tools.private_directory(folder)
    assert folder.stat().st_mode & 0o777 == 0o700


def _store_with_session(tmp_path, mode='cli'):
    store = Store(tmp_path / 'synthetic')
    profile = store.profile(store.save('claude', 'Synthetic', mode))
    folder = store.directory(profile)
    folder.mkdir(parents=True)
    (folder / 'marker').touch()
    return store, profile, folder


def test_failed_record_delete_restores_the_session_folder(tmp_path):
    store, profile, folder = _store_with_session(tmp_path)
    real = store.connection

    class Failing:
        def __init__(self, inner):
            self.inner = inner

        def execute(self, sql, *args):
            if sql.startswith('DELETE'):
                raise sqlite3.OperationalError('synthetic database failure')
            return self.inner.execute(sql, *args)

    @contextmanager
    def connection():
        with real() as db:
            yield Failing(db)

    store.connection = connection
    with pytest.raises(sqlite3.OperationalError):
        store.delete(profile)
    store.connection = real
    assert (folder / 'marker').exists() and store.profile(profile.id) == profile
    store.delete(profile)
    assert not folder.exists() and store.profiles() == []


def test_failed_folder_move_keeps_record_and_data(tmp_path):
    store, profile, folder = _store_with_session(tmp_path)
    with patch.object(type(folder), 'rename', side_effect=PermissionError('synthetic lock')):
        with pytest.raises(OSError, match='Could not delete'):
            store.delete(profile)
    assert (folder / 'marker').exists() and store.profile(profile.id) == profile


def test_removal_names_the_browser_that_runs_the_codex_extension(tmp_path):
    store, profile, folder = _store_with_session(tmp_path, 'desktop')
    host = folder / 'codex' / 'plugins' / 'chrome' / 'latest' / 'extension-host' / 'extension-host.exe'
    other = folder.with_name('f' * 32) / 'codex' / 'extension-host.exe'
    for command, message in ((f'cmd.exe /d /c "{host}" chrome-extension://synthetic/', 'Close all browser windows'),
                             (f'"{str(host).upper()}" chrome-extension://synthetic/', 'Close all browser windows'),
                             (f'"{other}" chrome-extension://synthetic/', 'Close the client'),
                             (f'editor.exe "{folder / "marker"}"\n"{other}"', 'Close the client')):
        with (patch('profile_switch.store.process_arguments', return_value=command),
              patch.object(type(folder), 'rename', side_effect=PermissionError('synthetic lock'))):
            with pytest.raises(OSError, match=message):
                store.delete(profile)
        assert (folder / 'marker').exists() and store.profile(profile.id) == profile


def test_unreadable_process_list_keeps_the_general_removal_message(tmp_path):
    store, profile, folder = _store_with_session(tmp_path)
    with (patch('profile_switch.store.process_arguments', side_effect=OSError('synthetic')),
          patch.object(type(folder), 'rename', side_effect=PermissionError('synthetic lock'))):
        with pytest.raises(OSError, match='Close the client'):
            store.delete(profile)
    assert store.profile(profile.id) == profile


@pytest.mark.skipif(sys.platform != 'win32', reason='Only Windows refuses to rename a working directory')
def test_removal_waits_for_a_real_extension_host(tmp_path, monkeypatch):
    # A loaded PC can need more than the application's own limit to answer.
    monkeypatch.setattr(platform_tools, 'powershell', partial(platform_tools.powershell, timeout=60))
    store, profile, folder = _store_with_session(tmp_path, 'desktop')
    host = folder / 'codex' / 'extension-host'
    host.mkdir(parents=True)
    with subprocess.Popen([sys.executable, '-c', 'import sys; sys.stdin.read()', str(host / 'extension-host.exe')],
                          stdin=subprocess.PIPE, cwd=host) as child:
        try:
            with pytest.raises(OSError, match='Close all browser windows'):
                store.delete(profile)
            assert (folder / 'marker').exists() and store.profile(profile.id) == profile
        finally:
            child.stdin.close()
            child.wait(timeout=60)
    store.delete(profile)
    assert store.profiles() == [] and list(folder.parent.iterdir()) == []


def test_read_only_files_are_removed_with_the_profile_and_from_leftovers(tmp_path):
    store, profile, folder = _store_with_session(tmp_path)
    outside = tmp_path / 'outside'
    outside.touch()

    def fill(target):
        pack = target / '.git' / 'pack'
        pack.mkdir(parents=True)
        (pack / 'synthetic.pack').touch()
        (pack / 'synthetic.pack').chmod(0o444)
        outside.chmod(0o444)
        try:
            (pack / 'link').symlink_to(outside)
        except OSError:
            pass  # Windows without the right to create links.

    fill(folder)
    store.delete(profile)
    pending = store.tombstone(folder)
    assert not folder.exists() and not pending.exists()
    fill(pending)
    Store(tmp_path / 'synthetic')
    assert not pending.exists()
    assert outside.exists() and not outside.stat().st_mode & 0o200
    outside.chmod(0o644)


def test_interrupted_deletion_is_finished_or_undone_on_start(tmp_path):
    store, profile, folder = _store_with_session(tmp_path)
    pending = store.tombstone(folder)
    folder.rename(pending)  # crash after the rename, before the record was removed
    Store(tmp_path / 'synthetic')
    assert (folder / 'marker').exists() and not pending.exists()
    store.delete(profile)
    orphan = store.tombstone(store.directory(profile))
    orphan.mkdir(parents=True)  # crash after the record was removed
    Store(tmp_path / 'synthetic')
    assert not orphan.exists()


def test_running_profiles_detects_user_data_dirs_and_held_cli_locks(tmp_path):
    service = ProfileService(Store(tmp_path / 'hub'))
    desktop = Profile('a' * 32, 'claude', 'Desktop', 'desktop')
    idle = Profile('b' * 32, 'chatgpt', 'Idle', 'desktop')
    cli = Profile('c' * 32, 'chatgpt', 'Terminal', 'cli')
    command = (f'claude --user-data-dir={service.store.directory(desktop) / "claude-desktop"}\n'
               f'python main.py --session {"d" * 32}\n')
    with patch.object(services, 'process_arguments', return_value=command):
        assert service.running_profiles([desktop, idle, cli]) == {desktop.id}
    with patch.object(services, 'process_arguments', return_value=command + f'hub.exe --session {cli.id} --login\n'):
        assert service.running_profiles([desktop, idle, cli]) == {desktop.id, cli.id}
        # Detection reads the process list only: a held profile lock is neither required nor touched.
        with service.store.lock(cli):
            assert service.running_profiles([cli]) == {cli.id}


def test_the_real_process_query_finds_a_client_by_its_data_directory(tmp_path, monkeypatch):
    # A loaded PC can need more than the application's own limit to answer.
    monkeypatch.setattr(platform_tools, "powershell", partial(platform_tools.powershell, timeout=60))
    service = ProfileService(Store(tmp_path / 'hub'))
    profile = Profile(uuid4().hex, 'claude', 'Desktop', 'desktop')
    assert service.running_profiles([profile], strict=True) == set()
    # A stand-in for the client: a Python child that waits for its input to close.
    data = service.store.directory(profile) / 'claude-desktop'
    with subprocess.Popen([sys.executable, '-c', 'import sys; sys.stdin.read()', f'--user-data-dir={data}'],
                          stdin=subprocess.PIPE) as child:
        try:
            assert service.running_profiles([profile], strict=True) == {profile.id}
        finally:
            child.stdin.close()
            child.wait(timeout=60)


def test_running_profiles_survives_a_failed_process_listing(tmp_path):
    service = ProfileService(Store(tmp_path / 'hub'))
    profile = Profile('a' * 32, 'claude', 'Desktop', 'desktop')
    with patch.object(services, 'process_arguments', side_effect=OSError('denied')):
        assert service.running_profiles([profile]) == set()


@pytest.mark.parametrize("error", [OSError("denied"), subprocess.TimeoutExpired("powershell", 12)])
def test_a_strict_check_raises_a_failed_process_listing(tmp_path, error):
    service = ProfileService(Store(tmp_path / 'hub'))
    profile = Profile('a' * 32, 'claude', 'Desktop', 'desktop')
    with patch.object(services, 'process_arguments', side_effect=error):
        with pytest.raises(type(error)):
            service.running_profiles([profile], strict=True)


def test_a_strict_check_raises_when_a_profile_cannot_be_checked(tmp_path):
    service = ProfileService(Store(tmp_path / 'hub'))
    profile = Profile('a' * 32, 'claude', 'Desktop', 'desktop')
    with patch.object(services, 'process_arguments', return_value=''):
        assert service.running_profiles([profile], strict=True) == set()
        with patch.object(service.store, 'directory', side_effect=OSError('unreadable')):
            assert service.running_profiles([profile]) == set()
            with pytest.raises(OSError):
                service.running_profiles([profile], strict=True)


def test_restore_transfer_accepts_only_hub_backups_within_the_profile(tmp_path):
    from profile_switch import transfer
    store = Store(tmp_path / 'hub')
    service = ProfileService(store)
    profile = Profile('a' * 32, 'chatgpt', 'Work', 'cli')
    created = store.directory(profile) / 'codex' / 'AGENTS.md'

    def backup_of(root):
        backup = transfer.Backup(root)
        backup.before_write(created)
        created.parent.mkdir(parents=True, exist_ok=True)
        created.write_text('copied', encoding='utf-8')
        return backup.save()

    elsewhere = backup_of(tmp_path / 'elsewhere')
    with pytest.raises(ValueError, match='own backups folder'):
        service.restore_transfer(profile, elsewhere)
    assert created.exists()
    created.unlink()
    assert service.restore_transfer(profile, backup_of(store.root / 'diagnostics' / 'backups')) == 1
    assert not created.exists()
