"""Build the installer packages for the package that scripts/build.py made.

- Windows: a per-user Inno Setup installer with Start menu and desktop shortcuts and an uninstaller.
- macOS: a .pkg that installs the app in /Applications and links it on the user's desktop.
- Linux: a tar.gz with a per-user install.sh, a .deb for /opt and an AppImage. Each adds a menu entry
  and a desktop link (the AppImage through `--install`).

Run `python scripts/package_installers.py fetch-appimage-tools` once on Linux to download the pinned
appimagetool and AppImage runtime into dist/tools. Installers go in setups/installers.
"""

import argparse
import hashlib
import os
from pathlib import Path
import platform
import plistlib
import shutil
import subprocess
import sys
import tarfile
import urllib.request

SCRIPTS = Path(__file__).resolve().parent
TEMPLATES = SCRIPTS / 'installer'
APP_ID = 'ai-profile-hub'
APP_NAME = 'AI Profile Hub'
BUNDLE_ID = 'io.github.dennidalpos.ai-profile-hub'
HOMEPAGE = 'https://github.com/dennidalpos/ai-profile-hub'
SUMMARY = 'Save and reopen work and personal profiles for AI clients'
DEB_ARCHITECTURES = {'x86_64': 'amd64', 'amd64': 'amd64', 'aarch64': 'arm64', 'arm64': 'arm64'}

# Pinned AppImage tools: name -> (url, sha256), per processor.
APPIMAGE_TOOLS = {
    'x86_64': {
        'appimagetool': ('https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage',
                         'ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0'),
        'runtime': ('https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64',
                    '2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d'),
    },
    'aarch64': {
        'appimagetool': ('https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-aarch64.AppImage',
                         'f0837e7448a0c1e4e650a93bb3e85802546e60654ef287576f46c71c126a9158'),
        'runtime': ('https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-aarch64',
                    '00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444'),
    },
}
APPIMAGE_ENV = {'appimagetool': 'APPIMAGETOOL', 'runtime': 'APPIMAGE_RUNTIME'}
SKIP_HINT = 'Rerun with --no-installer to build only the package.'


class ToolMissing(SystemExit):
    """A required installer tool is not available; the message says how to get it."""


def machine():
    name = platform.machine().lower()
    return {'amd64': 'x86_64', 'arm64': 'aarch64' if sys.platform.startswith('linux') else 'arm64'}.get(name, name)


def output_directory(root):
    return Path(root) / 'setups' / 'installers'


def staging_directory(root):
    return Path(root) / 'deployment' / 'installers'


def reset_directory(root, path):
    """Replace only the two generated installer directories."""
    root = Path(root)
    if path not in (output_directory(root), staging_directory(root)):
        raise RuntimeError(f'Refusing to replace an unexpected installer directory: {path}')
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)


