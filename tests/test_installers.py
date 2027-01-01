"""Installer packaging: tool discovery, per-platform commands and the Linux per-user install script."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

import pytest

from scripts import build, package_installers as installers

POSIX = pytest.mark.skipif(os.name == 'nt' or shutil.which('sh') is None, reason='needs a POSIX shell and symlinks')


def test_reset_refuses_unexpected_directory(tmp_path):
    other = tmp_path / 'setups' / 'ai-profile-hub'
    other.mkdir(parents=True)
    with pytest.raises(RuntimeError, match='unexpected installer directory'):
        installers.reset_directory(tmp_path, other)
    assert other.is_dir()


def test_missing_inno_setup_names_the_fix_and_the_skip_option(tmp_path):
    with pytest.raises(installers.ToolMissing) as error:
        installers.find_iscc({'PATH': str(tmp_path), 'ProgramFiles(x86)': str(tmp_path)})
    assert 'Inno Setup 6' in str(error.value) and '--no-installer' in str(error.value)
    with pytest.raises(installers.ToolMissing, match='does not exist'):
        installers.find_iscc({'ISCC': str(tmp_path / 'missing.exe')})


def test_inno_setup_found_in_program_files(tmp_path):
    iscc = tmp_path / 'Inno Setup 6' / 'ISCC.exe'
    iscc.parent.mkdir()
    iscc.touch()
    assert installers.find_iscc({'PATH': '', 'ProgramFiles(x86)': str(tmp_path)}) == iscc


def test_windows_installer_command(tmp_path, monkeypatch):
    iscc = tmp_path / 'ISCC.exe'
    iscc.touch()
    output = tmp_path / 'out'
    output.mkdir()
    calls = []

    def fake_iscc(command, **kwargs):
        calls.append(command)
        (output / 'ai-profile-hub-1.2.3-windows-x64-setup.exe').touch()

    monkeypatch.setattr(installers.subprocess, 'run', fake_iscc)
    result = installers.build_windows(tmp_path, '1.2.3', tmp_path / 'hub.exe', tmp_path / 'app.ico', output,
                                      env={'ISCC': str(iscc)})
    assert result == [output / 'ai-profile-hub-1.2.3-windows-x64-setup.exe']
    command = calls[0]
    assert command[0] == str(iscc) and command[-1].endswith('windows.iss')
    assert '/DAppVersion=1.2.3' in command and f'/DSourceExe={tmp_path / "hub.exe"}' in command


def test_windows_installer_name_and_version_carry_the_build_number(tmp_path, monkeypatch):
    iscc = tmp_path / 'ISCC.exe'
    iscc.touch()
    output = tmp_path / 'out'
    output.mkdir()
    calls = []

    def fake_iscc(command, **kwargs):
        calls.append(command)
        (output / 'ai-profile-hub-1.2.3-build157-windows-x64-setup.exe').touch()

    monkeypatch.setattr(installers.subprocess, 'run', fake_iscc)
    result = installers.build_windows(tmp_path, '1.2.3', tmp_path / 'hub.exe', tmp_path / 'app.ico', output,
                                      env={'ISCC': str(iscc)}, build=157)
    assert result == [output / 'ai-profile-hub-1.2.3-build157-windows-x64-setup.exe']
    assert '/DAppVersion=1.2.3.157' in calls[0]
    assert '/DOutputBaseName=ai-profile-hub-1.2.3-build157-windows-x64-setup' in calls[0]


def test_windows_script_is_per_user_with_a_default_desktop_shortcut():
    script = (installers.TEMPLATES / 'windows.iss').read_text(encoding='utf-8')
    assert 'PrivilegesRequired=lowest' in script
    assert 'DefaultDirName={autopf}\\AI Profile Hub' in script
    task = next(line for line in script.splitlines() if line.startswith('Name: "desktopicon"'))
    assert 'unchecked' not in task
    assert '{autodesktop}\\AI Profile Hub' in script


def test_windows_setup_starts_hub_through_explorer():
    # A direct child of Setup inherits RedirectionGuard, and so does every client Hub opens.
    script = (installers.TEMPLATES / 'windows.iss').read_text(encoding='utf-8')
    section = script.split('[Run]', 1)[1].split('[Code]', 1)[0]
    entries = [line for line in section.splitlines() if line.startswith('Filename:')]
    assert len(entries) == 1
    assert entries[0].startswith('Filename: "{win}\\explorer.exe"; Parameters: """{app}\\ai-profile-hub.exe""";')
    assert 'postinstall' in entries[0] and 'skipifsilent' in entries[0]


def test_windows_uninstall_removes_only_link_handlers_of_this_installation():
    script = (installers.TEMPLATES / 'windows.iss').read_text(encoding='utf-8')
    assert "RemoveLinkHandler('AIProfileHub.ClaudeLink', '--unregister-claude-links')" in script
    assert "RemoveLinkHandler('AIProfileHub.CodexLink', '--unregister-codex-links')" in script
    assert "ExpandConstant('{app}\\ai-profile-hub.exe')" in script and 'usUninstall' in script


def test_macos_postinstall_links_the_installed_bundle():
    script = installers.render('macos-postinstall', APP_BUNDLE='AI Profile Hub.app')
    assert '/Applications/AI Profile Hub.app' in script and '@' not in script
    assert 'sudo -u "$user" ln -sfn' in script


def test_appimage_tool_digest_is_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(installers, 'machine', lambda: 'x86_64')
    tool = installers.appimage_tool_path(tmp_path, 'appimagetool', 'x86_64')
    with pytest.raises(installers.ToolMissing, match='fetch-appimage-tools'):
        installers.find_appimage_tool(tmp_path, 'appimagetool', env={})
    tool.parent.mkdir(parents=True)
    tool.write_bytes(b'not the pinned tool')
    with pytest.raises(SystemExit, match='pinned SHA-256'):
        installers.find_appimage_tool(tmp_path, 'appimagetool', env={})


def test_build_checks_installer_tools_before_compiling(tmp_path, monkeypatch):
    (tmp_path / 'profile_switch').mkdir()
    (tmp_path / 'profile_switch' / '__init__.py').write_text('__version__ = "1.2.3"\n')
    monkeypatch.setattr(build, 'ROOT', tmp_path)
    monkeypatch.setattr(build.sys, 'argv', ['build.py'])

    def missing(root, env=None):
        raise installers.ToolMissing('tool missing')

    def compile_called(*args, **kwargs):
        raise AssertionError('the build compiled before checking installer tools')

    monkeypatch.setattr(build.package_installers, 'check_tools', missing)
    monkeypatch.setattr(build.compileall, 'compile_dir', compile_called)
    with pytest.raises(SystemExit, match='tool missing'):
        build.main()


def linux_package(tmp_path):
    package = tmp_path / 'package'
    package.mkdir()
    binary = package / 'ai-profile-hub'
    binary.write_text('#!/bin/sh\necho hub\n', encoding='utf-8')
    binary.chmod(0o755)
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        (package / name).write_text(name)
    return package


@POSIX
def test_tarball_holds_app_icon_and_executable_installer(tmp_path, monkeypatch):
    monkeypatch.setattr(installers, 'machine', lambda: 'x86_64')
    output, stage = tmp_path / 'out', tmp_path / 'stage'
    output.mkdir()
    stage.mkdir()
    icon = build.ROOT / 'profile_switch' / 'assets' / 'app-icon.svg'
    archive = installers.build_tarball(tmp_path, '1.2.3', linux_package(tmp_path), icon, output, stage)
    assert archive.name == 'ai-profile-hub-1.2.3-linux-x86_64.tar.gz'
    with tarfile.open(archive) as stream:
        members = {member.name: member for member in stream.getmembers()}
    base = 'ai-profile-hub-1.2.3-linux-x86_64'
    assert members[f'{base}/install.sh'].mode & 0o111
    assert members[f'{base}/app/ai-profile-hub'].mode & 0o111
    assert f'{base}/ai-profile-hub.svg' in members


@POSIX
def test_deb_control_and_desktop_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(installers, 'machine', lambda: 'x86_64')
    dpkg = tmp_path / 'bin' / 'dpkg-deb'
    dpkg.parent.mkdir()
    dpkg.write_text('#!/bin/sh\n', encoding='utf-8')
    dpkg.chmod(0o755)
    output, stage = tmp_path / 'out', tmp_path / 'stage'
    output.mkdir()
    stage.mkdir()
    calls = []
    monkeypatch.setattr(installers.subprocess, 'run', lambda command, **kwargs: calls.append(command))
    icon = build.ROOT / 'profile_switch' / 'assets' / 'app-icon.svg'
    result = installers.build_deb(tmp_path, '1.2.3', linux_package(tmp_path), icon, output, stage,
                                  env={'PATH': str(dpkg.parent)})
    assert result == output / 'ai-profile-hub_1.2.3_amd64.deb'
    tree = stage / 'deb'
    control = (tree / 'DEBIAN' / 'control').read_text()
    assert 'Package: ai-profile-hub\nVersion: 1.2.3\n' in control and 'Architecture: amd64' in control
    assert os.readlink(tree / 'usr' / 'bin' / 'ai-profile-hub') == '/opt/ai-profile-hub/ai-profile-hub'
    entry = (tree / 'usr' / 'share' / 'applications' / 'ai-profile-hub.desktop').read_text()
    assert 'Exec=/opt/ai-profile-hub/ai-profile-hub' in entry and 'X-AI-Profile-Hub-Installer=deb' in entry
    assert (tree / 'DEBIAN' / 'postinst').stat().st_mode & 0o111
    assert calls[0][:3] == [str(dpkg), '--root-owner-group', '--build']


@POSIX
def test_linux_install_script_adds_and_removes_menu_entry_and_desktop_link(tmp_path):
    bundle = tmp_path / 'bundle'
    package = linux_package(tmp_path)
    shutil.copytree(package, bundle / 'app')
    shutil.copy2(build.ROOT / 'profile_switch' / 'assets' / 'app-icon.svg', bundle / 'ai-profile-hub.svg')
    installers.write_script(bundle / 'install.sh', installers.render('linux-install.sh', VERSION='1.2.3'))
    home = tmp_path / 'home with space'
    (home / 'Desktop').mkdir(parents=True)
    profiles = home / '.local' / 'share' / 'ai-profile-hub'
    profiles.mkdir(parents=True)
    (profiles / 'profiles.json').write_text('{}')
    env = {'HOME': str(home), 'PATH': '/usr/bin:/bin'}
    subprocess.run(['sh', str(bundle / 'install.sh')], env=env, check=True, capture_output=True)
    prefix = home / '.local' / 'lib' / 'ai-profile-hub'
    link = home / 'Desktop' / 'ai-profile-hub.desktop'
    menu = home / '.local' / 'share' / 'applications' / 'ai-profile-hub.desktop'
    assert (prefix / 'ai-profile-hub').is_file()
    assert f'Exec="{prefix / "ai-profile-hub"}"' in link.read_text()
    assert link.stat().st_mode & 0o111 and menu.is_file()
    assert os.readlink(home / '.local' / 'bin' / 'ai-profile-hub') == str(prefix / 'ai-profile-hub')
    subprocess.run(['sh', str(prefix / 'install.sh'), '--uninstall'], env=env, check=True, capture_output=True)
    assert not link.exists() and not menu.exists() and not prefix.exists()
    assert not (home / '.local' / 'bin' / 'ai-profile-hub').exists()
    assert (profiles / 'profiles.json').read_text() == '{}'


@POSIX
def test_linux_install_script_keeps_a_foreign_desktop_file(tmp_path):
    bundle = tmp_path / 'bundle'
    shutil.copytree(linux_package(tmp_path), bundle / 'app')
    shutil.copy2(build.ROOT / 'profile_switch' / 'assets' / 'app-icon.svg', bundle / 'ai-profile-hub.svg')
    installers.write_script(bundle / 'install.sh', installers.render('linux-install.sh', VERSION='1.2.3'))
    home = tmp_path / 'home'
    (home / 'Desktop').mkdir(parents=True)
    foreign = home / 'Desktop' / 'ai-profile-hub.desktop'
    foreign.write_text('[Desktop Entry]\nName=Mine\n')
    own_command = home / '.local' / 'bin' / 'ai-profile-hub'
    own_command.parent.mkdir(parents=True)
    own_command.write_text('#!/bin/sh\necho mine\n')
    env = {'HOME': str(home), 'PATH': '/usr/bin:/bin'}
    result = subprocess.run(['sh', str(bundle / 'install.sh')], env=env, check=True, capture_output=True, text=True)
    assert f'Kept the existing {foreign}' in result.stdout and f'Kept the existing {own_command}' in result.stdout
    subprocess.run(['sh', str(home / '.local/lib/ai-profile-hub/install.sh'), '--uninstall'], env=env, check=True)
    assert foreign.read_text() == '[Desktop Entry]\nName=Mine\n'
    assert own_command.read_text() == '#!/bin/sh\necho mine\n'


def stub(directory, name, body):
    path = directory / name
    path.write_text('#!/bin/sh\n' + body, encoding='utf-8')
    path.chmod(0o755)


@POSIX
def test_deb_scripts_link_and_unlink_for_the_sudo_user(tmp_path):
    home = tmp_path / 'home'
    (home / 'Desktop').mkdir(parents=True)
    applications = tmp_path / 'applications'
    applications.mkdir()
    entry = applications / 'ai-profile-hub.desktop'
    entry.write_text(installers.desktop_entry('/opt/ai-profile-hub/ai-profile-hub', 'X-AI-Profile-Hub-Installer=deb'))
    stubs = tmp_path / 'stubs'
    stubs.mkdir()
    # runuser runs the command directly; getent answers for one test user; install copies the test entry.
    stub(stubs, 'runuser', 'shift 3\nexec "$@"\n')
    stub(stubs, 'getent', f'echo "tester:x:1000:1000::{home}:/bin/sh"\n')
    stub(stubs, 'xdg-user-dir', f'echo "{home}/Desktop"\n')
    stub(stubs, 'gio', 'exit 0\n')
    real_install = shutil.which('install')
    stub(stubs, 'install', f'shift 2\nexec "{real_install}" -m 0755 "{entry}" "$2"\n')
    env = {'PATH': f'{stubs}:/usr/bin:/bin', 'SUDO_USER': 'tester'}
    link = home / 'Desktop' / 'ai-profile-hub.desktop'
    postinst = installers.write_script(tmp_path / 'postinst', installers.render('deb-postinst'))
    subprocess.run(['sh', str(postinst), 'configure'], env=env, check=True)
    assert link.read_text() == entry.read_text() and link.stat().st_mode & 0o111
    postrm = installers.write_script(tmp_path / 'postrm', installers.render('deb-postrm'))
    subprocess.run(['sh', str(postrm), 'remove'], env=env, check=True)
    assert not link.exists()
    link.write_text('[Desktop Entry]\nName=Mine\n')
    subprocess.run(['sh', str(postinst), 'configure'], env=env, check=True)
    subprocess.run(['sh', str(postrm), 'remove'], env=env, check=True)
    assert link.read_text() == '[Desktop Entry]\nName=Mine\n'
    link.unlink()
    subprocess.run(['sh', str(postinst), 'configure'], env={'PATH': env['PATH']}, check=True)
    assert not link.exists()


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows build integration')
def test_build_passes_the_onefile_executable_and_icon_to_the_installer(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(build, 'git_build_info', lambda root: None)
    monkeypatch.setattr(build.package_installers, 'check_tools', lambda root, env=None: None)
    monkeypatch.setattr(build.package_installers, 'build_installers',
                        lambda root, version, source, icon=None, build=None: calls.append((source, icon)) or [Path('x.exe')])
    root = tmp_path
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        shutil.copy2(build.ROOT / name, root / name)
    shutil.copytree(build.ROOT / 'docs' / 'licenses', root / 'docs' / 'licenses')
    (root / 'profile_switch').mkdir()
    (root / 'profile_switch' / '__init__.py').touch()
    shutil.copytree(build.ROOT / 'profile_switch' / 'assets', root / 'profile_switch' / 'assets')
    monkeypatch.setattr(build, 'ROOT', root)
    monkeypatch.setattr(build.sys, 'argv', ['build.py'])

    def fake_deploy(command, **kwargs):
        if '--force' in command:
            (root / 'deployment' / 'native' / 'package' / 'ai-profile-hub.exe').touch()

    monkeypatch.setattr(build.subprocess, 'run', fake_deploy)
    build.main()
    assert calls == [(root / 'setups' / 'ai-profile-hub' / 'ai-profile-hub.exe',
                      root / 'deployment' / 'native' / 'app.ico')]
