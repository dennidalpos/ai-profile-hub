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

The Qt advisories fixed in 6.12.1 were read on 2026-12-07 from the [Qt wiki list of known vulnerabilities](https://wiki.qt.io/List_of_known_vulnerabilities_in_Qt_products), last edited 2026-11-11. The official qt.io advisory index returned 404, so these entries were not cross-checked there. Affecting 6.12.0: CVE-2026-110944 (QHttpServer), CVE-2026-114366 (QWebSocket), CVE-2026-111487 (Qt3D assimp plugin), CVE-2026-100140 (Qt5Compat XML parser) and CVE-2026-105924 (QCborValue to JSON in QtCore). CVE-2026-116337 (QtNetwork HTTP response handling) is listed as fixed in 6.12.1, with an ambiguous affected range. Hub ships only Core, Gui, Network and Widgets with the platforms and styles plugins (`scripts/pysidedeploy.spec`). From QtNetwork it uses only `QLocalServer` and `QLocalSocket`, and it has no QCbor, QJson, `QNetworkAccessManager`, QWebSocket, QHttpServer, Qt3D or Qt5Compat code, so none of these entries reaches Hub's code paths. The 6.12.1 build includes the fixes regardless. The wiki lists no advisory for the bundled libpng, FreeType, HarfBuzz, PCRE2, libtiff, libwebp, libjpeg-turbo or MD4C in this window. Native macOS and Linux packages were not rebuilt here.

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
