# Manual qualification checklist

These checks need a real machine or account and cannot be automated. Record the edition, version, build, architecture and exact executable for each run, then add the result to [verification.md](verification.md).

## Clean Windows machine (Windows 10 minimum and a supported Windows 11 x64)
- [ ] Copy only `ai-profile-hub.exe` to a fresh Windows user profile without Python or Qt.
- [ ] Run `ai-profile-hub.exe --smoke-test` from PowerShell.
- [ ] Open the app normally, save a synthetic profile, close and reopen it.
- [ ] ARM64: test separately before claiming support.

## Claude Desktop with Google sign-in (test account)
- [ ] Record the Claude Desktop and browser versions.
- [ ] With default Claude Desktop running, confirm **Sign in** asks you to quit it.
- [ ] Quit it from the notification area, start **Sign in** from Hub and complete the Google browser return.
- [ ] If the default Claude window opens, complete the email code flow in the Hub-launched window.
- [ ] Reopen the same profile and confirm the account is retained.

## Codex Desktop sign-in link handler (test account)
- [ ] Record the Codex Desktop and browser versions.
- [ ] Start **Sign in** on a Codex Desktop profile and confirm Hub registers **AI Profile Hub Codex Links** and shows the Default apps hint.
- [ ] Assign the CODEX and CHATGPT link types to the Hub handler, finish the browser sign-in and confirm the Codex window of that profile comes forward.
- [ ] Confirm Hub removes the entry when the sign-in ends and record what Windows shows for the CODEX and CHATGPT choices afterwards.
- [ ] With a Hub entry still registered, click **Restore original link handlers** in Settings and confirm the Hub entries are gone and Windows Default apps opens with CLAUDE, CODEX and CHATGPT on the original apps.
- [ ] Confirm the Claude and Codex relay log events can be told apart.
- [ ] With Hub open, CODEX assigned to it and no Codex profile running, open a harmless `codex://` link: the original ChatGPT app opens, `codex-default-dispatched` is in the log and no `CODEX_*` value is left in `HKCU\Environment`.

## Codex browser extension (Windows, test accounts)
- [ ] With the Chrome plugin installed in two Codex profiles, open both and use the extension from each: record which profile reaches the browser.
- [ ] While the browser runs `extension-host.exe` from a profile, remove that profile in Hub: Hub deletes nothing and asks you to close all browser windows. Close them and remove the profile again: it succeeds and no `.deleting` folder is left.
- [ ] After that removal, start Hub from the Start menu, open another Codex profile that has the plugin and confirm the extension connects again, restarting the browser if it does not. An opened page is not enough: check that `%LOCALAPPDATA%\OpenAI\extension\com.openai.codexextension.json` names that profile and that the browser runs its `extension-host.exe`.

## Link handlers with several Hub windows (Windows)
Start Hub from the Start menu, not as administrator and not from the last page of the setup. The harmless probe is `Start-Process 'claude://claude.ai/new'`. Read the registry from a normal terminal: a shell inside the packaged Claude Desktop can show an older private copy.
- [ ] Open two Hub windows, close the first, wait five seconds and open the probe: the second window delivers it.
- [ ] With two windows open, choose **Restore original link handlers** in one and close the other: the Hub entries do not come back until Hub is started again.
- [ ] With Hub open, run `ai-profile-hub.exe --register-claude-links`, then close Hub: the entry is still registered. Remove it with `--unregister-claude-links`.

## Administrator warning (Windows)
- [ ] Start Hub with **Run as administrator**: the warning is visible on every page and Hub stays usable.
- [ ] Close it and open it from the Start menu: there is no warning.
- [ ] Run the setup with a double-click in Explorer and open Hub from its last page: record whether the warning appears. Then open a Codex profile that has the Chrome plugin: the log **Microsoft-Windows-Security-Mitigations/KernelMode** in Event Viewer has no new event 32 for `ChatGPT.exe`.
- [ ] Run the setup with **Run as administrator** and open Hub from its last page: there is no warning, because Hub starts without administrator rights.

## Interface
- [ ] In **New profile**, choose **Codex** and **ChatGPT desktop app**: the note under **Client** is shown in full. Choose **Codex CLI**: the space shrinks to one line.
- [ ] Open a desktop profile, then choose **More**, **Quit this profile's client**: **Launch requested** disappears from the window.
- [ ] In light and dark appearance, move through the list with the arrow keys and with Ctrl and the arrow keys: the accent bar marks the current row.
- [ ] Open **More** on a web, a terminal and a desktop profile: only the actions that apply are listed, and **Remove profile…** is last.
- [ ] Type a name in **New profile** and close the window: Hub asks before it discards the draft, and **Cancel** keeps it.
- [ ] Reduce the window until **Details** appears, open it and choose **Open profile** there.
- [ ] On a low or scaled screen, choose **More**, **Import settings from original…**: the whole warning can be read, scrolling if needed, and **I understand** and the buttons stay visible.
- [ ] With a screen reader, check the list, the **More** menu and the errors of the profile form. Save without a name twice: each time the error is read once.
- [ ] With a screen reader, save a profile, search for a name that does not exist and copy a path in Details: each outcome is spoken once, and the path is read in full.
- [ ] The version at the right of the status bar matches the installed build (**Settings → Apps** shows `VERSION.N`), and a screen reader reads the version string, not a generic label.
- [ ] Repeat on macOS and Linux: no text is cut off and the check boxes are visible. On Linux use a full desktop with the xcb plugin (`libxcb-cursor0`), not only WSL.
- [ ] On macOS, repeat the two screen reader checks with VoiceOver.

