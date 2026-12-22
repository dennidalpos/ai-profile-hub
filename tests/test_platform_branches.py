"""Windows branches of platform_tools, exercised on every platform with mocked system calls."""

import os
import subprocess
from unittest.mock import Mock, patch

import pytest

from profile_switch import platform_tools


@pytest.fixture
def win32():
    with (patch.object(platform_tools.sys, "platform", "win32"),
          patch.object(subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True)):
        yield


def test_windows_user_sid_accepts_only_a_well_formed_sid():
    platform_tools.windows_user_sid.cache_clear()
    with patch.object(platform_tools, "powershell", return_value=" S-1-5-21-1-2-3-1001\n"):
        assert platform_tools.windows_user_sid() == "S-1-5-21-1-2-3-1001"
    platform_tools.windows_user_sid.cache_clear()
    with patch.object(platform_tools, "powershell", return_value="not a sid"):
        with pytest.raises(OSError, match="Windows user"):
            platform_tools.windows_user_sid()
    platform_tools.windows_user_sid.cache_clear()


@pytest.mark.parametrize("opened, read, value, expected", [
    (1, 1, 1, True), (1, 1, 0, False), (1, 0, 1, False), (0, 0, 0, False)])
def test_elevation_is_read_from_the_process_token(win32, opened, read, value, expected):
    def get_information(_token, information_class, elevated, _length, _size):
        assert information_class == 20  # TokenElevation
        elevated._obj.value = value
        return read

    kernel, advapi = Mock(), Mock()
    advapi.OpenProcessToken.return_value = opened
    advapi.GetTokenInformation.side_effect = get_information
    with patch("ctypes.WinDLL", create=True, side_effect=lambda name: {"kernel32": kernel, "advapi32": advapi}[name]):
        assert platform_tools.is_elevated() is expected
    assert kernel.CloseHandle.call_count == opened


def test_a_failed_elevation_check_reports_not_elevated(win32):
    with patch("ctypes.WinDLL", create=True, side_effect=OSError("unavailable")):
        assert platform_tools.is_elevated() is False


def test_elevation_is_only_checked_on_windows():
    with (patch.object(platform_tools.sys, "platform", "linux"),
          patch("ctypes.WinDLL", create=True) as load):
        assert platform_tools.is_elevated() is False
    load.assert_not_called()


def test_windows_process_listings_are_parsed(win32):
    with patch.object(platform_tools, "powershell", return_value="1\tClaude.exe\r\nbad line\r\nx\tNope\r\n2\tCodex.exe\r\n"):
        assert platform_tools.desktop_processes() == [(1, "Claude.exe", ""), (2, "Codex.exe", "")]
    with patch.object(platform_tools, "powershell", return_value="cmd one\ncmd two") as run:
        assert platform_tools.process_arguments() == "cmd one\ncmd two"
    assert "Win32_Process" in run.call_args.args[0]


def test_terminate_processes_uses_taskkill_on_windows_and_skips_self(win32):
    calls = []
    states = iter([[(5, "", "")], []])
    with (patch.object(platform_tools.subprocess, "run", side_effect=lambda cmd, **kw: calls.append(cmd)),
          patch.object(platform_tools, "desktop_processes", side_effect=lambda: next(states)),
          patch.object(platform_tools.time, "sleep")):
        assert platform_tools.terminate_processes([5, os.getpid()], wait=5) == []
    assert calls == [[str(platform_tools.windows_system_program("taskkill.exe")), "/PID", "5", "/T", "/F"]]


def test_windows_system_programs_are_started_by_full_path(monkeypatch, tmp_path):
    monkeypatch.setenv("WINDIR", str(tmp_path))
    assert platform_tools.windows_system_program("taskkill.exe") == tmp_path / "System32" / "taskkill.exe"
    assert platform_tools.windows_powershell() == tmp_path / "System32/WindowsPowerShell/v1.0/powershell.exe"
    calls = []
    with (patch.object(platform_tools, "windows_user_sid", return_value="S-1-5-21-1-2-3-1001"),
          patch.object(platform_tools, "windows_directory_sddl", return_value="D:P(A;OICI;FA;;;SY)"),
          patch.object(platform_tools.subprocess, "CREATE_NO_WINDOW", 0, create=True),
          patch.object(platform_tools.subprocess, "run", side_effect=lambda cmd, **kw: calls.append(cmd))):
        assert platform_tools.repair_windows_private_directory(tmp_path / "profile")
    assert calls[0][0] == str(tmp_path / "System32" / "icacls.exe")


@pytest.mark.skipif(os.name == "nt", reason="POSIX signals")
def test_terminate_processes_escalates_to_sigkill_on_posix():
    sent = []
    clock = iter(float(tick) for tick in range(1000))
    with (patch.object(platform_tools.os, "kill", side_effect=lambda pid, sig: sent.append((pid, sig))),
          patch.object(platform_tools, "desktop_processes", return_value=[(9, "", "")]),
          patch.object(platform_tools.time, "monotonic", side_effect=lambda: next(clock)),
          patch.object(platform_tools.time, "sleep")):
        assert platform_tools.terminate_processes([9], wait=6) == [9]
    assert sent[0] == (9, platform_tools.signal.SIGTERM)
    assert (9, platform_tools.signal.SIGKILL) in sent
