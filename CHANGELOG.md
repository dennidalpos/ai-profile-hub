# Changelog

## Unreleased

### Changed
- The profile editor scrolls when the window is too low for all its fields.
- The window has one highlighted action at a time: **Open profile**, or **New profile** while the list is empty. **Remove** moved from the profile details to the end of the **More** menu, which now lists only what the selected profile can do.
- Profile details: the client is shown under the name, the **Managed** badge (present on every profile) is gone, and the compact Details page has its own **Open profile** button.
- The profile form puts the client note under the client field, lines up all fields and keeps **Save profile** next to them. Settings are grouped by spacing.
- Shorter texts in the window, the import notice and the remove confirmation. The import notice still covers every earlier warning.
- Claude Desktop, the ChatGPT desktop app, Antigravity App and Antigravity IDE are no longer marked experimental: the badge, the `· experimental` suffix and the editor note are gone. The Antigravity CLI (`agy`) keeps the marker because Antigravity can reuse a Google sign-in from the operating system's keyring.
- Development dependencies: Nuitka 4.4.4, zstandard 0.26.0, Pygments 2.21.1 and ruff 0.17.8 in CI.
- `scripts/capture_ui.py` captures every variant at the screen's pixel ratio (one process per variant) and uses a new fixture folder per run. The window always opens on the primary screen, and large text keeps the default column widths.
- REFERENCE.md explains how Windows keeps the default-app choice for browser links, why Hub should not run as administrator, where the Codex CLI is looked up and that the Codex desktop logs are shared by all profiles.
- REFERENCE.md says that distributed packages come from the release-candidate workflow, and how to open the Default apps page of the Hub link entries when the Windows search does not find it.
- REFERENCE.md explains that since Claude Code 2.1.347 a Hub Claude profile no longer reads the global `~/.claude/CLAUDE.md`, and how to copy or import it.
- REFERENCE.md explains that the ChatGPT browser extension is shared by all Codex profiles of a Windows user, and what to do if it stops connecting after a profile is removed.

### Added
- Claude Desktop profiles can turn **Developer tools (DevTools)** on or off in the profile editor. Hub writes `allowDevTools` in the profile's `developer_settings.json` before each open, keeping the file's other settings; quit and reopen the app to see the change. Profiles with DevTools on show a **DevTools** badge and a `· DevTools` marker in the list. Separate from the **Developer (third-party inference)** flag, which is unchanged.
- The Hub window shows its version at the right of the status bar. A compiled package shows `VERSION (build N, commit)`: the build number is the git commit count at build time, embedded by `scripts/build.py`, and `-dirty` marks a build made with uncommitted changes. Run from source, Hub shows the plain version.
- Windows: `scripts/installer/build-installer.ps1` builds the package and the installer, keeps only the current installer in `setups/installers/` (older ones are deleted) and prints its SHA-256. The Windows installer name and version carry the build number: `ai-profile-hub-VERSION-buildN-windows-x64-setup.exe`, version `VERSION.N`. macOS and Linux installers are unchanged.
- Claude Desktop profiles can be marked **Developer (third-party inference)** in the profile editor, for a local proxy or another provider. Claude Desktop's third-party inference mode is shared by the whole operating-system user: one instance, one account and one data folder (`%LOCALAPPDATA%\Claude-3p` on Windows), whatever profile folder Hub passes. Hub sets the mode each time it opens a Claude Desktop profile, on for marked profiles and off for the others, and keeps the other settings of the shared file. It does so only while Claude Desktop is closed: if the app is running in the other mode, Hub refuses to open or sign in and asks you to quit it first. Marked profiles show a **Developer** badge and a `· developer` marker in the list. Verified on Windows with Claude Desktop 20.12914.0.0; the macOS and Linux locations of the shared config are not verified yet.
- Windows: when Hub runs as administrator, the window now shows a warning that stays visible: the clients it opens also run as administrator and browser links may not reach it. Close Hub and open it again from the Start menu.
- `setup.cmd` and `setup.sh` also build installers in `setups/installers/`, each with a desktop shortcut: a per-user Inno Setup installer on Windows (Start menu shortcut and uninstaller, no administrator rights), a `.pkg` for `/Applications` on macOS, and on Linux a `tar.gz` with a per-user `install.sh`, a `.deb` for `/opt` and an AppImage (`--install` adds the menu entry and desktop link). A missing installer tool stops the build before compiling; `--no-installer` builds only the package. `python scripts/package_installers.py fetch-appimage-tools` downloads the pinned appimagetool 1.9.1 and runtime 20251108 and checks their SHA-256. The release-candidate workflow keeps the installers with their checksums and provenance.