## Running client popup
- [ ] With a desktop client running, start **Sign in**, an import and an export in turn: each lists the process names and PIDs.
- [ ] Choose Cancel and confirm nothing is closed. Choose Yes and confirm only the listed processes close and the action continues or asks to start again.
- [ ] With the desktop app closed and a Claude Code or Codex session open in an editor extension, start **Sign in**: Hub does not list that session and does not ask to close it.

## Setup and release candidate
- [ ] With Hub open and idle, run the setup with `/VERYSILENT /SUPPRESSMSGBOXES /CLOSEAPPLICATIONS /LOG=FILE`: record the exit code and whether the setup closes Hub. Repeat with the normal setup window.
- [ ] Run the **Release candidate evidence** workflow: the Windows installer name carries the commit count as its build number, not 1.

## Second Store identity of Claude Desktop (Windows)
Only on a PC where `Get-AppxPackage AnthropicPBC.Claude` finds a package. Record its version.
- [ ] Hub detects Claude Desktop, a profile opens with its own data folder, and the import reads the data of the original app.

## Import after Claude Desktop has moved its data (Windows)
Only on a PC where `%LOCALAPPDATA%\Claude-Data` holds a folder whose name starts with `claude_` and is not empty. Record the Claude Desktop version.
- [ ] Close the original Claude Desktop and import its MCP servers and sessions into a Claude Desktop profile: they are those the original app shows now, not older ones left in `%APPDATA%\Claude`.
- [ ] Transfer an MCP server from a profile to the original: the original app shows it after a restart. Restore the backup: the server is gone.

## Developer profiles and third-party inference (Claude Desktop)
Record the Claude Desktop version. Third-party inference (developer mode) is shared by the whole operating-system user, so these checks need a real account and a local proxy or another provider.
- [ ] In a Claude Desktop profile, enable third-party inference with a local proxy: the app writes `deploymentMode: 3p` to the shared config (`%LOCALAPPDATA%\Claude-3p\claude_desktop_config.json` on Windows) and every Claude Desktop window, of any profile, opens on that one instance and account.
- [ ] In **New profile** choose **Claude Code** and **Claude Desktop**: the **Developer (third-party inference)** checkbox and its note appear; choose **Claude Code CLI**: they disappear. On a low window the form scrolls and **Save profile** stays reachable.
- [ ] Mark a Claude Desktop profile developer and save: it shows the **Developer** badge and the `· developer` marker in the list. With third-party inference on, open it: it starts.
- [ ] With the developer profile running, open and **Sign in** an unmarked Claude Desktop profile: both are refused, and the message asks you to quit Claude Desktop.
- [ ] Quit every Claude Desktop window and open the unmarked profile: the shared config holds `deploymentMode: 1p`, its other settings are kept, and the profile opens on its own data folder and account.
- [ ] With the unmarked profile running, open the developer profile: it is refused. Quit Claude Desktop and open it again: the shared config holds `deploymentMode: 3p` and the app uses the third-party setup.
- [ ] macOS and Linux: confirm the shared config location (`~/Library/Application Support/Claude-3p`, `$XDG_CONFIG_HOME/Claude-3p` or `~/.config/Claude-3p`) and the same block; the folders are documented by Anthropic but were not tried.

## Developer tools (DevTools) per profile (Claude Desktop)
Record the Claude Desktop version. These checks need third-party inference OFF: while it is on, every window reads the shared `Claude-3p` folder instead of the profile's.
- [ ] In **New profile** choose **Claude Code** and **Claude Desktop**: the **Developer tools (DevTools)** checkbox and its note appear; choose **Claude Code CLI**: they disappear.
- [ ] Turn the choice on and save: the profile shows the **DevTools** badge and the `· DevTools` marker in the list. Open it: `developer_settings.json` in the profile's `claude-desktop` folder holds `allowDevTools: true` and the app's developer tools open.
- [ ] Turn the choice off, save and reopen the profile: the file holds `allowDevTools: false` and the developer tools no longer open. Other keys of the file are kept.
- [ ] Change the choice inside a running app: Hub applies the profile's choice again at the next open.

## Import of an empty client database
- [ ] Close the client, import settings into a Codex profile and start it: the imported chats and memories appear after a restart.
- [ ] Keep the client open on its database and import: Hub asks to close the client instead of replacing the file.

## Antigravity
- [ ] Without the `RUNASADMIN` compatibility setting, launch a profile and confirm it starts.
- [ ] With the setting, confirm Hub shows the administrator-rights message instead of a raw Windows error.

## macOS and Linux
- [ ] Follow the README setup, run `run.sh --smoke-test` and the test suite.
- [ ] Launch a profile and confirm the dedicated data directory is used.
