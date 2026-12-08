# AI Profile Hub

![AI Profile Hub in Dark appearance with six work and personal profiles. The two Codex profiles are selected.](docs/screenshots/profiles-dark.png)

Desktop launcher for **Windows, macOS and Linux** that saves and reopens work and personal profiles for Claude Code, Codex and Antigravity / Gemini.

## Purpose

Keep several accounts of the same AI client side by side. Each profile owns a folder, so sessions, settings and sign-in stay apart from your original client and from other profiles. Hub starts the chosen web, terminal or desktop client with that folder; you sign in and confirm the account in the client. Existing settings and history can be copied into a profile, additively and with a backup. Account isolation is not guaranteed by the providers, so always verify the account in each client.

## Requirements

- Windows 10 version 1809 or later (x64), macOS 14.4 or later, or 64-bit Linux with glibc 2.34 or later (Qt 6.12 baseline; see [verification](docs/verification.md)).
- Python 3.11 or later to run from source.
- Chrome or Chromium for web profiles, or the provider's installed client for terminal and desktop profiles.

## First setup

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\run.cmd
```

On macOS and Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./run.sh
```

The Windows standalone EXE is not code-signed: SmartScreen or Defender may warn (see [REFERENCE.md](REFERENCE.md#windows-defender-and-smartscreen)).

## Usage

1. **Profiles → New profile**: pick a product and client, name it (for example **Work**).
2. Select it and choose **Open profile** (desktop or terminal clients: **Sign in**), then check the account in the client.
3. Reopen it from Hub later to confirm it kept that account. Use **More → Import settings from original…** to bring over MCP servers, settings and history.

For a work and personal pair, follow [the two-profiles guide](docs/two-profiles.md). Clients, per-client limits and Windows sign-in handlers are in [REFERENCE.md](REFERENCE.md).

## Build and test

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
.\setup.cmd                                   # package and installers (setup.sh on macOS and Linux)
.\.venv\Scripts\python scripts\smoke_package.py
```

## Documentation and security

[Full reference](REFERENCE.md) · [Verification status](docs/verification.md) · [Updates](docs/updates.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Issues](https://github.com/dennidalpos/ai-profile-hub/issues) · [Security policy](SECURITY.md) · [License](LICENSE) (MIT; [third-party notices](THIRD_PARTY_NOTICES.md)).