def sha256_of(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def render(template, **values):
    text = (TEMPLATES / template).read_text(encoding='utf-8')
    for key, value in values.items():
        text = text.replace(f'@{key}@', str(value))
    return text


def write_script(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    path.chmod(0o755)
    return path


def copy_icon(icon, destination):
    shutil.copyfile(icon, destination)
    destination.chmod(0o644)
    return destination


def desktop_entry(executable, marker):
    return ('[Desktop Entry]\nType=Application\nVersion=1.0\n'
            f'Name={APP_NAME}\nComment={SUMMARY}\nExec={executable}\nIcon={APP_ID}\n'
            f'Terminal=false\nCategories=Utility;\n{marker}\n')


# Tool discovery -----------------------------------------------------------------------------------

def find_iscc(env=None):
    env = os.environ if env is None else env
    configured = env.get('ISCC')
    if configured:
        if Path(configured).is_file():
            return Path(configured)
        raise ToolMissing(f'ISCC is set to {configured}, which does not exist. {SKIP_HINT}')
    found = shutil.which('iscc', path=env.get('PATH'))
    if found:
        return Path(found)
    for base in (env.get('ProgramFiles(x86)'), env.get('ProgramFiles'),
                 env.get('LOCALAPPDATA') and str(Path(env['LOCALAPPDATA']) / 'Programs')):
        if base and (Path(base) / 'Inno Setup 6' / 'ISCC.exe').is_file():
            return Path(base) / 'Inno Setup 6' / 'ISCC.exe'
    raise ToolMissing('The Windows installer needs Inno Setup 6. Install it with '
                      '"winget install JRSoftware.InnoSetup" or from https://jrsoftware.org/isinfo.php, '
                      f'or point the ISCC variable at ISCC.exe. {SKIP_HINT}')


def find_command(name, hint, env=None):
    env = os.environ if env is None else env
    found = shutil.which(name, path=env.get('PATH'))
    if not found:
        raise ToolMissing(f'{hint} {SKIP_HINT}')
    return Path(found)


def appimage_tool_path(root, name, arch):
    url = APPIMAGE_TOOLS[arch][name][0]
    return Path(root) / 'dist' / 'tools' / f'{url.rsplit("/", 2)[-2]}-{url.rsplit("/", 1)[-1]}'


def find_appimage_tool(root, name, env=None):
    env = os.environ if env is None else env
    arch = machine()
    if arch not in APPIMAGE_TOOLS:
        raise ToolMissing(f'No pinned AppImage tools for the {arch} processor. {SKIP_HINT}')
    configured = env.get(APPIMAGE_ENV[name])
    path = Path(configured) if configured else appimage_tool_path(root, name, arch)
    if not path.is_file():
        raise ToolMissing(f'The AppImage needs the pinned {name} at {path}. Download it with '
                          f'"python scripts/package_installers.py fetch-appimage-tools" '
                          f'or set {APPIMAGE_ENV[name]}. {SKIP_HINT}')
    if not configured and sha256_of(path) != APPIMAGE_TOOLS[arch][name][1]:
        raise SystemExit(f'{path} does not match its pinned SHA-256. Delete it and download it again.')
    return path


def check_tools(root, env=None):
    """Fail before the long compile when an installer tool for this system is missing."""
    if sys.platform == 'win32':
        find_iscc(env)
    elif sys.platform == 'darwin':
        find_command('pkgbuild', 'The macOS installer needs pkgbuild. Install the Xcode Command Line Tools '
                     'with "xcode-select --install".', env)
    else:
        find_command('dpkg-deb', 'The .deb package needs dpkg-deb. Install the dpkg package of your distribution.', env)
        find_appimage_tool(root, 'appimagetool', env)
        find_appimage_tool(root, 'runtime', env)


def fetch_appimage_tools(root):
    """Download the pinned appimagetool and runtime for this processor and verify them."""
    arch = machine()
    if arch not in APPIMAGE_TOOLS:
        raise SystemExit(f'No pinned AppImage tools for the {arch} processor.')
    for name, (url, digest) in APPIMAGE_TOOLS[arch].items():
        target = appimage_tool_path(root, name, arch)
        if target.is_file() and sha256_of(target) == digest:
            print(f'{name}: {target} (already present)')
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + '.part')
        print(f'{name}: downloading {url}')
        with urllib.request.urlopen(url, timeout=120) as response, partial.open('wb') as stream:
            shutil.copyfileobj(response, stream)
        if sha256_of(partial) != digest:
            partial.unlink()
            raise SystemExit(f'{url} does not match its pinned SHA-256; nothing was kept.')
        partial.chmod(0o755)
        os.replace(partial, target)
        print(f'{name}: {target}')


# Builders -----------------------------------------------------------------------------------------

def build_windows(root, version, executable, icon, output, env=None, build=None):
    iscc = find_iscc(env)
    suffix = f'-build{build}' if build is not None else ''
    name = f'{APP_ID}-{version}{suffix}-windows-x64-setup'
    app_version = f'{version}.{build}' if build is not None else version
    command = [str(iscc), '/Q', f'/DAppVersion={app_version}', f'/DSourceExe={executable}', f'/DIconFile={icon}',
               f'/DLicenseFile={Path(root) / "LICENSE"}', f'/DNoticesFile={Path(root) / "THIRD_PARTY_NOTICES.md"}',
               f'/DOutputDir={output}', f'/DOutputBaseName={name}', str(TEMPLATES / 'windows.iss')]
    subprocess.run(command, check=True)
    installer = output / f'{name}.exe'
    if not installer.is_file():
        raise SystemExit(f'Inno Setup did not produce {installer}.')
    return [installer]


def build_macos(root, version, bundle, output, stage, env=None):
    pkgbuild = find_command('pkgbuild', 'The macOS installer needs pkgbuild (xcode-select --install).', env)
    package_root = stage / 'pkg-root'
    (package_root / 'Applications').mkdir(parents=True)
    shutil.copytree(bundle, package_root / 'Applications' / bundle.name, symlinks=True)
    scripts = stage / 'pkg-scripts'
    write_script(scripts / 'postinstall', render('macos-postinstall', APP_BUNDLE=bundle.name))
    components = stage / 'components.plist'
    subprocess.run([str(pkgbuild), '--analyze', '--root', str(package_root), str(components)], check=True)
    with components.open('rb') as stream:
        entries = plistlib.load(stream)
    for entry in entries:
        # Always install in /Applications, even when another copy of the app exists elsewhere.
        entry['BundleIsRelocatable'] = False
    with components.open('wb') as stream:
        plistlib.dump(entries, stream)
    installer = output / f'{APP_ID}-{version}-macos-{machine()}.pkg'
    subprocess.run([str(pkgbuild), '--root', str(package_root), '--component-plist', str(components),
                    '--scripts', str(scripts), '--identifier', BUNDLE_ID, '--version', version,
                    '--install-location', '/', str(installer)], check=True)
    return [installer]


def linux_payload(package, destination):
    shutil.copytree(package, destination, symlinks=True)
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        if not (destination / name).exists():
            raise SystemExit(f'The package at {package} is missing {name}.')


def build_tarball(root, version, package, icon, output, stage):
    arch = machine()
    base = f'{APP_ID}-{version}-linux-{arch}'
    folder = stage / base
    linux_payload(package, folder / 'app')
    copy_icon(icon, folder / f'{APP_ID}.svg')
    write_script(folder / 'install.sh', render('linux-install.sh', VERSION=version))
    archive = output / f'{base}.tar.gz'
    with tarfile.open(archive, 'w:gz') as stream:
        stream.add(folder, arcname=base)
    return archive


def build_deb(root, version, package, icon, output, stage, env=None):
    dpkg_deb = find_command('dpkg-deb', 'The .deb package needs dpkg-deb.', env)
    arch = machine()
    deb_arch = DEB_ARCHITECTURES.get(arch)
    if deb_arch is None:
        raise SystemExit(f'No Debian architecture is known for the {arch} processor.')
    tree = stage / 'deb'
    linux_payload(package, tree / 'opt' / APP_ID)
    (tree / 'usr' / 'bin').mkdir(parents=True)
    (tree / 'usr' / 'bin' / APP_ID).symlink_to(f'/opt/{APP_ID}/{APP_ID}')
    applications = tree / 'usr' / 'share' / 'applications'
    applications.mkdir(parents=True)
    (applications / f'{APP_ID}.desktop').write_text(
        desktop_entry(f'/opt/{APP_ID}/{APP_ID}', 'X-AI-Profile-Hub-Installer=deb'), encoding='utf-8', newline='\n')
    icons = tree / 'usr' / 'share' / 'icons' / 'hicolor' / 'scalable' / 'apps'
    icons.mkdir(parents=True)
    copy_icon(icon, icons / f'{APP_ID}.svg')
    size = sum(path.lstat().st_size for path in tree.rglob('*') if not path.is_dir()) // 1024 + 1
    control = tree / 'DEBIAN'
    control.mkdir(mode=0o755)
    (control / 'control').write_text(
        f'Package: {APP_ID}\nVersion: {version}\nSection: utils\nPriority: optional\n'
        f'Architecture: {deb_arch}\nInstalled-Size: {size}\n'
        f'Maintainer: AI Profile Hub <{HOMEPAGE}/issues>\n'
        'Depends: libc6 (>= 2.34), libegl1, libopengl0\nRecommends: xdg-user-dirs\n'
        f'Homepage: {HOMEPAGE}\nDescription: Desktop launcher for AI client profiles\n'
        ' Saves and reopens work and personal profiles for Claude Code, Codex and\n'
        ' Antigravity / Gemini, each with its own data folder.\n', encoding='utf-8', newline='\n')
    write_script(control / 'postinst', render('deb-postinst'))
    write_script(control / 'postrm', render('deb-postrm'))
    installer = output / f'{APP_ID}_{version}_{deb_arch}.deb'
    subprocess.run([str(dpkg_deb), '--root-owner-group', '--build', str(tree), str(installer)], check=True)
    return installer


def build_appimage(root, version, package, icon, output, stage, env=None):
    tool = find_appimage_tool(root, 'appimagetool', env)
    runtime = find_appimage_tool(root, 'runtime', env)
    arch = machine()
    appdir = stage / 'AppDir'
    linux_payload(package, appdir / 'usr' / 'lib' / APP_ID)
    write_script(appdir / 'AppRun', '#!/bin/sh\n'
                 '# --install and --uninstall add or remove the menu entry and the desktop link.\n'
                 'here=$(dirname -- "$(readlink -f -- "$0")")\n'
                 'case "${1:-}" in\n  --install|--uninstall) exec sh "$here/install.sh" "$1" ;;\nesac\n'
                 f'exec "$here/usr/lib/{APP_ID}/{APP_ID}" "$@"\n')
    write_script(appdir / 'install.sh', render('linux-install.sh', VERSION=version))
    copy_icon(icon, appdir / f'{APP_ID}.svg')
    (appdir / f'{APP_ID}.desktop').write_text(desktop_entry(APP_ID, 'X-AppImage-Version=' + version),
                                              encoding='utf-8', newline='\n')
    installer = output / f'{APP_ID}-{version}-linux-{arch}.AppImage'
    child = dict(os.environ if env is None else env, ARCH=arch, APPIMAGE_EXTRACT_AND_RUN='1')
    subprocess.run([str(tool), '--no-appstream', '--runtime-file', str(runtime), str(appdir), str(installer)],
                   check=True, env=child)
    return installer


def build_installers(root, version, package, icon=None, env=None, build=None):
    """Build every installer for this system from a finished package; returns their paths."""
    root = Path(root)
    output, stage = output_directory(root), staging_directory(root)
    check_tools(root, env)
    reset_directory(root, stage)
    reset_directory(root, output)
    svg = root / 'profile_switch' / 'assets' / 'app-icon.svg'
    if sys.platform == 'win32':
        # Only Windows names installers with the build number; pkgbuild --version takes three numeric parts.
        return build_windows(root, version, package, icon, output, env, build=build)
    if sys.platform == 'darwin':
        return build_macos(root, version, package, output, stage, env)
    return [build_tarball(root, version, package, svg, output, stage),
            build_deb(root, version, package, svg, output, stage, env),
            build_appimage(root, version, package, svg, output, stage, env)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['fetch-appimage-tools', 'check'])
    args = parser.parse_args()
    root = SCRIPTS.parent
    if args.command == 'fetch-appimage-tools':
        fetch_appimage_tools(root)
    else:
        check_tools(root)
        print('Installer tools for this system are available.')


if __name__ == '__main__':
    main()
