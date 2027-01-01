"""Launch user-installed clients with per-profile state."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib
from uuid import UUID

from .catalog import CLI_NAMES, TARGETS, URLS
from .store import data_root
from .platform_tools import (CLAUDE_PACKAGES, USER_ENVIRONMENT_JOURNAL, desktop_processes, detached, open_terminal, powershell,
                             private_directory, temporary_user_environment, terminate_processes, windows_package_path)


@dataclass(frozen=True)
class Command:
    argv: list[str]
    env: dict[str, str]
    cwd: Path


def executable(path):
    if not (path.is_file() and os.access(path, os.X_OK)):
        return False
    if sys.platform == "win32" and path.suffix.lower() in (".exe", ".com"):
        # Windows reports every file as executable, so require the PE header ("MZ") of a real program.
        # Scripts such as .cmd and .bat are valid launchers and are not checked.
        try:
            with path.open("rb") as handle:
                return handle.read(2) == b"MZ"
        except OSError:
            return False
    return True


def browser_candidates():
    if sys.platform == "darwin":
        for base in (Path("/Applications"), Path.home() / "Applications"):
            for name in ("Google Chrome", "Chromium"):
                yield base / f"{name}.app" / "Contents" / "MacOS" / name
    elif sys.platform == "win32":
        for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(key)
            if base:
                yield Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"
                yield Path(base) / "Chromium" / "Application" / "chrome.exe"
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            path = shutil.which(name)
            if path:
                yield Path(path)


def browser_path(store):
    saved = store.browser()
    if saved:
        if executable(saved):
            return saved
        raise OSError("The configured browser is unavailable. In Settings, choose another executable or use browser auto-detection.")
    browser = next((path for path in browser_candidates() if executable(path)), None)
    if browser is None:
        raise OSError("Install Google Chrome or Chromium, or choose its executable in Settings.")
    return browser


# Variables that reroute a client through a gateway or another cloud account; a launch that inherits one would
# not use the profile's own account, so it is refused instead of silently changed.
GATEWAY_OVERRIDES = {
    # Claude Code treats an empty value as unset, so only a non-empty value is refused.
    "claude": ("ANTHROPIC_BASE_URL", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
               "CLAUDE_CODE_USE_MANTLE", "CLAUDE_CODE_USE_ANTHROPIC_AWS", "CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD"),
    "chatgpt": ("OPENAI_BASE_URL", "OPENAI_API_BASE"),
    "gemini": ("GOOGLE_GEMINI_BASE_URL", "GOOGLE_VERTEX_BASE_URL", "GEMINI_CLI_CUSTOM_HEADERS"),
}


def client_environment(service):
    env = os.environ.copy()
    for name in GATEWAY_OVERRIDES[service]:
        if env.get(name):
            raise ValueError(
                f"Cannot isolate this profile while {name} is set. "
                "Ask your administrator for a compatible sign-in configuration. "
                "For an unmanaged environment, start Hub from the desktop shortcut or a terminal where this variable is not set."
            )
    credentials = {
        "claude": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN",
                   "CLAUDE_CODE_OAUTH_REFRESH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_FOUNDRY_API_KEY",
                   "ANTHROPIC_FOUNDRY_AUTH_TOKEN", "AWS_BEARER_TOKEN_BEDROCK", "ANTHROPIC_AWS_API_KEY"),
        "chatgpt": ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN"),
        "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS",
                   "GOOGLE_CLOUD_ACCESS_TOKEN", "GOOGLE_GENAI_USE_GCA", "GOOGLE_GENAI_USE_VERTEXAI",
                   "GEMINI_CLI_USE_COMPUTE_ADC", "CLOUD_SHELL", "AGY_ADC_AUTH",
                   "GEMINI_CLI_AUTH_OVERRIDE", "google_application_credentials"),
    }
    for name in credentials[service]:
        env.pop(name, None)
    return env


MAC_BUNDLES = {
    ("claude", "desktop"): (("Claude", "Claude"),),
    ("chatgpt", "desktop"): (("Codex", "Codex"), ("ChatGPT", "ChatGPT")),
    ("gemini", "ide"): (("Antigravity IDE", "Antigravity IDE"), ("Antigravity IDE", "Electron")),
    ("gemini", "desktop"): (("Antigravity", "Antigravity"), ("Antigravity", "Electron")),
}
WINDOWS_DESKTOP = {
    ("claude", "desktop"): ("AnthropicClaude/Claude.exe", "Programs/Claude/Claude.exe"),
    ("chatgpt", "desktop"): ("Programs/OpenAI/Codex/Codex.exe", "Programs/Codex/Codex.exe"),
    ("gemini", "ide"): ("Programs/Antigravity/Antigravity IDE.exe", "Programs/Antigravity IDE/Antigravity IDE.exe"),
    ("gemini", "desktop"): ("Programs/Antigravity/Antigravity.exe",),
}
LINUX_DESKTOP = {
    ("claude", "desktop"): ("claude-desktop",),
    ("chatgpt", "desktop"): ("codex-desktop", "chatgpt-desktop", "chatgpt"),
    ("gemini", "ide"): ("antigravity-ide",),
    ("gemini", "desktop"): ("antigravity",),
}
WINDOWS_STORE_TIMEOUT = 30


def windows_package(key):
    names = {("claude", "desktop"): CLAUDE_PACKAGES, ("chatgpt", "desktop"): ("OpenAI.Codex",)}.get(key)
    if not names:
        return None
    package = names[0]
    try:
        # Read the package identity only. Accessing InstallLocation through Appx can hang.
        # One line per installed identity, in order of preference.
        found = powershell("; ".join(f"Get-AppxPackage -Name '{name}' | Sort-Object Version -Descending | "
                                     "Select-Object -First 1 -ExpandProperty PackageFullName" for name in names),
                           timeout=WINDOWS_STORE_TIMEOUT).split()
    except subprocess.TimeoutExpired as error:
        raise OSError(f"Windows Store detection for {package} timed out after {WINDOWS_STORE_TIMEOUT} seconds. "
                      "Refresh detection or choose the executable in the profile editor.") from error
    except subprocess.CalledProcessError as error:
        raise OSError(f"Windows could not query the Store package for {package}. "
                      "Refresh detection or choose the executable in the profile editor.") from error
    if not found:
        return None
    full_name = found[0]
    if package == "Claude" and full_name.partition("_")[2].startswith("2.42304."):
        raise ValueError("Update Claude Desktop. MSIX version 2.42304.x may ignore the separate profile.")
    location = windows_package_path(full_name)
    programs = ("Claude.exe",) if package == "Claude" else ("ChatGPT.exe", "Codex.exe")
    return next((path for name in programs if (path := location / "app" / name).is_file()), None)


def claude_app_id(entries, program):
    """Start menu identity of the Claude package that holds `program`, or of the preferred installed one."""
    folders = [part.casefold() for part in Path(program).parts]
    chosen = [name for name in CLAUDE_PACKAGES if any(part.startswith(f"{name.casefold()}_") for part in folders)]
    for name in chosen or CLAUDE_PACKAGES:
        for line in entries.splitlines():
            if re.fullmatch(rf"{re.escape(name)}_[a-z0-9]+![a-z0-9_.-]+", line.strip(), re.IGNORECASE):
                return line.strip()
    return None


def activate_claude_msix(argv):
    # The package's default activation can accept arguments when direct exec is blocked.
    app_id = claude_app_id(powershell("Get-StartApps | ForEach-Object { $_.AppID }"), argv[0])
    if not app_id:
        raise OSError("Could not find the Claude Desktop app identity in the Start menu.")
    import ctypes
    ole = ctypes.WinDLL("ole32")
    ole.CoInitializeEx.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
    ole.CoInitializeEx.restype = ctypes.c_long
    ole.CoCreateInstance.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong,
                                    ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
    ole.CoCreateInstance.restype = ctypes.c_long
    ole.CoUninitialize.argtypes = ()
    ole.CoUninitialize.restype = None

    def check(result):
        if result < 0:
            raise OSError(f"Could not activate Claude Desktop (0x{result & 0xFFFFFFFF:08X}).")

    clsid = ctypes.create_string_buffer(UUID("45ba127d-10a8-46ea-8ab7-56ea9078943c").bytes_le, 16)
    iid = ctypes.create_string_buffer(UUID("2e941141-7f97-4756-ba1d-9decde894a3d").bytes_le, 16)
    check(ole.CoInitializeEx(None, 2))
    try:
        manager = ctypes.c_void_p()
        check(ole.CoCreateInstance(clsid, None, 4, iid, ctypes.byref(manager)))
        vtable = ctypes.cast(manager, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
        try:
            activate = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                                         ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong))(vtable[3])
            pid = ctypes.c_ulong()
            check(activate(manager, app_id, subprocess.list2cmdline(argv[1:]), 0, ctypes.byref(pid)))
        finally:
            release(manager)
    finally:
        ole.CoUninitialize()


def is_windows_package(path):
    return sys.platform == "win32" and "windowsapps" in (part.casefold() for part in path.parts)


def winget_codex():
    """Codex CLI from WinGet: a portable folder that keeps the release file name, so no `codex` command exists."""
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return []
    packages = Path(local) / "Microsoft/WinGet/Packages"
    try:
        # Only the two program names: the folder also holds codex-*.exe helpers.
        return sorted(path for arch in ("x86_64", "aarch64")
                      for path in packages.glob(f"OpenAI.Codex_*/codex-{arch}-pc-windows-msvc.exe"))
    except OSError:
        return []


def binary_candidates(key):
    if key in CLI_NAMES:
        name = CLI_NAMES[key]
        command = shutil.which(name)
        if command:
            yield Path(command)
        home = Path.home()
        if sys.platform == "win32":
            yield home / ".local" / "bin" / f"{name}.exe"
            if local := os.environ.get("LOCALAPPDATA"):
                yield Path(local) / "Programs/OpenAI/Codex/bin" / f"{name}.exe"
                if name == "agy":
                    yield Path(local) / "agy/bin/agy.exe"
            if roaming := os.environ.get("APPDATA"):
                yield Path(roaming) / "npm" / f"{name}.cmd"
            if key == ("chatgpt", "cli"):
                yield from winget_codex()
        else:
            for parent in (home / ".local/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin")):
                yield parent / name
        return
    if sys.platform == "darwin":
        for base in (Path("/Applications"), Path.home() / "Applications"):
            for bundle, binary in MAC_BUNDLES[key]:
                yield base / f"{bundle}.app" / "Contents" / "MacOS" / binary
    elif sys.platform == "win32":
        package_error = None
        try:
            package = windows_package(key)
        except OSError as error:
            package_error = error
        else:
            if package:
                yield package
        for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("ProgramFiles")):
            if base:
                for name in WINDOWS_DESKTOP[key]:
                    yield Path(base) / name
        if package_error is not None:
            raise package_error
    else:
        for name in LINUX_DESKTOP[key]:
            path = shutil.which(name)
            if path:
                yield Path(path)
        if key == ("gemini", "ide"):
            yield Path("/usr/share/antigravity-ide/antigravity-ide")


def resolve_executable(value):
    path = Path(value).expanduser()
    if sys.platform == "darwin" and path.is_dir() and path.suffix == ".app":
        import plistlib
        with (path / "Contents/Info.plist").open("rb") as stream:
            metadata = plistlib.load(stream)
        binary = metadata.get("CFBundleExecutable") if isinstance(metadata, dict) else None
        if not isinstance(binary, str) or not binary or Path(binary).name != binary:
            raise ValueError("The macOS app bundle does not specify a valid executable.")
        path = path / "Contents" / "MacOS" / binary
    if executable(path):
        return path
    raise OSError(f"Executable unavailable: {path}. Choose another executable in the profile editor.")


def find_binary(profile):
    if profile.executable:
        return resolve_executable(profile.executable)
    key = (profile.service, profile.mode)
    candidate = next((path for path in binary_candidates(key)
                      if executable(path) or (key == ("claude", "desktop") and is_windows_package(path))), None)
    if candidate:
        return candidate
    raise OSError("Client not found. Install it or select its executable in the profile editor.")


def codex_home(folder):
    home = folder / "codex"
    private_directory(home)
    config = home / "config.toml"
    try:
        descriptor = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        text = config.read_text(encoding="utf-8-sig")
        try:
            saved = tomllib.loads(text)
        except tomllib.TOMLDecodeError as error:
            raise ValueError(f"{config} is not valid TOML ({error}). Fix or remove it, then try again.") from error
        if "cli_auth_credentials_store" not in saved:
            # An imported config.toml has no value yet; top-level keys must precede every table.
            # The text is read without its byte order mark, which would be invalid TOML after the new line.
            config.write_text('cli_auth_credentials_store = "file"\n' + text, encoding="utf-8")
        elif saved["cli_auth_credentials_store"] != "file":
            raise ValueError(f'Set cli_auth_credentials_store = "file" in {config} for this profile.') from None
    else:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write('cli_auth_credentials_store = "file"\n')
    return str(home)


def google_home(env, folder):
    home = private_directory(folder / "google-home")
    env.update(HOME=home, GEMINI_CLI_HOME=home,
               CLOUDSDK_CONFIG=private_directory(folder / "google-home" / "gcloud"))
    if sys.platform == "win32":
        drive, path = os.path.splitdrive(home)
        env.update(USERPROFILE=home, HOMEDRIVE=drive, HOMEPATH=path,
                   APPDATA=private_directory(folder / "google-home" / "AppData" / "Roaming"),
                   LOCALAPPDATA=private_directory(folder / "google-home" / "AppData" / "Local"))
    else:
        env.update(XDG_CONFIG_HOME=private_directory(folder / "google-home" / "config"),
                   XDG_DATA_HOME=private_directory(folder / "google-home" / "data"),
                   XDG_STATE_HOME=private_directory(folder / "google-home" / "state"),
                   XDG_CACHE_HOME=private_directory(folder / "google-home" / "cache"))


def resolve_workdir(value):
    cwd = Path(value).expanduser() if value else Path.home()
    if not cwd.is_dir():
        raise OSError(f"Working directory unavailable: {cwd}. Choose another folder in the profile editor.")
    return cwd


def resolve_local_client(profile):
    return find_binary(profile), resolve_workdir(profile.workdir)


def local_command(store, profile, login=False):
    target = TARGETS[profile.service][profile.mode]
    binary, cwd = resolve_local_client(profile)
    if login and target.kind != "cli":
        raise ValueError("Sign in from the desktop client window.")
    folder = store.directory(profile)
    private_directory(folder)
    env = client_environment(profile.service)
    args = []
    if profile.service == "claude":
        env["CLAUDE_CONFIG_DIR"] = private_directory(folder / "claude-code")
        if login:
            args = ["auth", "login"]
    elif profile.service == "chatgpt":
        env["CODEX_HOME"] = codex_home(folder)
        env["CODEX_SQLITE_HOME"] = env["CODEX_HOME"]
        if login:
            args = ["login", "--device-auth"]
    else:
        google_home(env, folder)
        if profile.mode == "gemini-cli":
            env["GEMINI_FORCE_FILE_STORAGE"] = "true"
    if target.kind == "desktop":
        data = folder / ("claude-desktop" if profile.service == "claude" else "desktop")
        args = [f"--user-data-dir={private_directory(data)}"]
        if profile.service == "claude":
            write_claude_devtools(data, profile.devtools)
        if profile.service == "claude" and sys.platform == "darwin":
            env["CLAUDE_USER_DATA_DIR"] = str(data)
        elif profile.service == "chatgpt":
            env["CODEX_ELECTRON_USER_DATA_PATH"] = str(data)
        if profile.mode == "ide":
            args.append(f"--extensions-dir={private_directory(folder / 'extensions')}")
            if profile.workdir:
                args.append(str(cwd))
    return Command([str(binary), *args], env, cwd)


class ClientRunningError(OSError):
    """Another desktop instance of the client is running; `processes` lists (pid, name)."""

    def __init__(self, message, processes):
        super().__init__(message)
        self.processes = tuple(processes)


class ThirdPartyModeError(ValueError):
    """Claude Desktop's inference mode is account-wide and cannot change while the app is running."""


