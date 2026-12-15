"""Desktop shortcuts that open the Hub or launch one profile, for Windows, macOS and Linux."""

from pathlib import Path
import re
import shlex
import subprocess
import sys

from .platform_tools import application_command, powershell

INVALID_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def shortcut_name(title):
    # Strip after truncating: Windows drops a trailing dot or space from a file name.
    return INVALID_NAME.sub("-", title)[:80].strip(" .-") or "AI Profile Hub"


def desktop_directory():
    """The user's real desktop folder, including redirected ones (OneDrive, XDG)."""
    if sys.platform == "win32":
        try:
            found = powershell("[Environment]::GetFolderPath('Desktop')").strip()
            if found:
                return Path(found)
        except (OSError, subprocess.SubprocessError):
            pass
    elif sys.platform != "darwin":
        try:
            found = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5,
                                   check=True).stdout.strip()
            if found and Path(found) != Path.home():
                return Path(found)
        except (OSError, subprocess.SubprocessError):
            pass
    return Path.home() / "Desktop"


def profile_arguments(profile_id):
    return ["--launch", profile_id]


def desktop_string(value):
    """Escape a value of type string in a .desktop file (backslash, newline, tab, carriage return)."""
    return (value.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r"))


def exec_escape(part):
    """Escape one argument for a quoted Exec= value of a .desktop file.

    The Desktop Entry specification applies the string escapes before the quoting rules, so a quoted
    argument is escaped for quoting first and then as a string: a literal backslash becomes four of them
    and a dollar sign becomes two backslashes and the sign. A percent sign is doubled for field codes.
    """
    quoted = "".join("\\" + char if char in '"`$\\' else char for char in part)
    return desktop_string(quoted).replace("%", "%%")


def _unique(path):
    """Never overwrite a file the user may have edited."""
    candidate, number = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({number}){path.suffix}")
        number += 1
    return candidate


def create_shortcut(title, arguments=(), directory=None, command=None):
    """Write a launcher for the Hub (no arguments) or a profile; returns the new file's path."""
    argv = list(command if command is not None else application_command()) + list(arguments)
    directory = Path(directory) if directory else desktop_directory()
    directory.mkdir(parents=True, exist_ok=True)
    name = shortcut_name(title)
    if sys.platform == "win32":
        path = _unique(directory / f"{name}.lnk")
        # Values travel as environment variables so no profile name is ever parsed as script.
        powershell(
            "$shell = New-Object -ComObject WScript.Shell; "
            "$link = $shell.CreateShortcut($env:AI_HUB_LINK_PATH); "
            "$link.TargetPath = $env:AI_HUB_LINK_TARGET; "
            "$link.Arguments = $env:AI_HUB_LINK_ARGS; "
            "$link.WorkingDirectory = $env:AI_HUB_LINK_DIR; "
            "$link.Description = $env:AI_HUB_LINK_TITLE; $link.Save()",
            values={"AI_HUB_LINK_PATH": path, "AI_HUB_LINK_TARGET": argv[0],
                    "AI_HUB_LINK_ARGS": subprocess.list2cmdline(argv[1:]),
                    "AI_HUB_LINK_DIR": Path(argv[0]).parent, "AI_HUB_LINK_TITLE": title})
    elif sys.platform == "darwin":
        path = _unique(directory / f"{name}.command")
        path.write_text("#!/bin/sh\nexec " + shlex.join(argv) + "\n", encoding="utf-8")
        path.chmod(0o755)
    else:
        path = _unique(directory / f"{name}.desktop")
        exec_line = " ".join('"' + exec_escape(part) + '"' for part in argv)
        path.write_text("[Desktop Entry]\nType=Application\nVersion=1.0\n"
                        f"Name={desktop_string(' '.join(title.splitlines()))}\nExec={exec_line}\nTerminal=false\nCategories=Utility;\n",
                        encoding="utf-8")
        path.chmod(0o755)
    return path
