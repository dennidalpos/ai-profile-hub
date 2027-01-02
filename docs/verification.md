# Unified desktop verification

## Windows download compatibility

On 2026-11-28, Windows build 26300.10075 timed out when the Appx PowerShell query read `InstallLocation` for either desktop client. Hub now queries the full package identity with a 30-second timeout and obtains the path through the Windows package API. The revised `find_binary` resolved Codex 26.1120.6357.0 and Claude Desktop 6.28899.6.0 in under one second each. Antigravity App 2.36.0.0 resolved, but Windows returned error 740 from Hub and from a direct launch after removing the machine-wide `RUNASADMIN` entry for that executable. Desktop data isolation and sign-in remain unverified on these versions. The source suite passed 232 tests and 14 subtests with both the native Windows and offscreen Qt backends, with 3 skips on each. [Windows package path API](https://learn.microsoft.com/en-us/windows/win32/api/appmodel/nf-appmodel-getpackagepathbyfullname)

The [system requirements](../REFERENCE.md#system-requirements) describe the bundled runtime baseline and the operating systems tested with Hub. The Windows sign-in check queries `Win32_Process` in the current Windows session and uses the executable name even when Windows does not expose the command line. The check does not depend on a particular Chrome profile, installation path, or user name. Windows and the provider handle the browser return. [Microsoft Win32_Process documentation](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-process) · [Windows URI activation](https://learn.microsoft.com/en-us/windows/apps/develop/launch/launch-default-app)

On 2026-11-15, the rebuilt x64 EXE passed the single-file help, GUI startup and synthetic CLI smoke checks on Windows 11 Pro 26H2 (build 26300.9974). The test copied only the executable to an empty folder, used a system-only `PATH` and cleared Python and Qt environment overrides. The source suite passed 71 tests and 14 subtests. Process detection identified a running Claude Desktop 5.11492.5.0 without an administrator token. Clean-machine testing and the live browser return with Google remain pending.

On 2026-11-26 the Qt security posture of the current build was reviewed from the public advisories (search summaries, not yet read on qt.io): the build bundles PySide6 6.12.0 and Shiboken 6.12.0 with the Core, Gui, Network and Widgets modules (`scripts/pysidedeploy.spec`; PySide6 6.12.0 is the newest wheel on PyPI). Hub uses only `QLocalServer` and `QLocalSocket` from QtNetwork, and no QXml, QDom, QWebSocket, QHttpServer or `QNetworkAccessManager` code, so the advisories reported for 6.12.0 (QXmlSimpleReader, WebSocket handshake, QHttpServer, HTTP response handling) concern components Hub does not call. Advisories listed as fixed in Qt 6.12.1 cannot be closed until wheels 6.12.1 exist. Still open: read each advisory on qt.io, confirm exposure through the shipped QtNetwork module, and rebuild on 6.12.1 when published.

On 2026-11-26 the third-party inventory was re-checked against the installed build tools: Nuitka 4.4 (`AGPL-3.0` with the runtime exception files `LICENSE.txt`, `LICENSE-RUNTIME.txt` and `NOTICE.txt`, unchanged in substance from 4.3.5), PySide6 and Shiboken 6.12.0, ordered-set 4.1.0 and zstandard 0.25.0. `THIRD_PARTY_NOTICES.md` and `scripts/pysidedeploy.spec` still named Nuitka 4.3.5 and now name 4.4. The legal review of the Nuitka runtime exception, the LGPLv3 relinking route, the Visual C++ redistribution terms and the macOS and Linux inventories remain open for the owner.

On 2026-12-07 the source moved to PySide6 and Shiboken 6.12.1 and Nuitka 4.4.1 (Dependabot). The Qt component inventory was updated and moved to `docs/licenses/qt-6.12.1/`. The installed Windows wheels report libjpeg-turbo 3.2.0, libpng 1.6.59, PCRE2 10.49 and Qt 6.12.1. Between the Qt `v6.12.0` and `v6.12.1` tags, Qt updated FreeType (2.15.0), HarfBuzz (15.1.0), libpng, PCRE2, MD4C (0.6.0) and TinyCBOR (7.1). Their license identifiers are unchanged, and every license text matches the `v6.12.1` sources. The only changed text was the MD4C copyright year, which was updated. qtimageformats and qtsvg changed only build files. The Nuitka 4.4.1 `LICENSE.txt`, `LICENSE-RUNTIME.txt` and `NOTICE.txt` match the 4.4 tag. The EXE has not been rebuilt on these versions, and the Qt 6.12.1 advisory fixes have not been confirmed in a package.

On 2026-12-07 the temporary HKCU environment used to start packaged Codex was re-checked on the real registry with a synthetic variable. `temporary_user_environment` wrote the value and its journal. The process was killed during the hold, and the value and the journal stayed. `restore_user_environment`, which the Hub window calls at start (`app.py`), removed the value and the journal. The owner accepted in writing the residual exposure: for about five seconds after each packaged Codex launch, other programs started by the user inherit `CODEX_HOME`, `CODEX_SQLITE_HOME` and `CODEX_ELECTRON_USER_DATA_PATH`. A leftover after a crash stays until the next Hub window start. Terminal and link starts do not run the cleanup, but the next packaged Codex launch restores the journal first. Whether each Codex Desktop version still needs the hand-off is re-checked with #21.

On 2026-12-07, after a Windows restart, Antigravity App 2.38.0.0 (per user, signature valid, manifest `asInvoker`) started without error 740. No `AppCompatFlags\Layers` entry for it exists in HKCU or HKLM (64-bit and WOW6432Node views), and it has no Image File Execution Options key. A direct `CreateProcess` with `--user-data-dir` on a synthetic folder started four processes. Hub's `open_profile` for a synthetic Antigravity profile in a temporary store resolved the executable with `find_binary` and started seven processes, all on the profile's own `--user-data-dir`. All instances were closed without signing in. The earlier error 740 on 2.36.0.0 stopped after the restart that followed the removal of the machine-wide `RUNASADMIN` value. Sign-in and data persistence remain part of #21.

On 2026-12-07 the Windows EXE was rebuilt with `scripts/build.py` on Python 3.13.17, PySide6 and Shiboken 6.12.1 and Nuitka 4.4.1. The compilation report names the 6.12.1 wheels and Nuitka 4.4.1, and the package carries `licenses/qt-6.12.1`. The build printed only the known `dumpbin` and missing `qpdf.dll` warnings (the PDF plugin is excluded). `scripts/smoke_package.py` passed (evidence `dist/package-smoke/8393dff4693541dd8500ec63fd3f9998/`) once the inherited `ANTHROPIC_BASE_URL` of the agent shell was removed. With that variable set, the bundled CLI step correctly refused to isolate the profile. The EXE in `setups/ai-profile-hub` is 24,565,760 bytes, SHA-256 `B695F1F9D1653E27C7EEBDD2768D1C76148BA7C47EE171317D6810241C109B7B`. The installed copy under LocalAppData was not replaced.

On 2026-12-07 `scripts/smoke_package.py` was changed to remove inherited gateway overrides (the `GATEWAY_OVERRIDES` names Hub refuses at launch) from the child environment, alongside the Python and Qt overrides, and to record the removed names in `removed_variables`. Run from a shell with `ANTHROPIC_BASE_URL` and `OPENAI_BASE_URL` set against the EXE in `setups/ai-profile-hub` (SHA-256 `662F87A08DD48FF22D171BA2F5E05D90E38243353B15180E319E5963E2A58EAF`, built from `075935f`), all three checks exited 0, the profile directory was verified and the report listed `ANTHROPIC_BASE_URL`, `OPENAI_BASE_URL` and `QML2_IMPORT_PATH`.

The Qt advisories fixed in 6.12.1 were read on 2026-12-07 from the [Qt wiki list of known vulnerabilities](https://wiki.qt.io/List_of_known_vulnerabilities_in_Qt_products), last edited 2026-11-11. The official qt.io advisory index returned 404, so these entries were not cross-checked there. Affecting 6.12.0: CVE-2026-110944 (QHttpServer), CVE-2026-114366 (QWebSocket), CVE-2026-111487 (Qt3D assimp plugin), CVE-2026-100140 (Qt5Compat XML parser) and CVE-2026-105924 (QCborValue to JSON in QtCore). CVE-2026-116337 (QtNetwork HTTP response handling) is listed as fixed in 6.12.1, with an ambiguous affected range. Hub ships only Core, Gui, Network and Widgets with the platforms and styles plugins (`scripts/pysidedeploy.spec`). From QtNetwork it uses only `QLocalServer` and `QLocalSocket`, and it has no QCbor, QJson, `QNetworkAccessManager`, QWebSocket, QHttpServer, Qt3D or Qt5Compat code, so none of these entries reaches Hub's code paths. The 6.12.1 build includes the fixes regardless. The wiki lists no advisory for the bundled libpng, FreeType, HarfBuzz, PCRE2, libtiff, libwebp, libjpeg-turbo or MD4C in this window. Native macOS and Linux packages were not rebuilt here.

On 2026-12-07 the installed EXE (0.1.1 on Qt 6.12.1) was operated through computer use on Windows 11 26300. In Settings, **Restore original link handlers** showed "Hub entries removed. In Default apps, confirm CLAUDE, CODEX and CHATGPT point to the original apps." and started Windows Settings. The registry read back afterwards had no Hub ProgId under `HKCU\Software\Classes` and no Hub value in `RegisteredApplications`. `claude` resolves to the Claude Store package 18.35363.2.0 and `codex` to the URL association of the `OpenAI.Codex` 26.1201.5006.0 package. `chatgpt` has no handler on this machine, and none of the three has a `UserChoice` override.

In the same window a synthetic Antigravity App profile was created, opened and shown as **Running**, and **Sign in** was pressed while it ran. The **Client already running** dialog listed `Antigravity.exe` with PIDs 29796 and 29092 (the profile's Electron main process and its `agy-node.cmd` helper, both under the profile's session folder). It asked "Force close these processes and try again?" with **Cancel** as the default button. Nothing was closed before **Yes**. After **Yes** both PIDs were gone, and Hub relaunched the client on the profile's own `--user-data-dir` with "Sign-in requested". The client was closed without signing in, and **Remove** deleted the profile and its session folder. The Antigravity welcome screen of the fresh profile addressed the user by first name, which probably comes from the Windows account; confirm with #21. Not covered: imported Codex chats and memories after a restart, and the database-in-use message.

On 2026-12-07 the installed provider versions were unchanged from the earlier check that day: Claude Store 18.35363.2.0, Codex Store 26.1201.5006.0 (with the new `OpenAI.CodexPrimaryRuntime` 26.1123.915.0 package), Antigravity App 2.38.0.0, codex-cli 0.172.0, Claude CLI 2.1.311 first of 5 `claude` entries on `PATH`, gemini 0.68.0, qwen 0.28.3; `agy` is not installed. Their release notes were read for the surfaces Hub depends on. Claude Desktop 5.1231.0 and 7.37095.0 move the default Windows data folder to `%LOCALAPPDATA%\Claude-Data` and then `%LOCALAPPDATA%\Claude-3p`, but not for the Microsoft Store build, and Hub always passes its own `--user-data-dir`; 18.19841.1 starts local MCP servers in a fixed folder (System32 for MSIX installs) and notes that Windows hides the tray icon again after each update. Hub's `find_binary` resolved `WindowsApps\Claude_18.35363.2.0_x64__pzs8sxrjxfjjc\app\Claude.exe`, and `open_profile` for a synthetic Claude Desktop profile in a temporary store started seven processes, all on the profile's `--user-data-dir`, which received 314 entries; the owner's running Claude instances were not touched, and the synthetic processes were ended without signing in. The OpenAI changelog lists codex-cli 0.173.0 (OAuth endpoints discovered from a config server) and 0.174.0 (`--cloud`, `--env`); no entry names Codex app 26.1201, and no entry mentions `CODEX_HOME`, `CODEX_SQLITE_HOME`, `CODEX_ELECTRON_USER_DATA_PATH` or the data layout. Antigravity 2.29.0 to 2.38.0 add `antigravity://` links for plugins and skills (Hub registers no Antigravity handler), skills discovered in `~/.agents/skills` (2.36.0) and `admin_settings.json` (2.33.0); Hub points `HOME` and `USERPROFILE` at the profile's `google-home`, so those home-relative paths stay per profile. No change requires a Hub update. Real sign-in, persistence, the Codex HKCU hand-off and the Antigravity greeting remain open in task #21.

On 2026-12-08 the installed provider versions matched the 2026-12-07 check: Claude Store 18.35363.2.0, Codex Store 26.1201.5006.0 (with `OpenAI.CodexPrimaryRuntime` 26.1123.915.0), Antigravity App 2.38.0.0, codex-cli 0.172.0, gemini 0.68.0 and qwen 0.28.3. `agy`, Antigravity IDE and the Copilot CLI are not installed. The only VS Code entry is a `copilot` shim that asks the user to install the CLI. Runtimes: Python 3.13.17 and Node v26.14.0. `claude` resolves from four `PATH` entries: `~/.local/bin` 2.1.311, which is the first hit and the one Hub's `find_binary` picks, npm 2.1.319, and WinGet Links, now 2.1.334. The fourth entry is npm's extensionless shell shim. Only the WinGet copy changed. `find_binary` resolved the Claude and Codex Store packages, the npm `codex.cmd` and `gemini.cmd`, and `Antigravity.exe`, and reported Client not found for the uninstalled `agy` and Antigravity IDE. The Claude Code changelog from 2.1.312 to 2.1.334 was read in full. Versions 2.1.313, 2.1.315, 2.1.320 and 2.1.324 are not listed. No entry changes how `CLAUDE_CONFIG_DIR` is used, the Windows install layout, the `projects` or `history.jsonl` layout, or the credential and gateway variables that Hub strips or refuses. 2.1.327 and 2.1.334 fix commands that ignored `CLAUDE_CONFIG_DIR`. 2.1.319 warns on stderr when one config folder holds two config files. 2.1.318 adds `loginExpiresAt` to `claude auth status`, which Hub does not read. With the credential and gateway variables removed and `CLAUDE_CONFIG_DIR` pointed at an empty folder, both 2.1.311 and 2.1.334 reported `"loggedIn": false` from `claude auth status` and wrote `.claude.json` only into that folder. No Hub link handler is registered. No change requires a Hub update.

On 2026-12-13 the installed provider versions had changed since 2026-12-08. Claude Desktop is no longer a Store package: it is the per-user install in `%LOCALAPPDATA%\AnthropicClaude`, `Claude.exe` 19.9903.1 (folders `app-18.35363.2`, `app-19.9903.0`, `app-19.9903.1`), and the `claude` link handler in `HKCU` starts `app-19.9903.1\Claude.exe -- "%1"`. Codex Store 26.1209.5187.0 (with `OpenAI.CodexPrimaryRuntime` 26.1209.1414.0), Antigravity App 2.39.0.0, Antigravity IDE 2.10.0 (newly installed), Claude CLI 2.1.341 from WinGet (now the only `claude` on `PATH`) and `agy` 1.5.27 from WinGet (newly installed). `codex`, `gemini`, `qwen` and Node are no longer on `PATH`; `copilot` is still only the VS Code shim. Hub's `find_binary` resolves Claude Desktop to `AnthropicClaude\Claude.exe`, Codex to the Store package's `ChatGPT.exe`, both Antigravity apps, `claude` and `agy` from their WinGet folders; Codex CLI and Gemini CLI profiles report "Client not found". No Hub link handler is registered. The Claude Code changelog 2.1.312–2.1.341 adds the `customHeadersHelper` setting (a command that adds headers to model requests for gateways), which a settings import would copy like the already skipped `apiKeyHelper`; this is tracked separately. The Codex changelog to 26.1209 and the Claude changelog name no change to `CODEX_*`, `--user-data-dir`, the link handlers or the package layout. Not verified: that a Hub-launched Claude Desktop from the new install, or Codex 26.1209, still honors its separate data directory (no client was started), and the Antigravity release notes.

On 2026-12-15 the installed provider versions had changed since 2026-12-13: Claude Desktop per-user install `app-19.28495.1` (folders `app-19.9903.0`, `app-19.9903.1` remain), with the `claude` link handler in `HKCU` now starting `app-19.28495.1\Claude.exe -- "%1"`; Codex Store 26.1212.2500.0 (`OpenAI.CodexPrimaryRuntime` unchanged at 26.1209.1414.0); Antigravity App 2.40.0.0; `agy` 1.5.29. Unchanged: Antigravity IDE 2.10.0, Claude CLI 2.1.341 from WinGet (the only `claude` on `PATH`). Node v26.15.0 is back on `PATH`; `codex`, `gemini` and `qwen` are not installed and `copilot` is still only the VS Code shim. Hub's `find_binary` resolved Claude Desktop to `AnthropicClaude\Claude.exe`, Codex to `OpenAI.Codex_26.1212.2500.0_x64__2p2nqsd0c76g0\app\ChatGPT.exe`, both Antigravity apps and `claude` and `agy` from their WinGet folders; Codex CLI and Gemini CLI profiles report "Client not found". No Hub link handler is registered. Not checked: the release notes of the changed clients (no network was used), and that a Hub-launched Claude Desktop 19.28495.1, Codex 26.1212 or Antigravity 2.40 still honors its separate data directory (no client was started).

On 2026-12-16 each changed desktop client was started from Hub's own `open_profile` with a synthetic profile in a temporary store, without signing in, from an environment without `ANTHROPIC_BASE_URL` (Hub refused the launch while it was inherited, as designed). Claude Desktop 19.28495.1 through the `AnthropicClaude\Claude.exe` stub: 9 processes on the profile's `--user-data-dir`, 1,044 entries in `claude-desktop`, Running detected, **Quit** closed it without force. Codex Store 26.1212.2500.0: 19 processes (`ChatGPT.exe`, `codex.exe`, `git.exe`), 409 entries in `codex` and 2,010 in `desktop`, nothing written to `~/.codex` or `%APPDATA%\Codex`, no `CODEX_*` value or journal left in `HKCU\Environment`; Codex still writes its desktop logs to `%LOCALAPPDATA%\Codex\Logs`. Antigravity App 2.40.0.0: 147 entries in `desktop` and 1,460 in `google-home`; one helper ignored the quit request and was force closed by the check. Antigravity IDE 2.10.0: 156 entries in `desktop`, its `extensions` folder and `google-home`. Neither Antigravity client wrote to `~/.gemini` or `%APPDATA%\Antigravity`. The owner's running Claude Desktop profile was not touched.

The same day, both new Claude Desktop profiles opened the Google sign-in in Chrome at their first start, and Chrome, which already had a session, sent the `claude://login/google-auth` return through the system `claude` handler to a new default Claude Desktop instance without `--user-data-dir`. The return never reached the Hub profile. Hub now routes such links to the running profile while its window is open (see REFERENCE.md). With a synthetic Claude Desktop profile running, a `claude://claude.ai/new` link sent to Hub's relay was answered `routed` and handed to that profile's instance, which kept its processes. Not verified: delivery through Windows Default apps (the owner must assign the link types) and a real Google or connector authorization arriving in the profile (no account was signed in).

Release notes read on 2026-12-16: [Claude changelog](https://claude.com/changelog) (page 1, 10–15 December; it lists features, not build numbers such as 19.28495), the [Codex changelog](https://learn.chatgpt.com/docs/changelog) (26.1209 found; 26.1210–26.1212 not found in the part read) and the [Antigravity changelog](https://antigravity.google/changelog) (App 2.39.0, 2.40.0, 2.40.1; IDE 2.10.0 from a summary only). No visible entry changes deep links, sign-in returns, connector authorization, data folders, environment variables, the install layout or single-instance behavior; the expanded fix lists were not read.

On 2026-12-07 a real packaged Codex profile (Codex Store 26.1201.5006.0) opened from Hub stopped with "Failed to read config file …\codex\config.toml: Accesso negato (os error 5)". The profile folder dated from 2026-11-15 and still had the ACL of an older Hub: SYSTEM, Administrators and Owner Rights, with no entry for the user. At 14:15 that day an elevated process had rewritten `config.toml` (with a timestamped `.bak`), so its owner became `BUILTIN\Administrators`. Owner Rights then granted nothing to the non-elevated Codex. The three newer profile folders already granted the user SID. The folder was repaired by adding the user SID as an inheritable full-control entry to the profile folder and to its `codex` and `desktop` folders, which kept their own legacy ACL, and `config.toml` then inherited it. `private_directory` now reads the DACL of an existing folder once per run and adds that entry when it is missing (Windows test `test_windows_private_directory_repairs_a_folder_from_an_older_hub`). The process that wrote the file elevated was not identified. On the same day, with the packaged Hub rebuilt from commit 075935f installed per user, the owner confirmed that the same Codex profile opens normally from Hub.

On 2026-11-26 the Restore original link handlers action was checked at registry level on Windows 11 from source: after registering both Hub handlers, the same calls the button makes removed `AI Profile Hub Claude Links`, `AI Profile Hub Codex Links` and their `AIProfileHub.*` classes from HKCU, leaving the original apps' entries untouched. The click in the packaged EXE window, the Default apps page and the resolution of CLAUDE, CODEX and CHATGPT to the original apps were not verified (computer use could not attach to the EXE).

On 2026-11-26 the screens were also captured in Light, at 900 px width (Details page) and with a 150% system font. Focused fields no longer shift content (border grows with padding compensation), the Sign in button gained a tooltip and an accessible name saying it opens the client, and the keyboard order on Profiles, the editor and Settings follows the visual order. At 150% text the inspector now moves to the Details page below a scaled 1060 px width, so the Status column is no longer clipped at 1360 px. Suite: 229 passed, 3 skipped. Docs screenshots were regenerated; macOS and Linux were not checked.

On 2026-11-26 the installed Store packages were Claude Desktop 6.28899.6.0, Codex 26.1120.6357.0 and Antigravity 2.35.2.0; the CLIs were `claude` 2.1.311, `codex` 0.172.0, `gemini` 0.68.0 and `qwen` 0.28.3 (`agy` and the Copilot CLI were not installed). Source-level checks of the surfaces Hub depends on (binary resolution through `find_binary`, `--user-data-dir`, the `CODEX_*` variables) pass on these versions. Real sign-in, the Codex HKCU environment hand-off, Quit flows and the Google return were not re-run, so desktop qualification still applies to the versions in the paragraphs above. `claude` resolves from several `PATH` locations (`~/.local/bin`, WinGet Links, npm). A later check the same day found the Store package OpenAI.CodexPrimaryRuntime 26.1123.915.0 (a bundled plugin runtime, no executable Hub launches), Antigravity no longer installed, and the npm `claude` at 2.1.319 while the first `PATH` hit is 2.1.311. The source suite passed 229 tests (3 skipped) and 14 subtests; no Hub-relevant change was identified, but the desktop clients were not launched.

On the same Windows release, paired synthetic Hub profiles opened two simultaneous windows for Codex desktop (Store package 26.1111.2228.0) and two for Claude Desktop (Store package 5.11492.5.0). All four dedicated desktop directories contained app data. The Codex launcher supplied a separate `CODEX_ELECTRON_USER_DATA_PATH` and `CODEX_HOME` to each instance. The Antigravity App 2.32.1 launch was blocked by Windows error 740 because the local installation has a machine-wide `RUNASADMIN` compatibility setting. Account isolation, browser return, and settings persistence after restart still require real sign-in tests.

The Windows profile permission regression test reads the ACL of a new synthetic session folder and verifies that the current user's SID has inheritable access. The documented repair command also passed on a synthetic folder with an existing settings file, whose contents were preserved. Repairing an existing folder created under elevation requires an administrator session under the same Windows account. [Windows profile folder permissions](../REFERENCE.md#windows-profile-folder-permissions)

A user reported that Chrome showed the external-app prompt after Google sign-in, and that the Claude Desktop profile opened by Hub remained signed out after the prompt. The installed Claude 5.11492.5.0 package registers the `claude` protocol with Windows at the application level. The Hub sign-in result directs Windows users to the provider's email code flow in the original Claude Desktop window. Verify that flow with test accounts before qualifying desktop sign-in. [Claude sign-in help](https://support.claude.com/en/articles/13189465-log-in-to-your-claude-account)

The packaged Windows link handler forwarded a synthetic Google return to the selected profile of two running Claude Desktop 5.11492.5.0 instances. Only that profile logged receipt, and Claude rejected the synthetic code as expected. The named-pipe tests cover a competing relay, expiration, closing Hub, and one-time delivery. The handler registration and real Google sign-in still need a user acceptance test. [Setup instructions](../REFERENCE.md#google-sign-in-for-claude-desktop-on-windows)

During user testing, Windows identified Hub as the selected handler, while the managed Claude session directory rejected access from a standard Windows token. The revised relay dispatches Claude from the already-running Hub process. A synthetic return reached only the selected Claude window with separate Hub and browser data roots. The browser-side helper did not open a profile database, and the diagnostic log contained event names without callback data.

The portable registration tests cover an existing handler with a moved EXE, a current path, an unregistered profile, and a source checkout. A packaged Windows 11 startup from a different folder also updated the real registered command, and the Windows association API continued to report Hub as the selected handler. Selecting the handler in Windows is a separate, one-time user action.

For clean-machine verification, copy only the x64 EXE to a fresh Windows environment without Python or Qt installed. Test Windows 10 at the stated minimum and a supported Windows 11 x64 version. Record the edition, version, build, architecture and exact executable tested. On each system, run `ai-profile-hub.exe --smoke-test` from PowerShell in a fresh Windows user profile and open the app normally. Confirm a synthetic profile can be saved and reopened. Test ARM64 separately before claiming support there.

On 2026-12-08 the Windows 11 leg of this check passed in Windows Sandbox, with networking and the virtual GPU turned off. The guest reported Windows 11 24H2, build 26100.10075, on AMD64, and `where python` found no Python. The tested EXE was rebuilt from `099020c` with `scripts/build.py` (Hub 0.1.1, 24,571,392 bytes, SHA-256 `65A10D011E80B9CC9307A5D212357C091CB839D6A9D1959B41AA5841AA856BCD`). Before the sandbox run, `scripts/smoke_package.py` passed on it on the host. In the guest, only the executable was copied to an empty `C:\empty` folder and run with `PATH` set to System32 alone. `--help` and `--smoke-test` exited 0. `--session` for a synthetic CLI profile, whose stand-in client records `CLAUDE_CONFIG_DIR`, exited 0 on the first run and again when the profile was reopened. Both runs received the profile's own `claude-code` folder under the Hub data root. The sandbox runs the host's Windows build, so Windows 10 1809 still needs a separate virtual machine. ARM64 was not tested. The same EXE replaced the per-user installation under `%LOCALAPPDATA%\Programs\AI Profile Hub`.

Later on 2026-12-08 the check was repeated with the EXE rebuilt from `28fa4fa`, which bounds transfer restores to the profile (24,578,560 bytes, SHA-256 `12098DC07D6CFC81005D90C3DC40AEEFC2480A1112A7669FE698161EDA2B7423`). `scripts/smoke_package.py` passed on the host, and the CI run for that commit passed on all seven jobs. In the same Windows Sandbox guest, Windows 11 24H2 build 26100.10075 on AMD64 with no Python, the kit was regenerated with a new synthetic profile. `--help`, `--smoke-test` and both `--session` runs exited 0 from an empty folder with a System32-only `PATH`, and both sessions received the profile's own `claude-code` folder. This EXE also replaced the per-user installation.

For Claude Desktop, record the installed client and browser versions. With default Claude Desktop running, confirm that Hub's **Sign in** asks you to quit it. After quitting from the notification area, start **Sign in** from Hub and verify the Google browser return with a test account. If it opens the default Claude window, verify the email code flow in the Hub-launched window. Reopen the same profile and verify the retained account. Record the result separately from standalone startup.

## Compact profiles screen and transfer confirmation on 2026-11-15

The profiles screen was made more compact on top of `43ba99c`: buttons with roles (primary, outlined, flat, danger), semantic badge colors, shortened paths with Copy, a More menu for refresh and settings transfer, and 34-pixel rows. Import and export now measure files per category, check free disk space, ask for confirmation and show a progress bar with Cancel. The source suite passed 92 tests (1 skipped) and 14 subtests on Windows 11 with Python 3.13.17, PySide6 6.12.0 and Nuitka 4.3.5. The six screenshots in `docs/screenshots/` were recaptured with `scripts/capture_ui.py`; the four older screenshots of the previous layout were removed. A read-only measurement of the real Claude Code, Codex and Gemini folders matched the file counts of a full import into a temporary folder, and a round-trip export left every configuration file unchanged. Windows 10, Windows on ARM, macOS and Linux were not retested.

## Removal of the Duo session import on 2026-11-15

The Claude Desktop Duo import (notice, Settings section, import editor, `import_duo` and whole-session copy) was removed; the schema upgrade still drops the obsolete `legacy_duo` column. On Windows 11 with Python 3.13.17, PySide6 6.12.0 and Nuitka 4.3.5 the source suite passed 78 tests (1 skipped) and 14 subtests, `setup.cmd` built the single-file EXE and `scripts/smoke_package.py` passed. The Profiles, Settings and new-profile screens were captured with `scripts/capture_ui.py` and contain no Duo text. Windows 10, Windows on ARM, macOS and Linux were not retested.

## Qt 6.12.0 and Nuitka 4.3.5 on 2026-11-15

Commit `ba886b7` moved the source to PySide6 6.12.0 (Essentials, Addons and Shiboken, without the `PySide6` meta package, which 6.12 extends with unused PDF and WebEngine wheels) and Nuitka 4.3.5. On Windows 11 with Python 3.13.17 the source suite passed 72 tests and 14 subtests, `setup.cmd` built the single-file EXE and `scripts/smoke_package.py` passed. The GitHub workflow run for `ba886b7` passed all seven jobs (lint and dependency audit, plus the tests on Windows, macOS and Ubuntu with Python 3.11 and 3.13, and the native package smoke on 3.13). The package contains the same Qt modules and plugins as the 6.10.1 build.

The Qt 6.12.0 component notice review followed on the same day (inventory under `docs/licenses/qt-6.12.0/`). It observed libjpeg-turbo 3.2.0, libpng 1.6.58 and PCRE2 10.48 in the binaries; FreeType, HarfBuzz, libtiff, libwebp and the smaller components follow the Qt source attribution only. A legal review of Nuitka 4's AGPLv3 license with its Runtime Library Exception, the unresolved component versions and the LGPLv3 route are still open. See [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). Do not distribute a standalone package before they are closed. The system requirements in the README follow the Qt 6.12 supported-platforms page (macOS 14.4 or later; Windows 10 1809 or later, the last Qt release to support Windows 10); they were not retested on those systems. The records below describe earlier builds and keep their original versions.

## Stable Windows distribution on 2026-11-15

The stable distribution build passed with Python 3.13.17, PySide6 6.10.1 and Nuitka 2.8.9. `setup.cmd` produced `dist/ai-profile-hub/ai-profile-hub.exe`, with compilation files under `deployment/native/`. The package smoke passed help, GUI startup and a synthetic CLI session from a separate working directory with a system-only PATH and Python/Qt overrides removed. The suite passed 71 tests and 14 subtests, including repeated output replacement, obsolete-file removal, historical-evidence preservation and preservation of the previous distribution after compilation failure. These checks do not substitute for qualification on a clean target machine or interactive macOS/Linux testing.

## Windows verification at `97adcd4`

On 2026-11-15, a clean Windows clone at `97adcd4` passed the setup and verification commands below with Python 3.13.17, PySide6 6.10.1 and Nuitka 2.8.9.

| Command | Result |
| --- | --- |
| `py -3 -m venv .venv` and `python -m pip install -r requirements.txt` using the virtual environment | Environment created and runtime dependencies installed. |
| `run.cmd --smoke-test` | GUI opened and closed successfully and created a fresh SQLite database in a synthetic data directory. |
| `python -m pip install -r requirements-dev.txt` | Development dependencies installed. |
| `python -m pytest -q --junitxml=dist/evidence/tests.xml` | `49 passed, 14 subtests passed in 16.82s` |
| `python scripts/capture_ui.py` | Produced five PNGs and `capture.json` from the Windows Qt app with synthetic profiles. |
| `setup.cmd` | Built standalone package `20261115T115514Z-38d5a9`. |
| `python scripts/smoke_package.py` | `Native package smoke passed.` Help, GUI startup and the synthetic bundled CLI session all exited successfully. |

## Earlier Windows checks

On 2026-11-14, a clean checkout at `231554f` passed the README setup and build steps with Python 3.13.17, PySide6 6.10.1 and Nuitka 2.8.9. Source startup used `run.cmd --smoke-test` with a synthetic data directory. The test suite reported `36 passed in 9.44s`. The native build, package smoke test and capture command succeeded. The capture produced 11 PNGs at a device pixel ratio of 1.5.

- The subsequent working tree with the Google authentication and pytest changes reported `43 passed, 14 subtests passed in 8.82s` with pytest 9.0.3. The new tests cover gateway refusal and preservation of managed settings.
- Filtering 1,000 synthetic profiles with a combined text/product filter took approximately 26 ms in the final local test (acceptance budget: 150 ms). This is a local measurement, not a cross-platform benchmark or comparison against the previous UI.
- A five-second synthetic operation left a 50 ms UI timer active and navigation available.
- A standalone Windows package passed `--help`, Qt startup/close, and `--session` against a harmless CLI shim with an isolated data root. The shim received the expected per-profile `CLAUDE_CONFIG_DIR`; the executable ran from outside the source tree.
- Windows build `20261114T215041Z-22fb87` excluded the unused Qt PDF image plugin (`qpdf.dll`) and its library (`qt6pdf.dll`). The package inventory and Nuitka report both confirmed the exclusion, and the standalone smoke checks passed again.
- On 2026-11-15, a fresh Windows source snapshot of `5ea95fb` passed the README virtual environment setup, dependency installation and launcher smoke test with Python 3.13.17. Build `20261114T232248Z-abcadb` also passed the package smoke test and shipped the updated third-party notices without the Qt PDF binaries or their notices.
- The app includes system/light/dark appearance, searchable/filterable profiles, incremental list updates, persistent recoverable errors, retry of failed batch entries and contextual details. The compact layout places details on a separate page.
- Real Qt screenshots use only synthetic profile content and fixtures. The two material review findings (empty-state composition and modal routine errors) were resolved; the follow-up review accepted those fixes within the reviewed Windows UI scope.

Local reports, native packages, screenshot matrices and synthetic databases are kept in ignored `dist/` directories. No production profile database was migrated during verification.

## Automated coverage and remaining qualification

The [CI workflow](../.github/workflows/test.yml) runs tests on Python 3.11 and 3.13 for Windows, macOS and Linux, and native builds and package smoke tests on 3.13. Qt tests use the offscreen platform. Manual qualification run `43611594432` used workflow revision `231554f` and application source `341e1c7`. All six jobs passed 36 tests each, and all three native package smoke steps passed. Push run `43611594501` for `231554f` passed the same checks. The historical runs were removed after the results were recorded. Local summaries remain in ignored `dist/ci-verification/`.

Native macOS/Linux interactive operation remains unqualified. CI verifies package compilation and offscreen startup, while terminal behavior, Qt dialogs, theme changes and keyboard shortcuts still require interactive checks on the actual systems. The baseline 36 tests also passed locally on Python 3.11.18 on Windows.

Real provider authentication and multi-account isolation remain unqualified. Tests substitute clients and credentials; they do not demonstrate that a provider accepts or respects the configured home/data directories. Use two test accounts, verify identity after sign-in and after restarting each profile, and record the client version and OS.

The [Google authentication audit](google-authentication.md) records the reviewed versions, inherited credential selectors, gateway refusal and administrator-policy handling. Synthetic tests additionally verify separate Google process homes and Cloud SDK directories. Real identity and shared-keyring qualification remain pending.

## Reproduce

Start with the virtual environment from [Quick start](../REFERENCE.md#quick-start). Use the Windows commands below from the repository root.

```powershell
.\run.cmd --smoke-test
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q --junitxml=dist/evidence/tests.xml
.\.venv\Scripts\python scripts\capture_ui.py
.\setup.cmd
.\.venv\Scripts\python scripts\smoke_package.py
```

On macOS and Linux, use the shell launcher and the virtual environment's Python.

```sh
./run.sh --smoke-test
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q --junitxml=dist/evidence/tests.xml
.venv/bin/python scripts/capture_ui.py
./setup.sh
.venv/bin/python scripts/smoke_package.py
```

The source smoke test opens and closes the GUI. It uses the normal profile data directory, so run it with a fresh data directory if you want to avoid migrating an existing database. The capture script creates a fresh synthetic store under `dist/visual-fixture/` (`--variant light`, `narrow`, `large` or `all` add Light, 900 px Details page and 150% system font captures; the default is Dark) and saves Dark screenshots of each provider's new-profile form, the six-profile overview, the details of one selected profile and browser settings. It writes the PNGs and `capture.json` to `dist/evidence/ui/` by default. Use `--output` to choose a separate folder. `QT_SCALE_FACTOR` multiplies native display scaling. Read the resulting device pixel ratio in `capture.json`.

All six screenshots were captured on Windows on 2026-11-15 from AI Profile Hub after the compact-layout change on top of `43ba99c`. They use synthetic profiles, Dark appearance and a device pixel ratio of 1.5. The six-profile overview and the profile details are 2040 × 1050 pixels, the three new-profile forms are 1650 × 900 pixels, and the browser settings screen is 1650 × 840 pixels.

On a headless Linux runner, use `QT_QPA_PLATFORM=offscreen` for Qt tests and smoke checks. Use the native Qt platform plugin for interactive validation. The saved macOS and Linux CI runs cover dependency installation, unit tests, the launcher help, builds and offscreen package smoke checks. The source GUI smoke and capture commands above were rerun on Windows for this guide.

Each build reuses `deployment/native/` for staging. After compilation and the executable help check succeed, Windows atomically replaces the EXE in `setups/ai-profile-hub/`. macOS and Linux replace the complete distribution directory. A Windows regression test holds the destination open as another process's working directory during the copy. Another test verifies that a locked executable leaves both the previous EXE and the compiled EXE available. After successful placement, the build writes the executable path to `dist/latest-native.txt` for the smoke script. The complete distribution includes the Python and Qt runtimes. On Windows the smoke script copies only the executable to an empty temporary directory. On all platforms it checks help, GUI startup and a CLI session with a synthetic client from outside the source tree, with a system-only PATH and Python/Qt environment overrides removed. Archived Windows compilation reports are under `dist/evidence/legacy-build-reports/`. Signing, notarization, byte reproducibility and automatic updates remain unqualified.

## Restore original link handlers on 2026-11-17

Settings has a new **Restore original link handlers** button. It removes the Hub registrations for the CLAUDE, CODEX and CHATGPT link types and opens Windows Default apps, so Windows returns those types to the previous apps. The source suite passed 152 tests (2 skipped) and 14 subtests on Windows 11 Pro 26H2 (build 26300.9974) with Python 3.13.17 and PySide6 6.12.0. The rebuilt x64 EXE passed `--smoke-test` and `scripts/smoke_package.py` on the development machine (evidence in `dist/package-smoke/2bac6973e7ab4aabb834524bf922f41d/`). After registering both handlers with the EXE, the button was clicked in the source GUI with the real registry: `RegisteredApplications` and `Classes\AIProfileHub.*` held no Hub entry afterwards and no error was shown. Not verified: the button in the packaged EXE window, that Default apps opens, that CLAUDE, CODEX and CHATGPT resolve to the original apps, a clean Windows profile, Windows 10, ARM64, macOS and Linux.

## Build warnings and dependency groups on 2026-11-18

A local Windows build of `scripts/build.py` finished with exit code 0 and `scripts/smoke_package.py` passed on the rebuilt EXE (evidence in `dist/package-smoke/dd8d72584499485fa1c334fa6dad0836/`). The build printed two warnings. Nuitka reported the missing `pyside6\qt-plugins\imageformats\qpdf.dll`: this is expected, because `scripts/pysidedeploy.spec` excludes the unused Qt PDF plugin on purpose. PySide's deploy step reported that `dumpbin` was not found and skipped its Qt module dependency check; the package still passed the smoke test, and the check only runs from a Visual Studio developer prompt. Neither warning needs a change. Dependabot has no open pull requests and Nuitka 4.3.5 is pinned in `requirements-dev.txt`. PySide6 stays at 6.12.0 until 6.12.1 is published. The Linux line-coverage gate is now 77 percent (the last CI run measured 77.99 percent).

## Release-candidate workflow run on 2026-11-18

`release-candidate.yml` was dispatched on `main` at `cc63e26` (run 44340226156). The first dispatch (run 44335008658) failed on Windows because the workflow did not create the build virtual environment that `scripts/build.py` requires; the workflow now creates it as `test.yml` does. In the second run all three jobs passed. `sha256sum -c SHA256SUMS` from `setups/ai-profile-hub` passed for every listed file in each artifact (Linux 123, macOS 87, Windows 1, no failures), and `gh attestation verify` succeeded for one file of each package (`LICENSE` on Linux, `AI Profile Hub.app/Contents/MacOS/LICENSE` on macOS, `ai-profile-hub.exe` on Windows). Not verified: every file's attestation, the 90-day retention, main protection settings, and any runtime behavior of the macOS and Linux packages on a native host.


## Codex session repair, Running pill and shortcuts on 2026-11-18

Source suite on Windows: 165 passed, 3 skipped. New regression tests cover `rollout_path` rewriting for live and archived threads (including the extended-length path prefix), repair of an already imported home, new database numbers, session-index merge, environment overrides, a TOML byte-order mark, process-list detection of running profiles, desktop shortcuts and release-manifest parsing. Screenshots were regenerated with `scripts/capture_ui.py` using synthetic profiles. macOS, Linux and larger system fonts were not visually checked.


## Installers from the setup scripts on 2026-12-08

Windows 11 x64, Python 3.13.17, Inno Setup 6.4.0: `setup.cmd` compiled the package, but replacing `setups/ai-profile-hub/ai-profile-hub.exe` failed while that copy was running. The installer was then built by `package_installers.build_installers` from the compiled `deployment/native/package/ai-profile-hub.exe` (26,488,083 bytes). A silent per-user install placed the EXE (same SHA-256 as the compiled one), `LICENSE.txt` and `THIRD_PARTY_NOTICES.md` in `%LOCALAPPDATA%\Programs\AI Profile Hub`, created the desktop and Start menu shortcuts, and registered an HKCU uninstall entry (version 0.1.1). `ai-profile-hub.exe --help` answered. The silent uninstall removed the shortcuts, the files and the uninstall entry, and kept `%LOCALAPPDATA%\AIProfileHub`. The interactive wizard, the Italian translation and SmartScreen behavior were not checked.

WSL Ubuntu 24.04 x86_64, Python 3.12.3: `setup.sh` built the package, the `tar.gz`, the `.deb` and the AppImage, with the pinned appimagetool 1.9.1 and runtime 20251108 downloaded by `fetch-appimage-tools` and their SHA-256 checked. With a temporary home, `install.sh` and the AppImage's `--install` created the menu entry, `~/.local/bin/ai-profile-hub` and the desktop link. The installed binary and the AppImage answered `--help`, and `--uninstall` removed everything except the profile data folder. `apt install` of the `.deb` as root created `/opt/ai-profile-hub`, `/usr/bin/ai-profile-hub` and the menu entry, and `apt remove` removed them. The desktop link for the sudo user was checked with stubbed `runuser` and `getent` in `tests/test_installers.py`, not with a real second account. No graphical desktop session was used, so the GNOME trusted mark and opening from the desktop were not checked.

macOS: the `.pkg` was not built locally. It is built only by the release-candidate workflow; installation and the desktop link still need a test on a Mac.

`test.yml` passed all 7 jobs on `d32bcaa` (run 48122423986). `release-candidate.yml` was dispatched for `d32bcaa` (run 48123079162; a first dispatch, 48122752304, was cancelled because a short SHA cannot be checked out) and all three jobs passed. Each artifact holds the installers of its system: Windows `ai-profile-hub-0.1.1-windows-x64-setup.exe`, macOS `ai-profile-hub-0.1.1-macos-arm64.pkg`, Linux the `tar.gz`, `.deb` and AppImage. Every installer matched its `SHA256SUMS` entry, and `gh attestation verify` succeeded for the Windows setup, the macOS `.pkg` and the `.deb`. The `.pkg` declares `relocatable="false"`, `install-location="/"`, the payload `Applications/AI Profile Hub.app` and the `postinstall` script. Not verified: installing the `.pkg` on a Mac, the AppImage and `tar.gz` attestations, and the CI installers on a native desktop.

## Repository audit on 2026-12-08 (evening)

The Claude Code environment variable list (code.claude.com/docs/en/env-vars and the Microsoft Foundry page) names provider switches that Hub did not refuse: `CLAUDE_CODE_USE_FOUNDRY`, `CLAUDE_CODE_USE_MANTLE`, `CLAUDE_CODE_USE_ANTHROPIC_AWS` and `CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD`. It also names credentials that Hub did not remove. Both lists are extended and covered by `tests/test_services.py`; an empty value stays allowed because Claude Code treats it as unset. On Windows 11, the rebuilt per-user installer was installed silently with a test Claude handler pointing at the installed EXE and a Codex handler pointing at another path. The uninstaller removed the Claude class, capability and RegisteredApplications entries and kept the Codex handler. The owner's manual copy and shortcuts were backed up and restored. The Linux `install.sh` change was tested in WSL Ubuntu 24.04. Suite: 260 passed, 8 skipped on Windows; installer, launch and smoke tests 54 passed, 2 skipped in WSL.

## Data folder rename, Codex tray icon and Quit on 2026-12-08 (night)

All three checks ran on Windows 11 26300 with the EXE in `setups/ai-profile-hub` rebuilt from `b82f55c` (SHA-256 `BEF09F46D9462C3F698F2F78505E60C84291BCA9C171087C6148402F725800F8`), Codex Store 26.1201.5006.0, and a temporary `LOCALAPPDATA`. The owner chose to test on copies without sign-in. The copy held `profiles.sqlite3` and the `codex` folders of the two real Codex profiles, named `AIProfileSwitch`. `auth.json`, its lock files, `.sandbox-secrets` and the Electron `desktop` folder were left out, so the copied Codex instances opened signed out. The copy's Codex threads were first pointed at the legacy folder with `rebase_threads` (44 rows with a rollout file). A stand-in CLI profile that records `CLAUDE_CONFIG_DIR` was added. The copy was deleted afterwards.

- Terminal before the rename: `--session` exited 0 and received `AIProfileSwitch\sessions\<id>\claude-code`. Nothing was renamed.
- Desktop client running: `--launch` started a Codex copy whose ten processes all carry the legacy `--user-data-dir`. A Hub window started next left `AIProfileSwitch` in place (deferred).
- No client running: a new Hub window renamed the folder to `AIProfileHub` and repointed the 44 threads with a rollout file to the new path. Rows without a file, already ghosts in the source data, kept their old paths because migration does not remove rows.
- Terminal after the rename: `--session` exited 0 and received `AIProfileHub\sessions\<id>\claude-code`.
- Both Codex copies started from the renamed folder (ten processes each). Their session lists were not seen, because the copies were signed out and their windows were masked in screenshots.

With both copies, the owner's Hub Codex profile and a default Codex started at boot all running, the notification area showed one ChatGPT icon. Clicking it brought forward the default Codex instance, the first one started, not a Hub profile.

In the Hub window on the copy, **More** > **Quit this profile's client** on the copied profile `ad6598f9…` ended its ten processes and showed "Client quit.". The owner's real profile with the same ID (other folder), the other copy and the default Codex kept running. No `CODEX_*` value or temporary path was left in `HKCU\Environment`.

Not verified: sessions opening in a signed-in Codex after the rename, a second Hub window or a terminal client as a blocker of the rename (the process check reads only command lines), and Quit on a Claude Desktop profile.

## Provider versions and desktop clients on 2026-12-20

Installed versions, read with `Get-AppxPackage`, `--version` and file version info. Claude Desktop is again a Microsoft Store (MSIX) package, `Claude_19.39161.4.0_x64__pzs8sxrjxfjjc`: the per-user install in `%LOCALAPPDATA%\AnthropicClaude` recorded on 2026-12-13 and 2026-12-15 is gone, and the `claude` link handler in `HKCU` now starts `WindowsApps\Claude_19.39161.4.0_x64__pzs8sxrjxfjjc\app\Claude.exe -- "%1"`. Its data stays in `%APPDATA%\Claude`, which `claude_desktop_root` already prefers for imports. Codex Store 26.1215.5372.0 (`OpenAI.CodexPrimaryRuntime` unchanged at 26.1209.1414.0), Antigravity App 2.41.3, Antigravity IDE 2.10.0 (unchanged), Claude CLI 2.1.351 from WinGet (the only `claude` on `PATH`), `agy` 1.6.0 from WinGet, Node v26.15.1. `codex`, `gemini` and `qwen` are not installed and `copilot` is still only the VS Code shim.

Hub's own `find_binary` resolved Claude Desktop to the Store package's `app\Claude.exe` and Codex to `app\ChatGPT.exe` in about 0.5 s each, Antigravity App and IDE under `%LOCALAPPDATA%\Programs`, and `claude` and `agy` from their WinGet folders. The owner chose static checks only: no client was started from Hub on these versions, so the separate data directory, Running detection and **Quit** were last verified on the 2026-12-16 versions above. Claude Desktop through a Store package was last launched from Hub on 18.35363.2.0 (2026-12-07).

Release notes read on 2026-12-20: the [Claude changelog](https://claude.com/changelog) (pages 1 and 2) has no entry about the Windows installer, data folders, `claude://` links, `--user-data-dir` or single instance; the 19 December roundup lets third-party Entra ID sign-in continue in the browser. The [Claude Code changelog](https://code.claude.com/docs/en/changelog): 2.1.347 stops loading `~/.claude` instructions while `CLAUDE_CONFIG_DIR` is set, which applies to every Hub Claude profile (REFERENCE.md now says how to copy or import the global `CLAUDE.md`); 2.1.352 warns when `CLAUDE_CONFIG_DIR` starts with `~` (Hub passes an absolute path); 2.1.348 adds `--allow-account-switch` for `claude -p`, which Hub does not use. The [Codex changelog](https://learn.chatgpt.com/docs/changelog): app 26.1213–26.1215 not found in the part read; CLI 0.178.0 and 0.179.0 change no `CODEX_*` variable, data folder or link. The [Antigravity changelog](https://antigravity.google/changelog): App 2.41.1–2.41.3 and 2.42.0 (not installed) change allowlists, disk writes, previews and settings, and 2.41.2 fixes unexpected sign-outs; CLI 1.5.30 changes `AGY_ADC_AUTH` configuration, and 1.6.0 is not listed yet. Not read: Claude entries of 13 December, Claude Code 2.1.342–2.1.344, the Antigravity IDE section.

On the owner's word that the desktop apps work, Claude Desktop, ChatGPT desktop app, Antigravity App and Antigravity IDE are no longer marked experimental in Hub. The Antigravity CLI (`agy`) keeps the marker because of the shared Google keyring. Account isolation still depends on each provider, so the documentation keeps the advice to verify the account in each client window.

The same day the 16 screenshots in `docs/screenshots/` were recaptured with `scripts/capture_ui.py` and synthetic profiles at device pixel ratio 1.5. Only the Settings screens change visibly (the closing note no longer calls desktop isolation experimental); the demo profiles are all CLI clients, so no screenshot showed the experimental marker of a desktop app. Each variant was run in its own process: with `--variant all` every variant after the first was captured at device pixel ratio 1, and the script had to run outside the repository because the existing `dist/visual-fixture` folder denies access. The `test.yml` and CodeQL runs on `6f41ccf` passed.

Both `scripts/capture_ui.py` problems were then fixed: with more than one variant the script runs each variant in its own process, and each run uses a new `dist/visual-fixture-<id>` folder that it removes at the end. From the repository root, `--variant all` produced the 16 PNGs, all four `capture*.json` reported device pixel ratio 1.5, every image matched the size of the committed one, and no fixture folder was left behind.

## Development dependencies on 2026-12-20

The development pins moved to the newest releases on PyPI: Nuitka 4.4.1 to 4.4.4 and zstandard 0.25.0 to 0.26.0 (`requirements-dev.txt` and `scripts/pysidedeploy.spec`), and ruff 0.17.5 to 0.17.8 in the `quality` job of `test.yml`. Every other pin, runtime ones included (PySide6 6.12.1, cryptography 51.0.1, cffi 2.1.1, pycparser 3.12), was already the newest. The `LICENSE.txt`, `LICENSE-RUNTIME.txt` and `NOTICE.txt` of Nuitka 4.4.4 are byte-identical to 4.4.1, so only the version in `THIRD_PARTY_NOTICES.md` changed. With the new versions in the local `.venv` (Python 3.12.10) the suite passed 289 tests (8 skipped) and 14 subtests and ruff 0.17.8 found nothing.

`scripts/build.py` then rebuilt the Windows EXE in `setups/ai-profile-hub` (24,329,216 bytes, SHA-256 `4CF4A923EB5DBD727FE1E3287D6A795AA3070C2954C48FD5AC03B33116F9DCAF`); the compilation report names Nuitka 4.4.4. The build printed the known `dumpbin` and missing `qpdf.dll` warnings and the notice that the Windows component notices were reviewed for Python 3.13.17, not the 3.12.10 of this `.venv`. `scripts/smoke_package.py` passed on it. `package_installers.build_installers` rebuilt `setups/installers/ai-profile-hub-0.1.1-windows-x64-setup.exe` from that EXE (26,218,371 bytes, SHA-256 `999E7D83633CC3980E84976A33DDEB1AA822804346258BC3F31FCEF0B95E1EBE`). The installer was not installed, and the macOS and Linux packages were not rebuilt locally.

## Provider research on 2026-12-22

### Codex desktop logs

Codex desktop 26.1215.9514.0 always writes its `codex-desktop-*.log` files under `%LOCALAPPDATA%\Codex\Logs`, in a folder shared by every Hub profile and by the app started outside Hub. The app's bundled JavaScript builds that path from the `LOCALAPPDATA` variable; it contains no log folder variable, no switch and no `setAppLogsPath` call, and `CODEX_MAX_LOG_LEVEL` changes only how much is written. Overriding `LOCALAPPDATA` for the client would, from reading the code, also move its bundled tools and workspaces and hide the Chrome integration and other installed apps, so Hub does not do it. This was a static check: no log was opened and the override was not tried.

### Antigravity sign-in and MCP returns

Hub does not route `antigravity://` or `antigravity-ide://` links. For the account sign-in it does not need to. Read from the installed files of App 2.42.0 and IDE 2.10.0 and from the [MCP documentation](https://antigravity.google/docs/mcp), without a live sign-in:

- Account sign-in, App: the browser returns to `http://localhost:<port>/auth/callback`, opened by the instance that asked. The success page then opens `antigravity://oauth-success`.
- Account sign-in, IDE: the same pattern, with a listener on `127.0.0.1` and `/oauth-callback`. The success page then opens an `antigravity-ide://` link.
- MCP authorization, App and the IDE's agent: the documentation describes a page on `antigravity.google` that shows a code to paste. The App's language server also has an `enable-mcp-oauth-redirect` flag for a browser redirect; whether it is on was not determined.
- MCP support inherited from VS Code in the IDE: a loopback address first, with `https://vscode.dev/redirect` as the fallback, which waits for a protocol link. That fallback could reach the wrong profile.

The registered link commands carry no `--user-data-dir`, so the link of the success page is expected to open or focus the default profile's window after a profile has signed in. A live sign-in is still needed to confirm that, and to see which IDE path is used.

### Release notes

This closes the gaps left on 2026-12-15 and 2026-12-20. No entry requires a change in Hub.

- [Codex changelog](https://learn.chatgpt.com/docs/changelog), whole page searched: the newest desktop entry is 26.1209 (10 December). The builds 26.1210 to 26.1222 have no entry, so the changes in the installed 26.1215.9514.0 are unknown.
- [Claude Code changelog](https://code.claude.com/docs/en/changelog), through 2.1.355: 2.1.342 to 2.1.344 are not listed. 2.1.352 fixes Claude Desktop sessions overwriting the signed-in account in `~/.claude.json`, which could switch a terminal session outside Hub to another account; the installed 2.1.351 predates the fix. Hub profiles set `CLAUDE_CONFIG_DIR`. 2.1.354 fixes logouts caused by a leftover `.oauth_refresh.lock` folder.
- [Antigravity changelog](https://antigravity.google/changelog), with the collapsed lists: App 2.42.0 fixes conversation summaries being overwritten when the command line runs beside the desktop app; 2.41.2 fixes unexpected sign-outs. CLI 1.5.28 adds `agy login` and `agy logout`, with `--status` for the sign-in state. The newest CLI entry is 1.5.30, so the changes in the installed 1.6.2 are unknown. IDE 2.10.0 lists nothing about links, sign-in or folders.
- [Claude changelog](https://claude.com/changelog), 24 November to 22 December: nothing about the Windows package, data folders, `claude://` links or `--user-data-dir`. The installed Claude Desktop 19.56994.0.0 is not mentioned.

### Codex CLI from WinGet

Codex CLI 0.179.0 is installed by WinGet on this machine (Windows records 18 December as the install date), so the 2026-12-20 statement that `codex` was not installed was wrong. The command does not exist: WinGet installed the `OpenAI.Codex` package as a portable folder under `%LOCALAPPDATA%\Microsoft\WinGet\Packages`, whose program is named `codex-x86_64-pc-windows-msvc.exe`, with no `codex.exe` and no entry in `WinGet\Links`. Hub now looks in that folder after the other places, and `find_binary` resolves the Codex CLI to that program, which reports `codex-cli 0.179.0`.

## Live launches of the desktop clients on 2026-12-22

With the owner's consent each client was started once on Windows 11 26300 from the source at `5174c78`, through `open_profile`, with a new profile in a temporary store and without signing in. The owner's Hub and Claude windows stayed open during the test. This replaces the static check of 2026-12-20.

| Client | Version | Running detected after | Processes | Quit |
|---|---|---|---|---|
| Codex desktop (Store) | 26.1215.9514.0 | 6.0 s | 20 | 11.0 s |
| Antigravity App | 2.42.0 | 0.6 s | 8 | 2.0 s |
| Antigravity IDE | 2.10.0 | 0.6 s | 8 | 2.0 s |
| Claude Desktop (Store) | 19.56994.0.0 | 1.3 s | 7 | 10.3 s |

- Every process that carries `--user-data-dir` pointed to the temporary profile, and each client wrote its data there.
- **Quit** (`ProfileService.quit_profile`) ended every process of the profile. None refused and none was force closed; the Antigravity App helper that ignored the request on version 2.40 did not appear again. Codex and Claude needed the second step, the session-end messages.
- No client process that was running before a launch ended during it, no `CODEX_*` value was left in `HKCU\Environment`, and the `claude`, `antigravity` and `antigravity-ide` link handlers still start the same programs.
- Not verified: signing in, link returns to a real client, several profiles of one product at once, the Codex CLI and `agy`, and the packaged EXE, which was not rebuilt.

## Link routing with the installed Hub on 2026-12-22

The owner installed the Windows build of `71e6d5d` (EXE SHA-256 `1265DF586E6D641B5655233C51137DCD75C721F671070BAFEA5D762B88B9FDD0`) and tested it with two signed-in Claude Desktop profiles running (Store 19.56994.0.0). The delivery log and the Windows associations were read after each step.

- A harmless `claude://claude.ai/new` link opened through Windows reached Hub, was accepted in 0.4 s and opened in the profile the owner wanted. No default Claude instance started. Before `3ca5018` this kind of link went to the default Claude even with Hub open.
- Windows kept the `CLAUDE` and `CODEX` choices after Hub removed its handlers at close, and both were active again when Hub reopened. They need to be assigned only once.
- Authorizing one connector succeeded without any `claude://` link reaching Hub, so that connector does not depend on link routing.
- `CHATGPT` had no default app at the end of the test; the cause was not determined.
- Hub ran as administrator after the first start, probably because the installer had been started from an administrator window. It was reopened normally before the link test.

Not tested, by the owner's choice: a Google sign-in return, a connector that returns through a `claude://` link, Codex links, and the takeover between two real Hub windows (covered by automated tests only).

## Link checks, handler ownership and administrator warning on 2026-12-22 (night)

Source commits `24df1d0`, `8c24d99` and `dc12f0f`, checked on Windows 11 26300 with Python 3.12.10. The provider versions were the ones recorded above; no client was started for these checks.

- At `dc12f0f` the full suite passed: 370 tests passed and 8 skipped, plus `test_thousand_profiles_filter_budget` run alone. Ruff reported no problems.
- When the process list cannot be read, a browser link is refused and not opened in the default app. Tests cover a denied and a timed-out query through the real service.
- The tests of **Restore original link handlers**, of a handler registered by the user while Hub is open or a sign-in is pending, and of the path update use the real relays with a fake registry. A separate review of the change found one gap, a user's handler removed at the end of a pending sign-in, which was fixed before the commit.
- The administrator warning was checked in offscreen images, light and dark, at 760x560 and at the default size. The token check returned True in an elevated process and False for the token of `explorer.exe`.
- The installed Hub of that evening, and the Claude clients opened from it, were running as administrator. Its shortcuts and the Windows compatibility settings do not ask for it, so how it was started is unknown. The installed build predates the warning.
- The Windows EXE (SHA-256 `0C19A677B0B18F3D3844F854C7257EDD1DDEAF6C5763CCD6CA6E8E1A57C0F8D7`) and installer (`98C9D93046364423BBD4DCF7D44C34DBFE998DA7210315BFC8D4D72862E2A9A1`) were built from `dc12f0f`, and the package smoke test passed. The build warned that the Windows component notices were reviewed for Python 3.13.17, not 3.12.10: review them before distributing it. It was not installed.
- `tests/test_ui.py` starts real Windows process queries. Run it in one process: split into parallel parts, or on a PC at full load, it fails with `waitUntil` timeouts that are not regressions.

Not tested: these changes in an installed Hub, with the real registry, with two Hub programs in different folders, or with a screen reader. With UAC turned off, or with the built-in Administrator account, the warning is expected to stay on even after a normal start.

## Link handler steps, UI tests and provider versions on 2026-12-23

Source commits `ef9aeb6`, `6fca5e3` and `5fc8195`, checked on Windows 11 26300 with Python 3.12.10.

- At `5fc8195` the full suite passed: 381 tests passed and 8 skipped, plus `test_thousand_profiles_filter_budget` run alone. Ruff reported no problems.
- Changes to a link handler and to Hub's record of it are now one step. Tests cover Hub closing while a register flag runs (both orders), a Hub that starts during a restore, a second restore that fails, and a handler registered by the user during a pending sign-in. They use the real relays with a fake registry. A separate review found two defects, corrected before the commit.
- `tests/test_ui.py` no longer starts real Windows process queries, so it can run in parallel parts. This replaces the limit recorded on 2026-12-22. One test in `tests/test_services.py` covers the real query.
- The CI failures of `dc12f0f` (macOS 3.11) and `9506f5e` (Ubuntu 3.13) came from one test that closed the window before its background check had started. `ef9aeb6` corrects the test.
- The Windows EXE (SHA-256 `C922748F0D02474487E388201B75AF29628782C6B7661D3853C9B8C278C91F51`) and installer (`4C175A29C25F69C8C4BEFC01B2D7D16053C96BE42657A7CD0623355B1A08937B`) were built from `5fc8195`, and the package smoke test passed. They are for local use, because the build used Python 3.12.10. The Windows CI job of `dc12f0f` ran Python 3.13.17, the version the notices were reviewed for.

Provider versions compared with 2026-12-22:

- Claude Desktop (Store) moved from 19.56994.0.0 to 19.56994.1.0. The first page of the [Claude changelog](https://claude.com/changelog) does not mention it. The executable is still `app\Claude.exe` and Hub's `find_binary` resolves it. Two profiles opened from the installed Hub were running on this version, each with its own `--user-data-dir`, and both folders were being written. Hub is not affected.
- Unchanged: Codex Store 26.1215.9514.0, Codex CLI 0.179.0, Antigravity App 2.42.0, Antigravity IDE 2.10.0, Claude Code 2.1.351, `agy` 1.6.2 and Node 26.15.1. Hub resolves each of these clients. Gemini CLI and Qwen are not installed. The `copilot` command is the VS Code shim and was not run.
- Both Hub link handlers were registered while Hub was open. Read them from a terminal outside Claude Desktop: a process started by the packaged app can see an older private copy of the registry, which here lacked the Codex entry.

Not tested: these changes in an installed Hub or with the real registry, and sign-in returns.

## Live link tests with the installed Hub on 2026-12-23

The owner installed the build of `5fc8195` recorded above; the installed EXE has the same SHA-256. The tests ran on Windows 11 26300 with the real registry and two signed-in Claude Desktop profiles running (Store 19.56994.1.0). The registry, Hub's settings and the event log were read after each step from a terminal outside Claude Desktop.

| Test | Result |
|---|---|
| Hub running as administrator | The warning was visible on every page |
| Hub opened from the Start menu | Not elevated |
| Two windows, first one closed | The second took over after 2.6 s. A `claude://claude.ai/new` link reached it, Hub asked which profile should receive it, and it opened in the chosen one |
| **Restore original link handlers** with two windows | Both entries were removed. The other window did not register them again in 46 s, nor in the 10 s after the window that received the links closed |
| New start after the restore | Both entries were registered again |
| `--register-claude-links` with Hub open, then Hub closed | The Claude entry stayed and the Codex entry was removed. `--unregister-claude-links` then removed the Claude entry |
| Default apps page of **AI Profile Hub Codex Links** | CODEX could be assigned to Hub, confirmed in the registry. Whether CHATGPT is listed is unclear, because the original Codex app is also named ChatGPT there. Searching for the name in Default apps had not found the page |

- Hub was elevated when it was opened from the last page of the setup, which had been started from a link in Claude Desktop. The setup does not ask for administrator rights, and on this machine UAC never notifies. What elevated the setup was not determined.
- CHATGPT still has no default app. The installed Codex package (26.1215.9514.0) declares only the `codex` link type, and the registry entry of Hub declares both `codex` and `chatgpt`.
- After a restore Windows still names Hub as its saved choice for CLAUDE and CODEX, although the entries are gone.

Not tested: whether CHATGPT can be assigned to Hub, a Google or Codex sign-in return, a connector that returns through a `claude://` link, and the Antigravity sign-in success page.

## Interface cleanup on 2026-12-23

Checked from source on Windows 11 26300 with Python 3.12.10, using synthetic profiles.

- The full suite passed: 384 tests passed and 8 skipped, plus `test_thousand_profiles_filter_budget` run alone. Ruff reported no problems.
- The screenshots in `docs/screenshots` were captured again in dark, light, compact and large-text variants. The empty list, an unavailable client, the error banner, the **More** menu, the form with an error and the import notice were reviewed in both appearances or in one of them, also at 760x560.
- Installed provider versions match the ones recorded above for Claude Desktop, Codex Store, Claude Code, `agy` and Node. Codex CLI, Antigravity App and Antigravity IDE were not checked again.
- The Windows EXE (SHA-256 `148315D3107899E29B62A68557006EC453E00605F28E25DFDBFF04B744CC0441`) and installer (`6F37A74D649EEC4000DC88AEC7FC5B01A9821BF936D7F658B35638744565B201`) were built from `3c00e04`, and the package smoke test passed. They are for local use, because the build used Python 3.12.10. Nuitka warned that the Qt plugin `qpdf.dll` is missing from the package. This is expected: `scripts/pysidedeploy.spec` leaves out the unused Qt PDF plugin on purpose, and Nuitka still lists it among the expected files.
- CI run 51215162677 of `3c00e04`: lint, Windows and Ubuntu passed. macOS 3.11 failed in one test, which expected three badges to wrap at a fixed width although they fit with the macOS font; no badge was clipped. macOS 3.13 was cancelled. `1a96f3e` treated this as a font difference and was not enough: `c338b12` failed on macOS 3.13 with the same assertion (run 51217909581). The startup check for running clients could hide the **Running** badge that the test had forced visible, and the other two badges fit on one row. Delaying that check by 20 ms reproduced the failure on Windows. `a0021b2` corrects the test, and its CI run 51306783008 passed on every job, including macOS 3.11 and 3.13.

Not tested: macOS and Linux appearance, a screen reader, and these changes in an installed Hub.

## Installed build check on 2026-12-23

The Windows EXE (SHA-256 `9324EBBC10C7B5984D2AE97658E702B7EAF720DEBDA76E0571A00794DE19128E`) and installer (`516DC4B64F806B021275B9927E36BF734AE7A9D3A0B8591E682DC10ADFD224A0`) were built from `15938b8` with Python 3.12.10, for local use, and the package smoke test passed. The owner installed the build; the installed EXE has the same SHA-256. Hub was opened from the Start menu on Windows 11 26300 and was not elevated.

| Check | Result |
| --- | --- |
| Default apps reminder | Not shown, with CLAUDE and CODEX assigned to Hub and no default app for CHATGPT |
| Arrow keys in the list, dark and light | The accent bar followed the current row |
| Ctrl and the arrow keys, dark and light | The bar stayed behind or disappeared after a click in the **Client** column. Fixed in the source after this check |
| **More** on Claude Desktop and ChatGPT desktop profiles | Only the actions of that client, with **Remove profile…** last |
| Narrow window | **Details** appeared and its page had **Open profile**, which was not pressed |
| **Appearance** list | The last entry, **Dark**, was cut off. Fixed in the source after this check; the filters had the same defect |

- The setup ran elevated although it was started from Explorer, which was not elevated. Starting it from a link in Claude Desktop is therefore not the cause. What elevated it is unknown; see the setup rights check below.

The two fixes are in `dfebffa`. The Windows EXE (SHA-256 `8467A3CCFEEB1CDFC468A3239B7C161F0AFB4B02D72E261500F2650601304EAB`) and installer (`8159CD360B8FE14D6F0C99DDD47346819D375F8316DEA9D0024D6F50272928D6`) were built from it on the same day with Python 3.12.10, for local use, and the package smoke test passed. The owner installed the build; the installed EXE has the same SHA-256, Hub was not elevated and the Default apps reminder was not shown. In dark and light, the accent bar followed Ctrl and the down arrow after a click in the **Client** column, and the **Appearance** list showed all three entries. The product and client filters showed all their entries in dark.

Not tested: **More** on a web and a terminal profile, **Open profile** on the Details page, a screen reader, and macOS and Linux appearance.

## Setup rights check on 2026-12-23

The elevated start of the setup seen at 11:37 was investigated on the same PC (Windows 11 26300) and could not be reproduced. The rights were read from the process tokens.

| Start | Result |
| --- | --- |
| Setup with `/HELP`, under its own name and as `hubtest.exe`, started directly and through the Windows shell | Not elevated |
| Setup with `/HELP`, started by the running Explorer | Not elevated |
| Double-click with Hub open | Setup and its installation process not elevated |
| First double-click on a setup built one minute earlier, with Hub open, installed to the end | Setup, its installation process and the Hub opened from the last page not elevated |

- The setup manifest asks for `asInvoker`. No `RUNASADMIN` compatibility setting, Image File Execution Options entry or `__COMPAT_LAYER` value applies to it.
- UAC on this PC elevates administrators without a prompt, so a start with **Run as administrator** would not be noticed. That it happened at 11:37 is not proven.

The setup of the last row was built from `8b1844b`, which has the same app code as `dfebffa`, with Python 3.12.10, for local use: EXE SHA-256 `A97D12A133E187F45DA0A0EBB3916AFEA53CB2CED4C0FEC289750E2F8B424225`, installer `5CC6DE98B8E6E5641418D589F89A77E36466029996A54CF50AA0B3F17DE4A4F0`. The package smoke test passed and the installed EXE has the same SHA-256. The display checks were not repeated on it.

Not tested: a start from a link in Claude Desktop with the rights being recorded.

In the CI run of `dfebffa` (51314512492) every job passed except macOS with Python 3.13, which GitHub cancelled before it started because no runner was available. The run of `9b0d8af` (51318455461), which has the same app code, passed on every job, macOS with Python 3.11 and 3.13 included.

## Menu and Details checks on 2026-12-23

Checked from the source at `3a88165` on Windows 11 26300 with Python 3.12.10, in the native Windows Qt platform at 150% scaling, with a temporary store and synthetic profiles. **More** and **Open profile** were clicked with Qt test mouse events. Screenshots of the window, the menus and the Details page were reviewed.

| Check | Result |
| --- | --- |
| **More** on a Claude Code web profile | **Create desktop shortcut**, **Refresh detection** and **Remove profile…**, all enabled. **Sign in** was disabled |
| **More** on a Claude Code terminal profile | The same entries, plus **Import settings from original…** and **Transfer settings to original…**, all enabled |
| **More** on a Codex terminal profile | The terminal entries plus **Repair imported sessions…**, all enabled |
| Menu position, window at the top and at the bottom of the screen | All six menus opened at full size, inside the screen, with every entry inside the menu |
| **Open profile** on the Details page at 800x600, Claude Code terminal profile | The stand-in client ran in the profile's working directory with `CLAUDE_CONFIG_DIR` set to the profile's `claude-code` folder |
| The same, Codex terminal profile | The stand-in client ran with `CODEX_HOME` set to the profile's `codex` folder and `CODEX_SQLITE_HOME` present |
| Details page after each launch | The button was disabled during the launch and enabled after it. The page showed **Launch requested.**, the status bar **Launch requested for 1 profile.**, with no error or **Retry failed**. No terminal session process was left |
| `pytest tests/test_ui.py -k "more_menu or details"`, offscreen | 6 passed |

- `ProfileService.launch` and the terminal session it starts were not patched. The stand-in was a `.cmd` file set as the profile's executable.
- Simulated or redirected: `LOCALAPPDATA`, `APPDATA`, `USERPROFILE` and `HOME` pointed to temporary folders, `launch.data_root` to the temporary store, the running-client probe returned nothing, and the shell's `CLAUDE`, `ANTHROPIC`, `CODEX` and `OPENAI` variables were removed. The window was built directly, so link routing and the administrator check did not run.
- No menu entry was triggered and no real client was started.

Not tested: the installed Hub, a real client started from Details, the web and desktop launches, the appearance of the terminal window, **More** in the light appearance, a screen reader, and macOS and Linux.

The installed Claude Desktop, Claude Code, Codex, Antigravity and Node versions were compared again before these checks and match the ones recorded earlier on this day. The `find_binary` function of Hub resolves each of these clients. Link handlers were not checked and no real client was started.

## Codex sign-in return with the installed Hub on 2026-12-23

The installed Hub was the local build of `8b1844b` (EXE SHA-256 `A97D12A133E187F45DA0A0EBB3916AFEA53CB2CED4C0FEC289750E2F8B424225`), opened from the Start menu on Windows 11 26300 and not elevated. The client was the Codex Store package 26.1218.5643.0. The owner pressed **Sign in** on a ChatGPT desktop profile and finished in Chrome. Hub's event log, the process list and the foreground process were recorded during the test; no link, credential or account data was read.

| Time | Event |
|---|---|
| 20:35:21 | The client started with the profile's own `--user-data-dir` |
| 20:35:26 | Hub was ready for the return (`sign-in-armed`) |
| 20:37:00 | The browser opened the `codex` link and Hub received it (`codex-activation-received`) |
| 20:37:06 | Hub passed the link to the profile that had started the sign-in (`profile-dispatched`) |
| 20:37:11 | The window of that profile was in the foreground |

- The owner confirmed that the profile was signed in and that its window came forward. Hub's own window was in the foreground for about 3 s before it.
- `codex-default-dispatched` was not logged, so the link did not go to the original Codex app.
- CODEX was assigned to Hub and CHATGPT had no default app.

Not tested: a return while the original Codex app is open or while two Codex profiles are running, a Google return, a connector that returns through a `claude://` link, and the Antigravity sign-in success page.

## Open profile from Details in the installed Hub on 2026-12-23

Same Hub and Codex versions as in the sign-in test above. The owner narrowed the window, opened **Details** of the ChatGPT desktop profile that was already running from that test, and pressed **Open profile**. The process list and the foreground process were recorded.

- A second `ChatGPT.exe` started and ended after about 2 s, and the window of the running profile came to the foreground. No second instance stayed open, and the running one kept the profile's `--user-data-dir`.
- The owner reported no error on the Details page. The text of the message was not recorded.

Not tested: **Open profile** from Details on a profile that is not running, with a real client in the installed Hub. A first attempt left no new process in the recording and is not counted.

## Provider updates and live launches on 2026-12-23 (evening)

Five clients were updated after the comparison recorded above. Versions were read on Windows 11 26300 with `Get-AppxPackage`, `--version` and the uninstall entries.

| Client | Before | Now | Release notes | Effect on Hub |
|---|---|---|---|---|
| Codex desktop (Store) | 26.1215.9514.0 | 26.1218.5643.0 | Not listed in the part of the [changelog](https://learn.chatgpt.com/docs/changelog) that was read; the newest desktop version there is 26.1209 | None found. The executable is still `app\ChatGPT.exe` and the package still declares only the `codex` link |
| Antigravity App | 2.42.0 | 2.43.0 | [Changelog](https://antigravity.google/docs/changelog.md): Restricted Mode for untrusted folders, several accounts for cloud plugins, signed `ripgrep` and Python binaries on Windows | None found |
| Codex CLI | 0.179.0 | 0.180.0 | [Release](https://github.com/openai/codex/releases/tag/rust-v0.180.0): new `codex exec` options; no `CODEX_HOME` or `CODEX_SQLITE_HOME` change listed | None found |
| Claude Code | 2.1.351 | 2.1.356 | [Changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md): new default models, sign-in fixes; 2.1.352 warns when `CLAUDE_CONFIG_DIR` starts with `~` | None found; Hub passes an absolute path |
| Antigravity CLI (`agy`) | 1.6.2 | 1.6.3 | [Changelog](https://raw.githubusercontent.com/google-antigravity/antigravity-cli/main/CHANGELOG.md): Windows fixes for locked files, plugin folders and self-update | None found |

Unchanged: Claude Desktop 19.56994.1.0, Antigravity IDE 2.10.0 and Node 26.15.1. `find_binary` resolves every installed client. Gemini CLI, Qwen and Copilot CLI are not installed; `copilot` is the VS Code shim. No duplicate of `claude` or `agy` was found on `PATH`; `codex` is not on `PATH` and Hub finds it in its WinGet folder.

With the owner's consent the two updated desktop clients were started once from the source at `f6398e0`, through `ProfileService.launch`, with new profiles in a temporary store and without signing in. The owner's Hub and two Claude Desktop profiles stayed open.

| Client | Version | Running detected after | Processes | Quit |
|---|---|---|---|---|
| Codex desktop (Store) | 26.1218.5643.0 | 7.3 s | 16 | 13.0 s |
| Antigravity App | 2.43.0 | 0.8 s | 8 | 1.8 s |

- Every `--user-data-dir` argument in the two process trees pointed to the temporary profile, and each client wrote files there.
- **Quit** ended every process of both profiles; none refused. No client or Hub process that was running before a launch ended during it.
- No `CODEX_*` value was left in `HKCU\Environment`. After the launches the `claude` and `codex` links still belonged to the installed Hub, `chatgpt` had no default app, and the registered commands of the `antigravity` and `antigravity-ide` links pointed to the installed Antigravity App and IDE.

Not tested: signing in to Antigravity, sessions of the three updated CLIs beyond `--version`, and the launches from the packaged EXE.

## Open profile from Details on a closed profile on 2026-12-23

Same installed Hub and Codex Store versions as in the sign-in test above. With the owner's consent the installed Hub was operated on screen: the window was narrowed until **Details** appeared, a ChatGPT desktop profile that was not running was selected, and **Open profile** was pressed on its Details page. Screenshots, the process list and the foreground process were recorded.

| Check | Result |
|---|---|
| During the launch | The status bar showed **Opening profiles…** and **Open profile** was disabled |
| Client | `ChatGPT.exe` started as a child of Hub and its window came to the foreground about 2 s later |
| Data folder | All 11 processes with `--user-data-dir` used the folder of that profile, and no `CODEX_*` value was left in `HKCU\Environment` |
| Details page after the launch | **Running** appeared next to **Available**, the message was **Launch requested. Verify the account in the client.** and the status bar showed **Launch requested for 1 profile.** |
| **More**, then **Quit this profile's client** | The client ended after about 11 s, **Running** disappeared and the status bar showed **Client quit.** The two running Claude Desktop profiles stayed open |

- The launch message stayed on the page after the client had quit. Fixed afterwards, see "Fixes after the live tests" below.
- Codex keeps one file per Windows user for its Chrome extension, `%LOCALAPPDATA%\OpenAI\extension\com.openai.codexextension.json`. It was written 10 s after this launch and names the extension host inside the folder of the profile that was opened. The extension therefore appears to follow the Codex profile opened last. Hub does not manage this file. See the section below.

Not tested: a screen reader, **More** on web and terminal profiles in the installed Hub, and macOS and Linux.

## Codex browser extension and profiles on 2026-12-23

Codex Store 26.1218.5643.0 on Windows 11 26300. The shared file, the registry entry, the running processes and named pipes were read, and the code in the installed package was inspected. No client was started for this check.

- **Registration.** `HKCU\Software\Google\Chrome\NativeMessagingHosts\com.openai.codexextension` points to the one file described above. According to the code, Codex writes the file and the registry entry again when it starts with the Chrome plugin installed in that `CODEX_HOME`, and when the profile's cached copy of the plugin changes.
- **Connection.** The browser starts `extension-host.exe` from the registered profile, and the host opens a named pipe under `codex-browser-use`, a name that does not contain the profile. The pipe was present with no Codex window open. In the code the extension has a global discovery scope, so any Codex profile can find it. Pointing the file at another profile would not separate the profiles.
- **Removing a profile.** Tested with `Store.delete` in a temporary store, with a copy of `ping.exe` running as `extension-host.exe` through the same `latest` junction. The removal succeeded, the synthetic sign-in file was deleted at once, and only the running EXE was left in the `.deleting` folder. The next `Store` start after the program had ended removed it. **This does not hold with a real browser**, which starts the host with its working directory inside the profile: see the live test below. The shared file is not changed, so it can name a missing folder until another Codex window registers itself.
- The package also contains a code path that registers a shared `codex-chrome-native-host.exe` alias instead of the profile's copy. It was not in use here.

The owner chose to document this limit without changing Hub.

Not tested in this check: two Codex profiles using the extension at the same time, a real removal while the browser runs the host, recovery of the extension after a removal, Microsoft Edge, and macOS and Linux. The next section covers the first two.

## Live test of the shared Codex browser extension on 2026-12-23

Installed Hub build of `8b1844b`, Codex Store 26.1218.5643.0 and Google Chrome on Windows 11 26300. A read-only recorder logged the shared file, the processes, the profile folders and the number of pipes. "Opened in Chrome" is the owner's answer, compared with the times of the Codex conversations.

| Step | Result |
|---|---|
| First profile open alone, asked to open a page in Chrome | Opened in Chrome |
| Second profile opened as well | The shared file named the second profile 11 s after its start. Chrome kept running the first profile's host |
| Second profile asked to open a page in Chrome, both open | Opened in Chrome, through the first profile's host |
| Later, without a new start of either profile | The shared file named the first profile again. The cause is unknown |
| New temporary profile | No Chrome plugin 40 s after the first start. Seconds after the sign-in the plugin was there and the shared file named this profile |
| Page request while Chrome was closed | Codex completed it without Chrome, so its answer alone does not prove that the extension was used |
| Chrome started again | Chrome ran the host of the temporary profile |
| **Quit this profile's client** for the temporary profile | Its client ended. Chrome and the host kept running |
| **Remove profile…** while Chrome ran the host | Refused with "Could not delete the local data. Close the client and try again." Nothing was deleted |
| The same after Chrome was closed | Removed, sign-in file included. Three read-only Git files (28.9 MB) stayed in the `.deleting` folder, and the error of the first attempt stayed on screen |

- **Cause of the refusal.** Chrome starts `cmd.exe` and `extension-host.exe` with their working directory in the plugin folder of the profile, and Windows does not rename a folder that contains the working directory of a process. In a synthetic folder, a running EXE with another working directory did not block the rename; one with its working directory inside did (error 5).
- **Changed in Hub afterwards.** The message now asks to close all browser windows when the browser runs the profile's host. Read-only files are deleted with the profile, and leftovers at the next start. A successful removal hides the earlier error. Hub does not stop the browser or the host. Covered by automated tests, one of them with a real process in a synthetic profile; not repeated with Chrome.

Not tested: recovery of the extension with another profile after the removal, a second request from the first profile with both open, Microsoft Edge, and macOS and Linux.

## Fixes after the live tests on 2026-12-23

| Fix | Checked with |
|---|---|
| **Launch requested** disappears for a profile after **Quit this profile's client** or **Remove profile…** | Automated tests |
| Removal blocked by the browser, read-only files and the earlier error | Automated tests, see the section above |
| The note under **Client** in the profile form is shown in full | Automated test for every client at three window sizes, measurements with the Windows platform plugin and a rendered image of the form with **ChatGPT desktop app** |

Each fix has at least one new test that fails on the code before it. The local build of `9b3c96e` passed the package smoke test and was installed: the installed EXE is identical to the built one (SHA-256 `65df62b1...`).

Not tested at that point: these fixes on screen in the installed Hub, and the removal with a real browser. The next section covers the first and third rows on screen.

## Display fixes in the installed Hub on 2026-12-23

Installed build of `9b3c96e` (EXE SHA-256 `65df62b1...`) on Windows 11 26300, dark appearance, operated with the owner's consent while a recorder logged client starts and ends.

| Step | Result |
|---|---|
| **New profile**, **Codex**, **ChatGPT desktop app** | The note under **Client** shows both of its lines in full. The form was then discarded and no profile was created |
| **Open profile** on a closed ChatGPT profile | **Running** appears, with **Launch requested** below the list and in the status bar |
| **More**, **Quit this profile's client** | **Running** and both launch messages disappear, and the status bar shows **Client quit.** The recorder saw both client processes of that profile end |

Not tested: the same steps in the light appearance, and the launch message after **Remove profile…**.

## Recovery of the Codex browser extension on 2026-12-23 and 24

Installed Hub build of `9b3c96e`, Codex Store 26.1218.5643.0 and Google Chrome on Windows 11 26300. At the start, the shared file still named the connector of the profile removed in the live test above, a path that no longer exists. A read-only recorder logged the shared file, the processes and the foreground window. **The extension did not recover in this test.**

| Step | Result |
|---|---|
| Existing Codex profile with the Chrome plugin enabled, opened from Hub for 36 s, quit and opened again | The shared file was not rewritten, and still had not been about 11 minutes after the second start. In the earlier live test it had changed 11 s after a profile started |
| Owner asked to close and reopen Chrome | The main Chrome process was the same one before and after, started at 22:59, so Chrome had not ended. It had started after the removal, with the shared file already naming the missing connector |
| Codex asked to open a page with the Chrome extension | The page opened in Chrome, but not through the extension: the browser list in the conversation held only the built-in browser, no `extension-host.exe` was running afterwards, and the later tool results refer to `chrome.exe` windows |

- An opened page does not prove that the extension works. Check that the shared file names an existing connector and that Chrome runs `extension-host.exe` from that profile.
- Opening another profile that has the plugin is therefore not always enough. Why the file was not rewritten is unknown.

Not tested: a full Chrome restart with a valid shared file, the other existing Codex profile, and installing the Chrome plugin again.

## Ubuntu in WSL and names exposed to screen readers on 2026-12-24

Source at `38bd333` (same app code as `9b3c96e`), PySide6 6.12.1. No client was started and no code was changed.

**Ubuntu 24.04.5 in WSL, Python 3.12.3**, from a temporary copy that was deleted afterwards:

- 404 tests passed and 13 were skipped, all of them Windows-only; `test_thousand_profiles_filter_budget` passed on its own. The suite was run twice with the same result.
- `scripts/capture_ui.py` completed for the dark, light, narrow and large-text variants with the offscreen plugin and on the WSLg Wayland display. In the images that were looked at, both appearances are readable, the check boxes are visible and the note under **Client** is shown in full.
- **Import settings from original…** cuts off its warning text on an 800×800 offscreen screen: the first and last lines are cut in half and the end is missing. It fitted on the larger Wayland screen. Not checked on a small or scaled Windows screen.
- The `xcb` plugin did not start, because `libxcb-cursor0` is not installed there.

**Names exposed on Windows 11**, read from Qt's accessibility interface with a synthetic store. This is not a listening test and the Windows UI Automation tree was not read.

- Exposed with a name: the search field, both filters, the column headers and cells including **Running**, the buttons, the entries of **More** and the fields of the profile form. A validation error is announced, becomes the description of its field and moves the focus there.
- Without a name: the clear button of the search field, and the scroll areas of Details and Settings, which can take the focus.
- The paths in Details have only their caption as a name; the path itself is in the description. The note under **Client** is not linked to the field.
- Hub sends no announcement for "Profile saved", "Profile removed" or a search without results; they are only shown.
- "Profile not saved." stays in the status bar after the form is left and a new one is opened.

Not tested: a real screen reader, macOS, a full Linux desktop, `xcb`, and real clients on Linux.

## Transfer window on low screens on 2026-12-24

The cut-off warning found in the previous section is fixed. Qt limits a dialog without a size of its own to two thirds of the screen and squeezed the text to fit. The window now sizes itself, and the choices and the warning scroll when the screen is too low.

- A new test with six categories, normal and large text and three screen sizes fails on the code before the fix. The full suite (416 passed, 8 skipped) and ruff passed on Windows with Python 3.12.
- Rendered on Windows with the app's Fusion style and simulated screens: everything fits without a scroll bar in 1920×1040. In 1097×560 (light) and 1280×680 with large text (dark) the scroll bar is there, the end of the warning can be reached and **I understand** and the buttons are visible.

Not tested: the window in the installed Hub, a real low or scaled screen, and macOS and Linux on screen.

## Names and announcements for screen readers on 2026-12-24

The gaps listed in the Ubuntu and screen reader section are closed, and "Profile not saved." now disappears with the form. Outcome messages are announced once; progress such as "Saving profile…" is only shown. In Details the name of each value is now the whole path and its caption is the description.

- Eight new test cases fail on the code before the change. The full suite passed on Windows with Python 3.12 (424 passed, 8 skipped) and on Ubuntu 24.04 in WSL (419 passed, 13 skipped); ruff passed.
- The tests read the names Qt exposes and record the announcements Hub sends.

Not tested: how Narrator, NVDA or VoiceOver read them, the installed Hub, and macOS on screen.

## Why the Codex extension did not recover, 2026-12-24

Codex Store 26.1218.5643.0, Inno Setup 6.7.3, Windows 11 26300. This explains the failed recovery of 2026-12-23 and 24 above. **The cause is in Hub's setup, not in Codex.** Inno Setup now turns on the Windows protection RedirectionGuard for its own process. It blocks junctions created without administrator rights, and child processes inherit it. A Hub opened from the last page of the setup had it, and so did every client opened from that Hub.

| Evidence | Result |
|---|---|
| Code of the Codex package | At each start Codex should write the shared file again when the plugin is installed. It first reads the plugin through the junction `chrome\latest` |
| Codex log of the two failed starts, plugin events only | `bundled_plugins_marketplace_install_failed` in the phase `reconcile_chrome_native_host`, with `UNKNOWN: unknown error, open` on a file under `chrome\latest` |
| Windows log Security-Mitigations/KernelMode | Event 32, untrusted redirection blocked, for `ChatGPT.exe` on that same path at 23:50:02 and 23:51:11, the times of the two starts, and twice at 00:45:52 |
| Synthetic junction, protection off and on | Node.js reads the file when it is off, and gives the same `UNKNOWN` error when it is on. A child process inherits the setting |
| Synthetic setup that installs nothing and starts a probe | Started directly: protection on, junction blocked. With `RedirectionGuard=no`, or started through `explorer.exe`: off, junction readable |

- **Changed.** The last page of the setup now opens Hub through `explorer.exe`; the setup keeps its own protection. A new test of the setup script fails on the version before it. The full suite passed on Windows with Python 3.12 (425 passed, 8 skipped), and ruff passed.
- That the Hub of those starts had been opened from the last page is inferred from the blocked events; its start was not recorded. A Hub started outside the setup, checked on 2026-12-24, did not have the protection.
- Other clients that use junctions or symbolic links in their folders could be affected in the same way. This was not checked.

Not tested at that point: the real setup with the new last page, and the recovery itself. The next section covers both.

## New setup and recovery of the Codex extension on 2026-12-24

Local build of `894ff41` (installed EXE identical to the built one, SHA-256 `70e48583...`), Codex Store 26.1218.5643.0 and Google Chrome on Windows 11 26300. The owner ran the setup, opened Hub from its last page and opened the profile that had failed before. A read-only recorder logged the processes, their RedirectionGuard setting, event 32 and the shared file. **The extension recovered.**

| Step | Result |
|---|---|
| Setup | RedirectionGuard on in the setup's own process |
| Hub opened from the last page | Started by `explorer.exe`, RedirectionGuard off |
| Codex profile opened from that Hub | RedirectionGuard off. No event 32 |
| Shared file | Written again 9 s after the profile started. It names the connector of this profile, which exists |
| Chrome, running since before the setup | Started `extension-host.exe` of this profile 2 s later, without a restart |

The other fixes of 2026-12-24 were then looked at in the same Hub, dark appearance, operated with the owner's consent:

- **Import settings from original…** on a stopped Codex profile: the whole warning, **I understand** and the buttons are visible without scrolling. The window was then cancelled and nothing was imported.
- **New profile** saved without a name: the error is shown under the field and "Profile not saved." in the status bar. It disappears when the form is left, and no profile was created.

Not tested: a page request through the extension, the removal of a profile while Chrome runs its connector, the import window on a low screen, and a setup started as administrator.

## Provider versions on 2026-12-24

Compared with the last versions recorded above, and unchanged: Claude Desktop Store 19.56994.1.0, Codex Store 26.1218.5643.0, Codex CLI 0.180.0, Claude Code 2.1.356, `agy` 1.6.3, Antigravity App 2.43.0, Antigravity IDE 2.10.0 and Node 26.15.1. Gemini CLI and Qwen are not installed, and `copilot` is still the VS Code shim.

Hub's `find_binary` resolves every installed client. Not repeated: the separate data folders of each client and the registered link handlers.

## Provider updates and live launches on 2026-12-28

Four clients were updated after the comparison of 2026-12-24. Versions were read on Windows 11 26300 with `Get-AppxPackage`, `--version` and file version information.

| Client | Before | Now | Release notes | Effect on Hub |
|---|---|---|---|---|
| Claude Desktop (Store) | 19.56994.1.0 | 20.3155.2.0 | Not listed: the newest entry of the [desktop changelog](https://claude.com/docs/cowork/claude-desktop-changelog) is 19.56994.1 | None found. The executable is still `app\Claude.exe` and the package still declares only the `claude` link |
| Codex desktop (Store) | 26.1218.5643.0 | 26.1218.6710.0 | Not found in the [changelog](https://learn.chatgpt.com/docs/changelog), of which one part was read only as a summary | None found. The executable is still `app\ChatGPT.exe` and the package still declares only the `codex` link |
| Antigravity App | 2.43.0 | 2.43.1 | [Changelog](https://antigravity.google/docs/changelog.md): the language menu is back for returning users | None found |
| Antigravity CLI (`agy`) | 1.6.3 | 1.6.4 | [Changelog](https://raw.githubusercontent.com/google-antigravity/antigravity-cli/main/CHANGELOG.md): fixes for a duplicate start at login on Windows, `/resume` and sign-in in `agy acp`; two new settings | None found |

Unchanged: Claude Code 2.1.356, Codex CLI 0.180.0, Antigravity IDE 2.10.0 and Node 26.15.1. `find_binary` resolves every installed client. Gemini CLI and Qwen are not installed, and `copilot` is still the VS Code shim. No duplicate of `claude` or `agy` was found on `PATH`.

Two Claude Desktop profiles opened from the installed Hub were running on 20.3155.2.0, each with its own `--user-data-dir`, and both folders were being written. With the owner's consent the other two desktop clients were started once from the source at `4e59708`, through `ProfileService.launch`, with new profiles in a temporary store and without signing in.

| Client | Version | Running detected after | Processes | Quit |
|---|---|---|---|---|
| Codex desktop (Store) | 26.1218.6710.0 | 6.0 s | 22 | 22.7 s |
| Antigravity App | 2.43.1 | 0.6 s | 8 | 1.8 s |

- Every `--user-data-dir` argument in the two process trees pointed to the temporary profile, and each client wrote files there.
- **Quit** ended every process of both profiles. Codex ends only at the second request, as before; the test waited 20 s before sending it, where Hub waits 8 s, so its time cannot be compared with the 13.0 s of 2026-12-23.
- No client or Hub process that was running before a launch ended during it, and no `CODEX_*` value was left in `HKCU\Environment`.
- After the launches the `claude` and `codex` links still belonged to the installed Hub, `chatgpt` had no default app, and the `antigravity` and `antigravity-ide` links pointed to the installed clients.
- The manifest of the Claude package describes a move of the normal data folder to `%LOCALAPPDATA%\Claude-Data`. On this PC that folder exists and is empty, and `%APPDATA%\Claude` is still in use. **Import settings from original…** did not look in the new folder; fixed later that day, see "Moved data folder of Claude Desktop" below.

Not tested: signing in to any client, a new Claude Desktop profile on this version, the import, sessions of the updated `agy` beyond `--version`, and the launches from the packaged EXE.

## Setup started as administrator on 2026-12-28

The owner ran the local setup built on 2026-12-26 (SHA-256 `443affaa...`) with **Run as administrator** on Windows 11 26300 and opened Hub from its last page. The installed EXE is identical to the built one (`1a2cdb45...`); the build has no recorded commit, and `main` had no code change after `894ff41`. A read-only recorder logged the processes with their elevation and RedirectionGuard setting.

| Process | Elevated | RedirectionGuard |
|---|---|---|
| Setup, both of its processes | Yes | Not readable from a normal process |
| Hub opened from the last page, both of its processes, started by `explorer.exe` | No | Off |

- The owner saw no administrator warning in that Hub, as expected. In this test the last page did not pass the rights of the setup on to Hub.
- The two Claude Desktop profiles opened from the earlier Hub stayed open. That Hub had already ended about 14 s before the setup processes were recorded, so this test does not show how the setup closes a running Hub.

Not tested: a setup started from an administrator terminal, a different administrator account, and a PC with User Account Control turned off.

## Moved data folder of Claude Desktop on 2026-12-28

The code of the installed package (Claude Desktop Store 20.3155.2.0) was read to see where the original app keeps its data on Windows. In this order it uses `%LOCALAPPDATA%\Claude-Data\<package family>` once the data has been moved there, `%LOCALAPPDATA%\Claude-Data` when `%APPDATA%` is on a network share, `%APPDATA%\Claude`, and the copy inside the package folder. Hub knew only the last two.

- **Changed.** The import from the original and the transfer to it now follow this order. A new folder counts only when it holds `claude_desktop_config.json` or the app's `ant-did` file, because `Claude-Data` can exist empty, as on this PC.
- Eight new test cases use synthetic folders. The four that involve `Claude-Data` with data fail on the code before the change; the four for the earlier layouts pass before and after. The full suite (433 passed, 8 skipped) and ruff passed on Windows with Python 3.12.
- On this PC, where the data has not been moved, the lookup still gives `%APPDATA%\Claude`. No file of Claude Desktop was changed.
- A backup of a transfer to the original made before the move names the old folder, so Hub refuses to restore it after the move. This follows from the code and was not tried.

Not tested: a real installation whose data has been moved, `%APPDATA%` on a network share, and the packaged EXE. The `Claude-3p` folder of third-party deployments is not searched.

## Developer profiles and third-party inference on 2027-01-01

The owner configured a local proxy (Node, `127.0.0.1:4000`, forwarding to a Qwen-compatible endpoint) to use other models from Claude Desktop in a new profile: developer mode with third-party inference, without an Anthropic sign-in. After that, every other Claude Desktop profile opened in developer mode with the same account.

Provider versions compared with 2026-12-28 on Windows 11 26300, read with `Get-AppxPackage`, `--version` and file version information:

| Client | Before | Now | Release notes | Effect on Hub |
|---|---|---|---|---|
| Claude Desktop (Store) | 20.3155.2.0 | 20.12914.0.0 | [Desktop changelog](https://claude.com/docs/cowork/claude-desktop-changelog), entry of 2026-12-31: bundled Claude Code 2.1.358 and many third-party inference management settings | Third-party inference mode bypasses the profile folder (below) |
| Codex desktop (Store) | 26.1218.6710.0 | 26.1218.14179.0, plus a new `OpenAI.CodexPrimaryRuntime` 26.1221.1159.0 package | No desktop entry found in the [changelog](https://learn.chatgpt.com/docs/changelog), which lists only CLI releases | Not checked beyond the version |
| Antigravity CLI (`agy`) | 1.6.4 | 1.6.7 | [Changelog](https://raw.githubusercontent.com/google-antigravity/antigravity-cli/main/CHANGELOG.md): sign-in fixes, `~/.gemini/config` handling, swarm and terminal fixes | None found: the executable name, the home variables and the credential selectors Hub removes are unchanged |

Unchanged: Claude Code 2.1.356, Codex CLI 0.180.0 (WinGet, still not on `PATH`), Antigravity IDE 2.10.0, Antigravity App 2.43.1 and Node 26.15.1. Gemini CLI and Qwen are not installed; `copilot` is still the VS Code shim. No duplicate CLI on `PATH`.

The third-party mode was verified on this PC, read-only, with the owner present:

- The developer profile's log shows `Opening 3P setup window` and `[custom-3p] deploymentMode written { mode: '3p' }`; the shared config `%LOCALAPPDATA%\Claude-3p\claude_desktop_config.json` holds `deploymentMode: 3p`.
- A Claude Desktop instance launched by Hub with the `--user-data-dir` of another profile ran every child process on `Claude-3p` instead, and its log says `user_data_location: 'third_party'`. The mode is per Windows account and ignores the profile folder, so Hub cannot isolate a third-party instance.
- No gateway variable was set in the user or machine environment, and no profile settings file carried the proxy: the convergence comes from the app alone. The Claude Code CLI profiles and the other clients are not affected.

**Changed.** A Claude Desktop profile can be marked developer in the editor (a `developer` column in the profile database, schema 4). While the shared config says `deploymentMode: 3p`, Hub refuses to open the unmarked Claude Desktop profiles, for both open and sign-in, and names the two ways out; marked profiles open and show a **Developer** badge and a `· developer` marker in the list. The detection reads the shared config of each platform: `%LOCALAPPDATA%\Claude-3p` on Windows, `~/Library/Application Support/Claude-3p` on macOS, `$XDG_CONFIG_HOME/Claude-3p` or `~/.config/Claude-3p` on Linux. A missing or unreadable config does not block. The profile editor scrolls when the window is too low for its fields.

Checks: seven new test cases (flag round-trip and limits, schema upgrade from version 3, detection values and per-platform paths, the launch gate for open and sign-in, the refusal message, the editor checkbox and the badge). Full suite on Windows: 440 passed, 8 skipped, ruff passed (Python 3.12). Ubuntu 24.04 in WSL: 435 passed, 13 skipped, ruff passed.

Not tested: the macOS and Linux config locations (implemented from the app's usual data folders), turning the mode off in the app and opening the other profiles again, a live launch of the marked profile from the packaged EXE, and the Codex desktop and runtime packages beyond their versions.

## Build number in the installer and the Hub window on 2027-01-01

**Changed.** The Windows installer carries a build number in its file name and version: `ai-profile-hub-VERSION-buildN-windows-x64-setup.exe`, version `VERSION.N` (shown under **Settings → Apps**). `N` is the git commit count at build time. `scripts/build.py` embeds `profile_switch/_build_info.py` (build number, short commit, dirty flag, build time) in the staging copy only — the source tree never carries it — and the Hub window shows `VERSION (build N, commit)` at the right of the status bar, with `-dirty` after the commit for a build made with uncommitted changes. Run from source, or built outside a git checkout, Hub shows the plain version. macOS and Linux installers keep `VERSION` (`pkgbuild --version` takes three numeric parts). A new `scripts/installer/build-installer.ps1` runs the build, keeps only the current installer in `setups/installers/` (older ones are deleted) and prints its SHA-256.

The label's text is its accessible name. An earlier `accessibleName` of "Version" made screen readers announce a generic label with no value, so it was removed; the test asserts the name is unset rather than querying `QAccessible`, which activates the accessibility bridge and roughly doubles the UI suite time.

Checks: seven new test cases (build-info embedding and the no-git fallback, the installer name and version with the build number, the version label text and its unset accessible name). Full suite on Windows: 447 passed, 8 skipped, ruff passed (Python 3.12). Ubuntu 24.04 in WSL: 442 passed, 13 skipped, ruff passed.

Build and install on this PC (Windows 11 26300, Python 3.12.10, PySide6 6.12.1, Nuitka 4.4.4, Inno Setup 6): `build-installer.ps1` built `ai-profile-hub-0.1.1-build129-windows-x64-setup.exe` (SHA-256 `DE917ACA7678D9699FFA93B2080D9EA0DFD310C084217F1182C4E187DAF5ACE7`) from the EXE in `setups/ai-profile-hub` (24,383,488 bytes, SHA-256 `FA6F9165AE06879978242E05B4235CABBE0CB228CD2BDC2C60316DB0FF177F3B`, commit `aa8ff97`, not dirty). The build printed the known `dumpbin` and missing `qpdf.dll` warnings and the notice that the Windows component notices were reviewed for Python 3.13.17, not the 3.12.10 of this `.venv` (a local-use build). `scripts/smoke_package.py` passed (evidence `dist/package-smoke/cd7e5ccbf210463db8330cbf1c621752/`). A silent per-user install (`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART`) placed an installed EXE with the same SHA-256, and the previous installer was removed from `setups/installers/`. Hub was opened through `explorer.exe` (not elevated), and UI Automation read the status-bar label as `0.1.1 (build 129, aa8ff97)`, confirming both the embedded build and that the version string is the accessible name. The 16 screenshots were recaptured with `capture_ui.py --variant all` (from source the label shows the plain version). The provider re-check at the start of this session found every client unchanged from the 2027-01-01 section above.

Not tested: the macOS and Linux installer naming (unchanged), a real package built from a dirty checkout or outside git, the Italian installer translation and SmartScreen, and the release-candidate workflow with the new naming.

## DevTools per Claude Desktop profile on 2027-01-01

**Changed.** A Claude Desktop profile has a **Developer tools (DevTools)** choice in the editor (a `devtools` column in the profile database, schema 5). Before each open, Hub writes `allowDevTools` (true or false) in `developer_settings.json` inside the profile's `claude-desktop` folder, keeping the file's other keys; a missing or corrupt file is replaced. Claude Desktop reads the file at startup, so the choice applies at the next open. The choice is separate from the developer (third-party inference) flag, which is unchanged. Profiles with the choice on show a **DevTools** badge and a `· DevTools` marker in the list.

Evidence on this PC, read-only: `developer_settings.json` holding `allowDevTools: true` exists both in `%LOCALAPPDATA%\Claude-3p` and in the `claude-desktop` folder of a Hub-launched profile, confirming that the app keeps the file in its data folder. Claude Desktop (Store) 20.12914.0.0 is unchanged from the 2027-01-01 section above; `find_binary` resolves it and the shared config still says `deploymentMode: 3p`.

Checks: five new test cases (schema upgrade from version 4, flag round-trip and limits, the file written at open with its other keys kept and no file for the Codex desktop, corrupt-file replacement, the editor checkbox with badge and list marker). Full suite on Windows: 452 passed (451 together, then the thousand-profile budget test alone), 8 skipped, 14 subtests; ruff passed.

Build and install on this PC (Windows 11 26300, Python 3.12.10, PySide6 6.12.1, Nuitka 4.4.4, Inno Setup 6): `scripts/build.py` built `ai-profile-hub-0.1.1-build131-windows-x64-setup.exe` (SHA-256 `BBBAC69B6098F8B7449AA7408BC623E84D6F88DA91373B0116E690B2F7B64967`) from the EXE in `setups/ai-profile-hub` (24,382,976 bytes, SHA-256 `6EAB5C7086B001BBEB45D356AA5EB8CB5435A175706C7E58AA6080739ADD8907`, commit `99ccb7b`, not dirty); the older build 129 installer was removed from `setups/installers/`. The build printed the known `dumpbin` and missing `qpdf.dll` warnings, the Nuitka 4.4.4 outdated notice, and the notice that the Windows component notices were reviewed for Python 3.13.17, not the 3.12.10 of this `.venv` (a local-use build). `scripts/smoke_package.py` passed (evidence `dist/package-smoke/5bf53ae92eed489a80d726ba7878c360/`). A silent per-user install (`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART`) placed an installed EXE with the same SHA-256, and Hub was opened through `explorer.exe` (not elevated); UI Automation read the status-bar label as `0.1.1 (build 131, 99ccb7b)`. The provider re-check before the build found every client unchanged from the 2027-01-01 section above (Claude 20.12914.0.0, Codex 26.1218.14179.0 with PrimaryRuntime 26.1221.1159.0, Antigravity App 2.43.1 and IDE 2.10.0, claude 2.1.356, agy 1.6.7, Node 26.15.1); `find_binary` resolves each desktop client.

Reinstall later on 2027-01-01, after the screenshots (`cabb90d`) and the SecondBrain managed-block refresh of `AGENTS.md` (`99b7892`): the app was rebuilt and reinstalled as `ai-profile-hub-0.1.1-build134-windows-x64-setup.exe` (SHA-256 `197C71DAFCFA97C3B67CDE238900EC0A20409CD6FF4E5732D0FAA882050D0D43`), EXE 24,382,976 bytes, SHA-256 `005BAC21C6203B718F259495D4EC99E3DAC99A0B9E655E9543013A19670AD70D`, commit `99b7892`, not dirty; the installed copy matches and UI Automation read `0.1.1 (build 134, 99b7892)`. Smoke evidence `dist/package-smoke/a58ecb121796488eb784a78b25ec2d27/`. An intermediate build 133 of `cabb90d` showed `-dirty` solely because the `AGENTS.md` refresh was still uncommitted; committing it (`99b7892`) gave the clean build 134. The application code is unchanged since `99ccb7b`, so builds 131, 133 and 134 carry the same DevTools feature.

Not tested: the live effect inside the app — the DevTools choice was not exercised inside a running client, because with third-party inference active account-wide a new instance reads the shared `Claude-3p` folder and the live launch needs the owner's approval (it pairs with the developer-gate live check); the Ubuntu WSL suite was not re-run this session; macOS and Linux. The packaged EXE was built, smoked and installed (above).

## Automatic third-party mode switch for Claude Desktop on 2027-01-01

**Changed.** When Hub opens a Claude Desktop profile it sets `deploymentMode` in the shared `Claude-3p/claude_desktop_config.json`: `3p` for a developer profile, `1p` for any other, keeping the file's other settings and replacing the file in one step. It writes only when the value must change and no Claude Desktop process is running. If the app runs in the other mode, Hub refuses to open either kind of profile and asks to quit Claude Desktop; sign-in keeps its earlier check, which lists the running processes. Without a readable shared config Hub writes nothing. This replaces the earlier block, which needed the mode turned off by hand.

Evidence on this PC: after the owner left third-party mode in Claude Desktop (Store) 20.12914.0.0, the app itself had written `deploymentMode: 1p`, and two Hub profiles ran as separate instances, each with its own `--user-data-dir`. The shared file is in the real `%LOCALAPPDATA%\Claude-3p`, not in the package's private copy, so Hub sees the same file as the app.

**DevTools choice, live.** With third-party mode off, a synthetic Claude Desktop profile in a temporary store was opened from source, without signing in. With the choice on, the file held `allowDevTools: true` and the app menu listed the Developer menu; after quitting and reopening with the choice off, the file held `false` and the Developer menu was gone. The DevTools window itself was not opened. Only the synthetic instance was quit. This closes the live check left open in the DevTools section above.

Suites: Windows 454 passed, 8 skipped (Python 3.12.10); Ubuntu 24.04 in WSL 449 passed, 13 skipped (Python 3.12.3), which also covers the DevTools change; ruff clean on both.

CI for the earlier pushes, read once: `ceeceb5`, `cabb90d`, `99b7892` and `1f5a5ff` passed Test and build and CodeQL. For `99ccb7b` CodeQL passed, but Test and build [53192078988](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53192078988) is marked failed: the Windows, Ubuntu and quality jobs passed and both macOS jobs were cancelled after 15 minutes because GitHub had no macOS runner free ("The job was not acquired by Runner of type hosted"). The same application code passed on macOS in the later runs.

Providers are unchanged since the previous section: Claude Desktop 20.12914.0.0, Codex 26.1218.14179.0 with PrimaryRuntime 26.1221.1159.0, Antigravity App 2.43.1 and IDE 2.10.0, `claude` 2.1.356, `agy` 1.6.7, Node 26.15.1. Only versions were compared.

Build and install on this PC: `scripts/build.py` built `ai-profile-hub-0.1.1-build136-windows-x64-setup.exe` (SHA-256 `2DF5D2E75A8A44CABB023046FC302028C5FA7C63CE35CDD9C880484A5A0BC95B`) from commit `560696f`, not dirty; EXE 24,385,536 bytes, SHA-256 `B52C52F3E38E4F2BACA2DE060B62D70F466C5707A1D77132FFD9EC7B3947C705`. `scripts/smoke_package.py` passed (evidence `dist/package-smoke/e6ed540985434d6c8758404d07b970ee/`). After a silent per-user install the installed EXE matched, the registered version was 0.1.1.136 and UI Automation read `0.1.1 (build 136, 560696f)`. The two running Claude Desktop instances stayed open.

The change was pushed to `main` as `8e3c0f1` on the owner's decision, before the live check below. For that commit CodeQL [53205484209](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53205484209) passed; Test and build [53205485647](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53205485647) was still running when last read.

Not tested: the mode switch in the running app, in either direction. It needs every Claude Desktop window closed, and this work ran inside one of them. After the install the shared file still had the app's own earlier write, so Hub had not switched the mode yet. The steps are in the [manual checklist](manual-qualification-checklist.md#developer-profiles-and-third-party-inference-claude-desktop). macOS and Linux file locations are still unverified.

## Client note, second Store identity and Pygments on 2027-01-01

**Client note.** When another client was chosen in the profile form, the box under **Client** kept its old height until Qt had passed the new one up through the layouts, so a frame drawn in between showed one line of a two-line note. The form settled right after; `new-claude-desktop-profile-dark.png` had caught that frame. The form now updates both layouts at once. The new test fails on the earlier code, and the screenshot was taken again. The other regenerated screenshots differed only in details of the run, such as the random folder name of the fixture, and were not replaced.

**Second Store identity of Claude Desktop.** The code of Claude Desktop lists two package families, `Claude_pzs8sxrjxfjjc` and `AnthropicPBC.Claude_fnn82j28hfe8t`. Detection, the start through Windows activation, and the search for the original's data now know both, the current one first. Activation uses the identity of the program that was detected and never falls back to the other one. Thirteen new test cases use synthetic names and folders. On this PC Hub still resolves Claude Desktop 20.12914.0.0 and its Start menu identity. Not tested: a real package with the second identity, which is not installed here.

**Pygments** moved from 2.21.0 to 2.21.1 (`requirements-dev.txt`), a bugfix release for slow or endless regular expressions in its lexers. It is a development dependency and is not in the package.

Suite on Windows (Python 3.12.10): 468 passed, 8 skipped, run as four groups at once and the thousand-profile budget test alone; ruff clean. An earlier partial run had one timeout of the Windows process list while the PC was at full load, on the old code too; the test passed in the full run. Ubuntu in WSL was not run again: CI covers it after the push. No package was built and the installed Hub is still build 136, without these changes.

CI of the earlier pushes: Test and build passed for `8e3c0f1` ([53205485647](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53205485647)) and for `7f3329b` ([53205742823](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53205742823)), all seven jobs.

## Codex runtime, `agy` and screen reader on 2027-01-01

**Codex desktop 26.1218.14179.0.** Started once from the source at `d9aeade`, through `ProfileService.launch`, with a new profile in a temporary store and without signing in, while the owner's own Codex windows were open.

- Hub resolves `app\ChatGPT.exe`. The profile was detected as running after 7.5 s; 12 new processes, `ChatGPT.exe` and `codex.exe`.
- All 11 `--user-data-dir` arguments pointed to the temporary profile. Its `codex` folder received the configuration, the databases and the plugins, and its `desktop` folder the browser data, so the `CODEX_*` variables and the argument are still honoured.
- **Quit** ended the whole process tree in 14.6 s at the first request. No other Codex or Claude process ended, and no `CODEX_*` value was left in `HKCU\Environment`.
- `OpenAI.CodexPrimaryRuntime` 26.1221.1159.0 is a framework package: no application of its own, only tools such as Git. It does not change the executable or the process names Hub looks for. Codex windows of the owner also run tools from `%USERPROFILE%\.cache\codex-runtimes`, a folder outside the profile and shared by all of them.

**`agy` 1.6.7.** With the environment Hub gives an Antigravity CLI profile and no sign-in, `agents`, `models` and `changelog` answered in about a second each. `models` asked for a sign-in, so the original's account was not reused. All new files were in the profile's `google-home\.gemini`; no file changed in the owner's `.gemini`, `agy` and `Antigravity` folders, and no process was left.

**Shared third-party folder.** Anthropic documents [the data folder](https://claude.com/docs/third-party/claude-desktop/data-storage) as `~/Library/Application Support/Claude-3p/` on macOS, `%LOCALAPPDATA%\Claude-3p\` on Windows and `~/.config/Claude-3p/` on Linux, the folders Hub uses. The page does not name the file that holds the mode, and nothing was tried on macOS or Linux. On some Windows versions before Windows 11 the Store app can keep the folder inside its `Packages` folder, where Hub does not look.

**Screen reader.** NVDA 2026.3.3, a portable copy from nvaccess.org with a valid signature, ran with a silent voice and its input/output log, in English. Hub ran from source with synthetic profiles; keys and clicks were sent by a script. The log shows what NVDA would speak.

| Step | Spoken |
|---|---|
| Profile list | "Profiles, table", then the profile name and row; each further row by name, then "Client available" |
| **More** | "More, button", then each of the four entries moved to, by name |
| Save without a name | The field with "Enter a name between 1 and 48 characters." as its description, then the same message again as an alert |
| **Client** field | Its name, its value and the note below it |
| Profile saved | "Profile saved. Open it to continue in the client.", once |
| Search without results | "No matching profiles. Try a different search or clear the filters.", once |
| Copy in Details | "Session folder copied.", once |

The form error is the only message heard twice. It was left as it is and recorded for a decision. Not tested: a person listening, the real voice and its interruptions, reading the whole path in Details, Narrator, and the packaged EXE.

## Form error read once, and build 141 on 2027-01-01

**Changed.** After a failed save the profile form announces the error only when the field at fault already has the focus or there is no such field. Otherwise moving the focus to the field is enough: NVDA read its description, which is the message, in the check above, and the announcement repeated it. A new test covers the three cases and fails on the earlier code. NVDA was not run again after the change.

Suite on Windows (Python 3.12.10): 469 passed, 8 skipped; ruff clean. CI of the earlier pushes: Test and build passed for `d9aeade` ([53208223863](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53208223863)) and `0fccb86` ([53208930326](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53208930326)). For `e56cb41` CodeQL and Test and build ([53209399952](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53209399952)) passed, read on 2027-01-02.

Build and install on this PC: `build-installer.ps1` built `ai-profile-hub-0.1.1-build141-windows-x64-setup.exe` (SHA-256 `8B416FCD0B5F5916CD05F5BAA9B985E799F525237F09AC995A6F92DFF2A554A8`) from commit `e56cb41`, not dirty; EXE 24,391,680 bytes, SHA-256 `872FC1A9D7A78334717174AA017EB5BFFD244B6F0C4796FF47C7F6BC990E304C`. The older build 136 installer was removed from `setups/installers/`. The build printed the known warnings: `dumpbin`, `qpdf.dll`, Nuitka 4.4.4 and the notices reviewed for Python 3.13.17. `scripts/smoke_package.py` passed (evidence `dist/package-smoke/60179a055b7f49389bc38ecfe3aceb98/`). After a silent per-user install the installed EXE matched, the registered version was 0.1.1.141, UI Automation read `0.1.1 (build 141, e56cb41)`, and Hub closed normally. No client was opened from this build.

## Code audit on 2027-01-02

**Changed.** Commit `85f5efe` fixes eleven defects found by reading the code; the "Fixed" list in the [changelog](../CHANGELOG.md) describes them. Each has a regression test except the release-candidate workflow, which now fetches the whole history for the build number.

**Checked with synthetic data only.** The failures of the Codex link fallback, the `config.toml` merge, unexpected `projects` data, the restore of a database in use, the newer schema number and the embedded Claude Code programs were reproduced on the earlier code. On this PC the process list also held six `claude.exe` processes of the Claude Code that Claude Desktop carries in the profile folders, which the earlier code took for the desktop app. No client was opened and no link was sent.

Suites: Windows (Python 3.12.10) 482 passed, 9 skipped; Ubuntu 24.04 in WSL 478 passed, 13 skipped; ruff clean. CI: CodeQL and Test and build passed for `97da9bb` ([53209713264](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53209713264)), `1cfb0c6` ([53209973402](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53209973402)) and `85f5efe` ([53215426973](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53215426973)), all seven jobs for the last one. No package was built for the audit. The installed Hub was then build 143 of `1cfb0c6`, without these fixes: its window showed `0.1.1 (build 143, 1cfb0c6)` and its EXE has SHA-256 `E3A3CA330548F45CFBF5C2624746B5684F3EA2B8FB2D13BE9C5474AAB190333F`, while Windows still listed version 0.1.1.141. How build 143 replaced build 141 was not recorded; its application code is the same.

Provider versions were unchanged: Claude Desktop 20.12914.0.0, Codex desktop 26.1218.14179.0 with PrimaryRuntime 26.1221.1159.0, Antigravity App 2.43.1 and IDE 2.10.0, `claude` 2.1.356 and `agy` 1.6.7. `gemini` and `qwen` were not found on `PATH`, and `copilot` was only the VS Code launcher without the CLI.

## Build 145 on 2027-01-02

Build and install on this PC: `build-installer.ps1` built `ai-profile-hub-0.1.1-build145-windows-x64-setup.exe` (SHA-256 `5B12DD91618F291DD43F56F897903F25614A2C0E10FF517BDAFBC6CE92CA24AE`) from commit `f626cc0`, not dirty; EXE 24,394,240 bytes, SHA-256 `2A409E0CC972EDEFE800D9EEAF3DF6186528C59F0DD26B58CF25D3474DF555E2`. It contains the audit fixes. The build printed the known `dumpbin`, `qpdf.dll` and Nuitka 4.4.4 warnings. `scripts/smoke_package.py` passed (evidence `dist/package-smoke/b8f905bdc8464e36bb5a319f323b538c/`).

- The first silent per-user install ran while Hub was open. The setup could not close it ("Some applications could not be shut down"), rolled back and ended with exit code 5; the installed EXE was unchanged. The cause was not looked into. Hub's window was idle, without a draft or a running operation.
- After a normal close of the Hub window the same install ended with exit code 0. The installed EXE matched, the registered version was 0.1.1.145, and the 21 Claude and Codex processes that were open kept running.
- Hub was opened again through `explorer.exe`. UI Automation read `0.1.1 (build 145, f626cc0)`, and the log shows that it receives the `claude` and `codex` links. Both belong to Hub in Windows; `chatgpt` has no default app.
- The registry read from a shell inside the packaged Claude Desktop showed no Codex entry, because the package has its own view of `HKCU`. Read through WMI (`StdRegProv`), which runs outside the package, the entry was there.

No client was opened from this build and no link was sent.

CI: CodeQL and Test and build passed for `f626cc0` ([53217017897](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53217017897)) and `2ee2f43` ([53218042997](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53218042997)). For `8904710` CodeQL passed and five of the seven jobs of [53218495663](https://github.com/dennidalpos/ai-profile-hub/actions/runs/53218495663) had passed when last read; the two macOS jobs were running or waiting for a runner. The last three commits change documentation only.

## Open checks on 2027-01-02

- Claude Desktop: the switch of the third-party mode in the running app, a real package with the second Store identity, and the import after the app has moved its data.
- Screen reader: NVDA after the change to the form error, the whole path in Details, a person listening, Narrator, the installed EXE, and VoiceOver on macOS.
- Accounts and browser: the sign-in returns of Google, of a connector and of Antigravity, and the removal of a Codex profile while Chrome runs its extension.
- The macOS and Linux locations of the shared `Claude-3p` folder, documented by Anthropic and not tried.
- From the code audit above: a real `codex://` link handed to the original Store app, a sign-in while only an editor extension runs Claude Code or Codex, and a run of the release-candidate workflow.
- Build 145: no client was opened from it yet, and the reason the silent setup could not close an open Hub is unknown.
- The two macOS jobs of Test and build for `8904710`.

The steps are in the [manual checklist](manual-qualification-checklist.md).