def claude_third_party_config():
    """Shared config where Claude Desktop keeps its account-wide third-party inference mode.

    The macOS and Linux locations follow the app's usual data folders; only Windows is verified.
    """
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Claude-3p" / "claude_desktop_config.json"
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        return Path(local) / "Claude-3p" / "claude_desktop_config.json" if local else None
    config = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config) if config and Path(config).is_absolute() else Path.home() / ".config"
    return base / "Claude-3p" / "claude_desktop_config.json"


def read_claude_third_party(path):
    """Settings of the shared config, or None when it is missing or not readable as settings."""
    if path is None:
        return None
    try:
        saved = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return saved if isinstance(saved, dict) else None


def set_claude_third_party(profile, binary):
    """Before an open, set the account-wide mode this Claude Desktop profile needs, keeping the other settings.

    The app reads the mode at startup and rewrites the file while it runs, so Hub changes it only when no
    Claude Desktop process is left. Without a readable shared config the mode was never set up: nothing is written.
    """
    path = claude_third_party_config()
    saved = read_claude_third_party(path)
    if saved is None or (saved.get("deploymentMode") == "3p") == profile.developer:
        return
    if desktop_conflicts(profile, binary):
        if profile.developer:
            raise ThirdPartyModeError(
                "Claude Desktop is running in its normal mode. A developer profile needs third-party inference mode, "
                "which is shared by the whole account and can change only while Claude Desktop is closed.")
        raise ThirdPartyModeError(
            "Claude Desktop is running in third-party inference (developer) mode: one shared instance serves the "
            "whole account, so this profile cannot keep its own data and sign-in until that instance is closed.")
    saved["deploymentMode"] = "3p" if profile.developer else "1p"
    temporary = path.with_name(path.name + ".hub-tmp")
    try:
        temporary.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        shutil.copymode(path, temporary)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_claude_devtools(data, enabled):
    """Claude Desktop reads allowDevTools from developer_settings.json in its data folder at startup."""
    path = data / "developer_settings.json"
    try:
        saved = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        saved = {}
    settings = saved if isinstance(saved, dict) else {}
    settings["allowDevTools"] = bool(enabled)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def cli_executables(profile):
    """Resolved paths of the terminal client of this product, which must never be treated as the desktop app."""
    found = set()
    for key in CLI_NAMES:
        if key[0] != profile.service:
            continue
        for path in binary_candidates(key):
            try:
                found.add(os.path.normcase(str(path.resolve())))
            except OSError:
                continue
    return found