### Fixed
- Windows: a `codex://` or `chatgpt://` link that Hub hands to the original ChatGPT app, because no profile is running, no longer fails with the Microsoft Store version of the app.
- Import and transfer of `config.toml`: tables whose name holds brackets or an escaped path (for example `[projects."/a/[b]"]`) are no longer dropped or declared twice, nested arrays are read correctly, and numeric settings such as `model_auto_compact_token_limit` are no longer left out as if they were secrets. Text with unusual line separators stays on one line, also in the Codex session index.
- Import and transfer: a settings file with an unexpected `projects` value is reported as a conflict instead of stopping the transfer, and the backup manifest is saved even after an unexpected error.
- Import and transfer keep the permissions of a settings file they change and follow a symbolic link instead of replacing it; a new settings file is readable by its owner only. On Linux the original's folders follow `XDG_CONFIG_HOME`.
- Restoring a transfer leaves a database alone while its newest changes are still in its write-ahead log.
- The Claude Code and Codex programs carried by editor extensions, npm or the desktop app are no longer taken for the desktop app, so they do not block a sign-in or a mode change and are not listed for closing.
- A profile database written by a newer Hub keeps its version number when an older Hub opens it.
- The result of an import or transfer is also shown on the Details page, and the status bar says when it was cancelled or had errors.
- Closing the window asks before it discards unsaved changes in the profile form.
- The release-candidate workflow fetches the whole history, so the build number is the commit count and not 1.
- Windows: Hub also recognizes the second Store identity listed in the code of Claude Desktop (`AnthropicPBC.Claude`), for detection, start and the import and transfer of settings. The current identity comes first when both are installed. Not tried with a real package.
- Windows: **Import settings from original…** and **Transfer settings to original…** find the data of Claude Desktop after the app has moved it to `%LOCALAPPDATA%\Claude-Data`. Until now they used the old folder.
- Windows: Hub opened from the last page of its setup inherited a protection of the setup (RedirectionGuard) and passed it to the clients it opened. Codex could then not read its Chrome plugin and did not reconnect the browser extension. The setup now opens Hub through Explorer, so Hub also starts without administrator rights when the setup runs as administrator. With an earlier setup, close Hub and its clients and open Hub from the Start menu.
- Screen readers: Hub now announces the outcome of each action (profile saved or removed, shortcut created, sessions repaired, transfer cancelled, links sent or not opened, a failed client check, a search without results, a copied path). The clear button of the search field and the scrolling areas have names, Details exposes the whole path, and the note under **Client** describes its field.
- Screen readers read the error of the profile form twice. It is now read once.
- "Profile not saved." stayed in the status bar after you left the profile form.
- The window of **Import settings from original…** and **Transfer settings to original…** cut off part of its warning when the screen was too low for it. It now uses the height of the screen; if that is not enough, the choices and the warning scroll, and **I understand** and the buttons stay visible.
- The note under **Client** in the profile form was cut off when it needed more than one line, also for an instant after you chose another client.
- Windows: a Codex profile could not be removed while the browser ran its ChatGPT extension connector, and Hub only said to close the client. It now asks you to close all browser windows; nothing is deleted until then.
- Windows: removing a Codex profile left read-only files in a hidden `.deleting` folder. They are now deleted with the profile, and earlier leftovers at the next start of Hub.
- The error of a failed removal stayed on screen after a later removal succeeded.
- **Launch requested** stayed in the window after you quit the client from Hub or removed the profile. That profile's entry now disappears; the entries of other profiles stay, with their errors and **Retry failed**.
- Open lists (product and client filters, profile form, **Appearance**) cut off their last entry. They now open below the field and show every entry.
- The accent bar of the current row stayed behind or disappeared when you moved with Ctrl and the arrow keys after clicking a column other than **Profile**.
- Windows: the reminder to choose Hub in Default apps came back at every start on PCs where `chatgpt://` links have no default app. It now ends once `codex` links are assigned to Hub and `chatgpt` links are not assigned to another app.
- Interface: the profile details had the wrong background, the check boxes were almost invisible, errors looked like normal text, and one cell of the selected row was drawn as a grey box. The current row now has an accent bar while the list has keyboard focus. "Antigravity / Gemini" is no longer cut off in a compact window.
- Windows: three cases where a Hub window changed link handlers it should have left alone. After **Restore original link handlers**, another open window registered them again when it took over; they now stay removed until Hub is started again and the window that received the links has closed. A handler registered with `--register-claude-links` or `--register-codex-links` while Hub was open was removed when Hub closed or when a pending **Sign in** ended; it is now kept. A second Hub started from another EXE path changed the registered path although the first window received the links; now only the window that receives them updates it.
- Windows: four rare cases of the same kind. Closing Hub at the moment `--register-claude-links` or `--register-codex-links` ran could remove the entry just registered. A Hub started in the middle of **Restore original link handlers** could register entries that the restore was still removing; it now waits for the restore to finish and then follows the usual rules for a new start. A second restore that failed cancelled an earlier successful one. After a restore, an entry you registered while a **Sign in** was pending received other links only when that sign-in ended, up to five minutes later.
- Windows: when Hub could not read the process list, it took every profile as not running, so a `claude://`, `codex://` or `chatgpt://` link opened the default Claude or Codex window, possibly with the wrong account. Such a link is now not opened anywhere; start the sign-in again.
- Windows: a Codex CLI installed by WinGet was reported as "Client not found", because WinGet keeps the release file name (`codex-x86_64-pc-windows-msvc.exe`) and creates no `codex` command. When no `codex` is found elsewhere, Hub now uses the program in the WinGet package folder.
- Windows: opening a second Hub window removed the link handlers of the first, and when the window that receives `claude://`, `codex://` and `chatgpt://` links closed or crashed, no other open window took over, so links went to the default apps until Hub was restarted. One window now receives the links of each product, and only that window registers or removes its handler. The other windows leave it alone and take over within a few seconds when it closes or crashes.
- Windows: the Hub window froze for one or two seconds whenever a `claude://`, `codex://` or `chatgpt://` link arrived, because it checked there which profiles are running. The check now runs in the background, still with fresh data. If it takes longer than 10 seconds, or Hub closes meanwhile, the link is reported as not delivered and is not opened later.
- Windows: with the Hub window open, a `claude://` link other than the Google sign-in return, such as a connector authorization, still opened the default Claude window instead of the running Hub profile. Hub's link handler now offers every valid Claude link to the open Hub window, as it already did for Codex. If Hub cannot confirm delivery, the link is not opened in the default Claude.
- Windows: links that came back from the browser after a sign-in or a connector authorization (`claude://`, `codex://`, `chatgpt://`) opened the default Claude or Codex window instead of the Hub profile that asked, so the authorization never reached it. Hub only routed the return of its own **Sign in** for five minutes. While the Hub window is open, Hub now registers its link handlers and sends every such link to the Hub desktop profile of that product whose client is running, asks which one when several are running, and removes the handlers it registered when it closes.
- Importing or exporting a Codex `config.toml` treated a line such as `[name]` inside a multi-line string (`"""` or `'''`) as a table header: the string was split, tables could be appended twice and the merge failed. Lines inside multi-line strings are now skipped when the file is split into tables.
- Linux desktop shortcuts and the `install.sh` menu entry escaped `Exec=` arguments for quoting only. The Desktop Entry spec applies the string escapes first, so a path with a backslash or `$` was read differently by the launcher, and a newline in an argument broke the file. Arguments are now escaped for quoting and then as a string, and the shortcut `Name=` escapes a backslash.
- A settings merge that failed while writing left a `.transfer.tmp` file beside the target.
- macOS: Hub did not see a running desktop client of a profile, because `ps` prints `--user-data-dir` without quotes and the data folder (`~/Library/Application Support/AI Profile Hub`) contains spaces. Removing the profile was allowed while its client ran, the **Running** pill stayed off and **Quit this profile's client** found nothing. An unquoted path is now matched across spaces.
- Importing or exporting Claude Code settings copied `customHeadersHelper` (added in Claude Code 2.1.341), a command that adds headers, usually gateway tokens, to model requests. It is now skipped in both directions like `apiKeyHelper`. A profile that already imported it keeps it: remove the key from the profile's `claude-code/settings.json` by hand.
- A release manifest whose `assets` value is not a JSON object raised an internal error instead of being refused as invalid.
- Claude profiles started with an inherited Microsoft Foundry, Bedrock Mantle, Claude Platform on AWS or Claude on Google Cloud switch (`CLAUDE_CODE_USE_FOUNDRY`, `CLAUDE_CODE_USE_MANTLE`, `CLAUDE_CODE_USE_ANTHROPIC_AWS`, `CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD`) used that provider instead of the profile's own sign-in. Hub now refuses the launch as it does for Bedrock and Vertex, and removes the inherited Foundry, Bedrock and AWS keys, `ANTHROPIC_PROFILE` and `CLAUDE_CODE_OAUTH_REFRESH_TOKEN` from the client environment.
- Uninstalling the Windows installer left Hub's Claude and Codex link handlers pointing at the removed EXE. The uninstaller now removes a handler that still starts that installation and keeps one registered by another copy.
- The Linux `install.sh` replaced a file of the user's own at `~/.local/bin/ai-profile-hub`. It now keeps the file and says so.
- Desktop shortcuts on Windows: a profile name with a typographic apostrophe (`’`) could end the PowerShell string and run the rest of the name as a command. Shortcut values are now passed as environment variables.
- Shortcut file names now replace a backslash and drop a trailing dot or space left after truncation to 80 characters.
- Profile folders created by an older Hub granted only SYSTEM, Administrators and Owner Rights. When an elevated process rewrote a file there, Codex failed with "Failed to read config file … os error 5". Hub now adds the user to such a folder when it opens the profile.
- A Codex `config.toml` saved with a byte order mark became invalid TOML when Hub added `cli_auth_credentials_store = "file"`, so Codex refused to start. The mark is now dropped.
- Importing or exporting `config.toml` lost top-level dotted keys (`features.x = true`) and quoted keys when the key before them already existed, and could break on a key-like line inside a multi-line string. Statements are now parsed whole. A dotted key is added only when the target has no table of that name.
- A transfer copy that failed left a `.tmp` file beside the target, also in the original client folders on export.
- `--unregister-claude-links` and `--unregister-codex-links` now print an error and exit 1 when the registry refuses, instead of showing a traceback.
- Windows: `icacls` and `taskkill` are started from System32 by full path, so a program with the same name in the working folder or on `PATH` is never run.
- The theme's drop-down arrow image is cached in Hub's private data folder instead of the shared temp folder, where on Linux another account could create the file first.
- Restoring a transfer backup refuses the whole backup when its manifest names a file outside the profile's folder and the client settings a transfer can write. `ProfileService.restore_transfer` now takes the profile and accepts only backups in Hub's own backups folder.
- Linux AppImage: desktop shortcuts and link handlers created from a running AppImage pointed at its temporary `/tmp/.mount_*` folder and stopped working once it exited. They now start the AppImage file named by `APPIMAGE`.
- Windows: when a sign-in could not be routed because another Hub held the link relay, the Claude or Codex link handler Hub had just registered stayed in place. Hub now removes a handler it created for that sign-in; one that was already registered is kept.

