"""UI-independent application operations and short-lived client discovery."""

from dataclasses import dataclass
import os
from pathlib import Path
import re
import sys
from threading import Lock
from time import monotonic

from .app import ERRORS
from .catalog import TARGETS
from .launch import (ClientRunningError, ThirdPartyModeError, browser_path, close_desktop_client,
                     ensure_only_desktop_profile, find_binary, open_profile, resolve_workdir)
from .platform_tools import ProfileDirectoryAccessError, process_arguments, profile_process_tree, quit_processes, uses_profile_directory
from .transfer import categories, measure, repair_codex_home, restore, restore_scope, transfer


@dataclass(frozen=True)
class Availability:
    available: bool
    message: str
    path: str = ""
    recovery: str = "Edit the profile paths or refresh detection."


@dataclass(frozen=True)
class OperationResult:
    profile_id: str
    name: str
    succeeded: bool
    message: str
    recovery: str = ""
    processes: tuple = ()


class ProfileService:
    def __init__(self, store):
        self.store = store
        self.cache = {}
        self.cache_lock = Lock()
        self.cache_generation = 0

    def invalidate(self):
        with self.cache_lock:
            self.cache.clear()
            self.cache_generation += 1

    def inspect(self, profile):
        key = (profile.service, profile.mode, profile.executable, profile.workdir)
        with self.cache_lock:
            cached = self.cache.get(key)
            generation = self.cache_generation
        if cached and monotonic() - cached[0] < 30:
            return cached[1]
        target = TARGETS[profile.service][profile.mode]
        try:
            path = browser_path(self.store) if target.kind == "web" else find_binary(profile)
            if target.kind != "web":
                resolve_workdir(profile.workdir)
            result = Availability(True, "Client available", str(path))
        except ERRORS as error:
            result = Availability(False, str(error))
        with self.cache_lock:
            if generation == self.cache_generation:
                self.cache[key] = monotonic(), result
        return result

    def launch(self, profiles, login=False):
        results = []
        for profile in profiles:
            try:
                open_profile(self.store, profile, login)
                message = "Sign-in requested." if login else "Launch requested."
                if login and sys.platform == "win32" and (profile.service, profile.mode) == ("claude", "desktop"):
                    message += (" In this Claude Desktop window, choose Continue with email. "
                                "Open the email link on another device and enter the code in this window. "
                                "Continue with Google can open the default Claude window.")
                elif TARGETS[profile.service][profile.mode].kind == "desktop":
                    message += " Verify the account in the client."
                results.append(OperationResult(profile.id, profile.name, True, message))
            except ProfileDirectoryAccessError as error:
                results.append(OperationResult(profile.id, profile.name, False, str(error),
                                               "Restore your Windows user's access to the existing profile folder, then retry. See Windows profile folder permissions in the README."))
            except ClientRunningError as error:
                results.append(OperationResult(profile.id, profile.name, False, str(error),
                                               "Close the listed processes to continue.", error.processes))
            except ThirdPartyModeError as error:
                results.append(OperationResult(profile.id, profile.name, False, str(error),
                                               "Quit every Claude Desktop window, also from the notification area or the app "
                                               "menu, then try again: Hub switches the mode when it opens the profile."))
            except ERRORS as error:
                self.invalidate()
                results.append(OperationResult(profile.id, profile.name, False, str(error),
                                               "Check the profile paths and client installation, then retry. For desktop sign-in, quit other client instances."))
        return results

    def running_profiles(self, profiles, strict=False):
        """Ids of the profiles whose client is running now.

        A failed probe counts as not running, unless `strict` is set: then its error is raised.
        """
        found = set()
        try:
            arguments = process_arguments()
        except ERRORS:
            if strict:
                raise
            arguments = ""
        for profile in profiles:
            try:
                target = TARGETS[profile.service][profile.mode]
                if target.kind == "cli":
                    # The terminal session of a CLI profile is `<hub> --session <id>`; reading the process list
                    # never touches the profile lock, so it cannot make a session that is starting fail.
                    if re.search(rf"(?:^|\s)--session[=\s]+{profile.id}(?:\s|$)", arguments, re.MULTILINE):
                        found.add(profile.id)
                elif uses_profile_directory(arguments, self.store.directory(profile)):
                    found.add(profile.id)
            except ERRORS:
                if strict:
                    raise
        return found

    def close_client(self, profile):
        """Force close the running desktop client of this profile's product."""
        return close_desktop_client(profile, find_binary(profile))

    def quit_profile(self, profile, wait=8):
        """Ask only this profile's client to quit (no force kill); return the pids that refused."""
        if TARGETS[profile.service][profile.mode].kind != "desktop":
            raise ValueError("Only desktop profiles can be quit from Hub. Close the terminal or browser window instead.")
        folder = self.store.directory(profile)
        pids = profile_process_tree(folder)
        return quit_processes(pids, lambda wanted: [pid for pid in profile_process_tree(folder) if pid in wanted], wait)

    def transfer_categories(self, profile, direction):
        return [c for c in categories(profile, self.store.directory(profile)) if c.exists(direction)]

    def selected_categories(self, profile, keys, direction):
        return [c for c in self.transfer_categories(profile, direction) if c.key in keys]

    def transfer_plan(self, profile, keys, direction, progress=None, cancel=None):
        """Measure what a transfer would copy and whether the destination disk has room for it."""
        return measure(self.selected_categories(profile, keys, direction), direction,
                       self.store.root / "diagnostics" / "backups", progress, cancel)

    def transfer(self, profile, keys, direction, progress=None, cancel=None):
        """Copy the chosen categories between the original client configuration and this profile."""
        if TARGETS[profile.service][profile.mode].kind == "desktop":
            # Both directions write client databases, so the user is asked to close the client first.
            ensure_only_desktop_profile(profile, find_binary(profile))
        selected = self.selected_categories(profile, keys, direction)
        with self.store.lock(profile):
            return transfer(selected, direction, self.store.root / "diagnostics" / "backups", progress, cancel)

    def repair_sessions(self, profile):
        """Re-point imported Codex threads at this profile's rollout files and drop ghost rows."""
        if profile.service != "chatgpt":
            raise ValueError("Only Codex profiles hold sessions that need repair.")
        with self.store.lock(profile):
            return repair_codex_home(self.store.directory(profile) / "codex", self.store.root / "diagnostics" / "backups")

    def restore_transfer(self, profile, backup):
        """Undo a transfer or a session repair of this profile from one of Hub's own backups."""
        backup = Path(backup)
        root = self.store.root / "diagnostics" / "backups"
        if os.path.normcase(os.path.abspath(backup.parent)) != os.path.normcase(os.path.abspath(root)):
            raise ValueError("Choose a backup that Hub made in its own backups folder.")
        with self.store.lock(profile):
            return restore(backup, restore_scope(profile, self.store.directory(profile)))