def embedded_cli(path):
    """True for the Claude Code or Codex program that an editor extension, npm or the desktop app itself carries.

    It shares its name with the desktop app, but closing it would end a terminal or editor session.
    """
    folders = [part.casefold() for part in re.split(r"[\\/]", path)[:-1]]
    return (folders[-1:] == ["resources"] or "claude-code" in folders or "node_modules" in folders
            or any(part.startswith(("anthropic.claude-code", "openai.chatgpt")) for part in folders))


def desktop_conflicts(profile, binary):
    """Return (pid, name) for every running desktop process of this client, helpers excluded."""
    # OAuth protocol handlers can route to the first open window on some builds.
    aliases = {"claude": r"Claude(?:[ -]Desktop)?", "chatgpt": r"Codex(?:-Desktop)?|ChatGPT(?:-Desktop)?",
               "gemini": r"Antigravity(?:[ -]IDE)?"}
    names = aliases[profile.service] + "|" + re.escape(binary.stem)
    cli = cli_executables(profile) - {os.path.normcase(str(binary))}
    if sys.platform == "win32":
        apps = re.compile(rf"(?:{names})\.exe", re.IGNORECASE)
        return [(pid, name) for pid, name, path in desktop_processes()
                if apps.fullmatch(name) and not (path and os.path.normcase(path) in cli)
                and (os.path.normcase(path) == os.path.normcase(str(binary)) or not embedded_cli(path))]
    apps = re.compile(rf'(?:^|[/\\"])(?:{names})(?:\.exe|\.app/|"?(?=\s|$))', re.IGNORECASE)
    found = []
    for pid, _, command in desktop_processes():
        match = apps.search(command)
        if match and "--type=" not in command:
            executable_path = command.split(" --")[0].strip('"')
            if os.path.normcase(executable_path) in cli or (
                    executable_path != str(binary) and embedded_cli(command[:match.end()])):
                continue
            found.append((pid, Path(executable_path).name or match.group(0)))
    return found