### Changed
- `scripts/smoke_package.py` removes inherited gateway overrides (such as `ANTHROPIC_BASE_URL` and `OPENAI_BASE_URL`) from the package under test and lists the removed variable names in its report.
- The release-candidate workflow no longer installs an unpinned Inno Setup from Chocolatey. A Windows runner without Inno Setup 6 fails the build.
- PySide6 and Shiboken 6.12.1 and Nuitka 4.4.1. The Qt component notices are updated and moved to `docs/licenses/qt-6.12.1/`.

## 0.1.1 - 2026-11-19

### Added
- Signed release manifests: `updates.load_manifest` verifies a detached Ed25519 signature before parsing, and `scripts/sign_manifest.py` creates keys and signatures. Every manifest is refused until a public key is configured.
- Hub renames its data folder to `AIProfileHub` (`AI Profile Hub` on macOS, `ai-profile-hub` on Linux) when the window starts and nothing uses the old folder; Codex session paths are re-pointed. Until then the old folder stays in use, and nothing is lost if the rename is deferred.
- A copy of the profile database (`profiles.sqlite3.vN.bak`) before a schema upgrade.
- **Running** status pill in the profile list and details, refreshed at startup, every 10 seconds while the window is visible and after each launch.
- Desktop shortcuts for Hub and for a single profile (`--launch ID` starts a profile without opening the window).
- **Repair imported sessions** for Codex profiles.
- `profile_switch.__version__` and `profile_switch.updates`: release-manifest parsing and version comparison for future desktop updates on Windows, macOS and Linux. Nothing is downloaded or installed yet; see `docs/updates.md`.
- `release-manifest.json` (version, commit, platform, digest of `SHA256SUMS`) written by `scripts/release_evidence.py` for each release-candidate package.

