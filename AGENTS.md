## Git workflow (push policy)

- The repository owner is an admin and changes are verified locally before any push. When a push is authorized, push directly to `main` and do not open a pull request. This applies only to pushes the user has authorized; it does not authorize committing or pushing on its own. If anything is unclear (failed checks, unexpected remote state, protected-branch rejection), stop and ask.

## Provider app updates

Hub launches, isolates and reads the data of third-party clients, so a provider update can change its behavior without any change in this repository.

- At the start of a session, and before any release or any claim in `docs/verification.md`, compare the installed provider apps with the versions last recorded there: desktop agents (Claude Desktop, Codex, Antigravity), CLIs (`claude`, `codex`, `gemini`, `agy`, `copilot`, `qwen`) and the runtimes they depend on. On Windows read Store packages with `Get-AppxPackage`, executables with `--version` or file version info, and note every duplicate install of the same CLI found on `PATH`.
- For each client whose version changed, read its release notes or changelog and check the surfaces Hub depends on: executable and package layout, environment variables (`CODEX_HOME`, `CODEX_SQLITE_HOME`, `CODEX_ELECTRON_USER_DATA_PATH`, `CLAUDE_CONFIG_DIR`), the `--user-data-dir` argument, protocol handlers and sign-in return, config and data folder layout used by import and export, process names used by detection and Quit, and CLI flags and output.
- Verify behavior on this machine, not only the version number: resolve each client with Hub's own `find_binary`, confirm that a Hub-launched instance still honors its separate data directory, and check the registered link handlers. Never read or print credentials, tokens or account data.
- Report each change as: client, old and new version, what changed, whether Hub is affected and the evidence. Record confirmed breaking changes as a SecondBrain task and a durable decision, update the tests and the version notes in `docs/verification.md` when behavior changes, and say plainly which clients were not checked.

<!-- secondbrain:begin -->
<!-- secondbrain:directive-version: v1-1a9bf2a62ec06c63 -->
## SecondBrain

The private context, decisions and tasks for linked repositories live in SecondBrain, outside their checkouts. Apply the repository workflow below when working in a linked checkout.

- At the start of a session run `sb context` (MCP tool `get_context`) and work from it.
- Run `sb start` to check recorded checkouts, refresh managed agent files and see which SecondBrain build is running.
- When asked to run `sb start` in chat, include the full result in the first reply after execution, even in a new session. Use bullet lists for the executable and PATH status, repository, context and tasks, instruction alignment, MCP configuration, health findings, all suggested next steps and every command shown. Put a brief description and an example beside each command and parameter. State when no issues are reported and distinguish MCP configuration from runtime verification.
- When asked to onboard a repository with missing or empty context, read `sb guide onboarding` or call `get_guide` with topic `onboarding`. Inspect the checkout and save the verified starting context in the private dossier.
- When asked to work through tasks in the current chat, read `sb guide chat` or call `get_guide` with topic `chat`.
- Track work with `sb task add`, `sb task list` and `sb task done` (MCP task tools).
- When more than one reasonable scenario exists, interview the user before acting, using the client's structured question tool (function calling or tool use, such as AskUserQuestion). Offer two or three concrete options with their trade-offs and a recommendation. Never choose silently.
- After the initial request, resolve the scope, acceptance and actions that require permission before starting or claiming a task. Keep the interview open until the user answers every outstanding question. Ask only for answers or authorizations that are still missing. Save the confirmed handoff with `sb task prepare` or MCP `prepare_task` before execution.
- Do not drift from the stated intent on your own initiative. Before adding scope, changing approach or touching files or systems the request did not name, stop, ask and propose alternatives.
- Before adding or updating a dependency, framework or runtime, check that it is still maintained and prefer an active LTS release over an end-of-life or unmaintained one; check the project's own release or support policy, not memory. When the checkout already relies on an obsolete library, runtime or framework, propose a modern, supported alternative with its trade-offs even when the request did not ask for it, and let the user decide before changing the stack. Record it with `sb finding add` when it does not block the current task.
- Collect authorizations before a task starts, not during it, so unattended work is not interrupted: push or commit, network or installs, deleting or overwriting data, spending money, secrets or accounts, external services. Ask once, up front, and record the answer in the task handoff (`sb task prepare`) or in the chat.
- Without a structured question tool, ask in plain text with numbered options and wait. In an unattended run with nobody to answer, do not guess: mark the task `--needs-user` and record what is missing.
- Record durable decisions with `sb decide "..."` and keep the current state with `sb context --set`.
- Sign every SecondBrain write with your identity using `--by` (CLI) or `by`/`author` (MCP): for AI agents use `<provider> -> <model>` when known (for example `anthropic -> sonnet 5.6`).
- Never copy dossier content into the repository.
<!-- secondbrain:end -->