def ensure_only_desktop_profile(profile, binary):
    found = desktop_conflicts(profile, binary)
    if found:
        place = " from the Windows notification area or the app menu" if sys.platform == "win32" else ""
        raise ClientRunningError(f"Quit the other desktop instances of this client{place}, then try signing in again.", found)


def close_desktop_client(profile, binary):
    """Force close the running desktop client; fresh detection avoids acting on reused PIDs."""
    found = desktop_conflicts(profile, binary)
    terminate_processes([pid for pid, _ in found])
    remaining = desktop_conflicts(profile, binary)
    if remaining:
        raise ClientRunningError("Some client processes could not be closed. Close them manually.", remaining)
    return found


def open_profile(store, profile, login=False):
    target = TARGETS[profile.service][profile.mode]
    if target.kind == "cli":
        # Check the saved profile before handing off to a separate terminal process.
        # The terminal rechecks it under its session lock before starting the client.
        resolve_local_client(store.profile(profile.id))
        return open_terminal(profile.id, login)
    browser = browser_path(store) if target.kind == "web" else None
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        store.require_profile(db, profile)
        if browser:
            data = private_directory(store.directory(profile) / "browser")
            return detached([str(browser), f"--user-data-dir={data}", "--no-first-run",
                             "--no-default-browser-check", f"--app={URLS[profile.service, profile.mode]}"])
        command = local_command(store, profile)
        if login:
            ensure_only_desktop_profile(profile, Path(command.argv[0]))
        if profile.service == "claude":
            set_claude_third_party(profile, Path(command.argv[0]))
            return start_claude_desktop(command)
        if profile.service == "chatgpt":
            return start_chatgpt_desktop(command)
        return detached(command.argv, env=command.env, cwd=command.cwd)