### Changed
- `ui.py` is split into `ui_widgets.py`, `ui_transfer.py` and `ui_editor.py`; behavior is unchanged. Tool configuration (pytest, ruff, coverage) moves into `pyproject.toml`.
- Codex history import re-points `threads.rollout_path` at the profile's own rollout files, drops rows with no file, merges `session_index.jsonl` by id and discovers database files by pattern (`state_*`, `thread_history_*`, `memories*`, `goals_*`, `queue_*`).
- Original client folders honour `CODEX_HOME`, `CLAUDE_CONFIG_DIR` and `GEMINI_CLI_HOME`; TOML with a byte-order mark is read; a malformed `config.toml` reports a clear error.
- Settings page uses section headings; the New profile form is narrower with the client hint above Advanced settings; Link handlers appear only on Windows.
- Text, controls, rail and rows scale with the system font (the 14 px design size is the minimum).
- Detail rows share one layout, Edit is an outlined button and Copy is underlined with a 24 px target.

### Fixed
- **Restore from backup** keeps any file changed after the transfer and lists it, and refuses a damaged backup before touching files.
- Importing history no longer removes Codex rows when the copy was cancelled or had errors; the report states how many rows were removed.
- Databases are copied through a temporary file, checked and swapped in only if the client has not opened the target meanwhile.
- A leftover environment journal is restored before a new temporary environment is written, so the original values are never lost.
- Closing a desktop client for sign-in no longer matches the terminal client (`claude`, `codex`, `agy`).
- Imported Codex sessions that could not be deleted and appeared in clone profiles.