def start_chatgpt_desktop(command):
    if sys.platform == "win32" and is_windows_package(Path(command.argv[0])):
        # The packaged Codex app ignores our environment, so it is published to the user environment briefly.
        names = ("CODEX_HOME", "CODEX_SQLITE_HOME", "CODEX_ELECTRON_USER_DATA_PATH")
        with temporary_user_environment({name: command.env[name] for name in names},
                                        journal=data_root() / USER_ENVIRONMENT_JOURNAL):
            return detached(command.argv, env=command.env, cwd=command.cwd)
    return detached(command.argv, env=command.env, cwd=command.cwd)


def start_claude_desktop(command):
    if is_windows_package(Path(command.argv[0])):
        try:
            return detached(command.argv, env=command.env, cwd=command.cwd)
        except (FileNotFoundError, PermissionError):
            # Windows activation forwards the data flag but cannot pass our environment.
            return activate_claude_msix(command.argv)
    if sys.platform != "darwin":
        return detached(command.argv, env=command.env, cwd=command.cwd)
    processes = subprocess.run(["/bin/ps", "-axww", "-o", "pid=", "-o", "command="],
                               capture_output=True, text=True, check=True, timeout=5).stdout
    target = " ".join(command.argv)
    for line in processes.splitlines():
        pid, _, running = line.strip().partition(" ")
        if running.lstrip() == target and pid.isdecimal():
            script = ("ObjC.import('AppKit'); "
                      f"var app = $.NSRunningApplication.runningApplicationWithProcessIdentifier({int(pid)}); "
                      "app.unhide; if (!app.activateWithOptions(2)) throw new Error('Activation failed');")
            return subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", script],
                                  capture_output=True, check=True, timeout=5)
    return detached(command.argv, env=command.env, cwd=command.cwd)


def run_cli(store, profile, login):
    if TARGETS[profile.service][profile.mode].kind != "cli":
        raise ValueError("The selected profile does not use a terminal client.")
    with store.lock(profile):
        profile = store.profile(profile.id)
        command = local_command(store, profile, login)
        # Npm on Windows installs .cmd shims. Pass the executable and fixed arguments
        # through PowerShell variables so the path is never interpolated as code.
        argv = command.argv
        if sys.platform == "win32" and Path(argv[0]).suffix.lower() in (".cmd", ".bat"):
            from .platform_tools import windows_powershell
            import json
            command.env["AI_HUB_PROGRAM"] = argv[0]
            command.env["AI_HUB_ARGS"] = json.dumps(argv[1:])
            argv = [str(windows_powershell()), "-NoProfile", "-Command",
                    "$a = @(ConvertFrom-Json $env:AI_HUB_ARGS); & $env:AI_HUB_PROGRAM @a; exit $LASTEXITCODE"]
        print(f"{TARGETS[profile.service][profile.mode].label} · {profile.name}", flush=True)
        return subprocess.run(argv, env=command.env, cwd=command.cwd, check=False).returncode
