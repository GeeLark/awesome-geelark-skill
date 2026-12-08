#!/usr/bin/env python3
"""CLI-backed ADB bridge; keeps connection secrets out of tool output and files.

Does not boot, stop, create phones or navigate apps. GeeLark management belongs
to geelark-cli. Use connect only for an explicitly selected running phone.
"""

from dataclasses import dataclass

import argparse
import ipaddress
import json
import shutil
import subprocess
import time


class ConnectionError(RuntimeError):
    """Sanitized diagnostic: never attach subprocess output or command args."""


def _run(args, timeout=25, *, private_input=None):
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=timeout,
            stdin=subprocess.DEVNULL if private_input is None else None,
            input=private_input,
        )
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        raise ConnectionError("Command unavailable or timed out; raw output withheld") from None
    if result.returncode != 0:
        raise ConnectionError("Command failed; raw output withheld")
    return result.stdout


def cli_json(args, timeout=25):
    """Return CLI data in memory. Callers must not print raw credential/URL data.

    CLI exit status alone is insufficient: business failures can exit zero.
    No automatic retries, API fallback or credential configuration changes.
    """
    binary = shutil.which("geelark-cli")
    if not binary:
        raise ConnectionError("geelark-cli not found in PATH")
    raw = _run([binary, *args, "--format", "json"], timeout)
    try:
        envelope = json.loads(raw)
    except ValueError:
        raise ConnectionError("CLI returned invalid JSON; raw output withheld") from None
    if not isinstance(envelope, dict) or type(envelope.get("code")) is not int:
        raise ConnectionError("CLI response has no numeric business code")
    if envelope["code"] != 0:
        raise ConnectionError(f"CLI business error code={envelope['code']}")
    data = envelope.get("data")
    if isinstance(data, dict) and (data.get("failAmount") or data.get("failDetails")):
        raise ConnectionError("CLI reported per-phone failures; raw details withheld")
    if isinstance(data, dict):
        for field in ("items", "successDetails"):
            for row in data.get(field, []) or []:
                if isinstance(row, dict) and "code" in row and (
                    type(row["code"]) is not int or row["code"] != 0
                ):
                    raise ConnectionError("CLI reported an item failure; raw details withheld")
    return data


def _one_phone(data, phone_id, field):
    rows = data.get(field) if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ConnectionError("Unexpected per-phone response schema")
    matched = [row for row in rows if isinstance(row, dict) and row.get("id") == phone_id]
    if len(matched) != 1:
        raise ConnectionError("Response must match the selected phone exactly once")
    row = matched[0]
    if "code" in row and (type(row["code"]) is not int or row["code"] != 0):
        raise ConnectionError("Selected phone returned an error")
    return row


@dataclass(frozen=True)
class _ReadyReceipt:
    phone_id: str
    checked: float


def _wait_running(phone_id, timeout=90):
    """Wait only for the CLI's starting state; never boot a stopped phone."""
    if not 0 <= timeout <= 180:
        raise ConnectionError("Readiness timeout must be between 0 and 180 seconds")
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        asked = time.monotonic()
        data = cli_json(["phone", "status", "--ids", phone_id],
                        timeout=max(1, min(25, remaining)))
        row = _one_phone(data, phone_id, "successDetails")
        status = row.get("status")
        if type(status) is int and status == 0:
            return _ReadyReceipt(phone_id, asked)
        if type(status) is not int or status != 1:
            raise ConnectionError("Selected phone is not confirmed running; check CLI status")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ConnectionError("Phone is still starting; readiness wait timed out")
        time.sleep(min(3, remaining))


def connect_phone(phone_id, *, refresh_adb=False, wait_ready=90, recent_ready=None):
    """Authenticate one running phone and return only non-secret target metadata.

    refresh_adb=True enables/refreshes ADB once; use after ADB is known to be
    disabled or one connection failure, within the authorized operation scope.
    Default mode reads existing connection info without changing ADB settings.
    """
    if not isinstance(phone_id, str) or not phone_id.strip() or "," in phone_id:
        raise ConnectionError("Select exactly one nonempty phone ID")
    adb = shutil.which("adb")
    if not adb:
        raise ConnectionError("adb not found in PATH")
    if recent_ready is not None and (not isinstance(recent_ready, _ReadyReceipt)
                                     or recent_ready.phone_id != phone_id):
        raise ConnectionError("Readiness receipt belongs to another phone or is invalid")
    if recent_ready is None or not 0 <= time.monotonic() - recent_ready.checked <= 5:
        _wait_running(phone_id, wait_ready)
    if refresh_adb:
        cli_json(["phone", "adb", "set-status", "--ids", phone_id, "--open"])
        time.sleep(3)  # CLI documents a short ADB provisioning delay.
    row = _one_phone(cli_json(["phone", "adb", "get-info", "--ids", phone_id]),
                     phone_id, "items")
    try:
        host = row.get("ip")
        if not isinstance(host, str) or "%" in host:
            raise ValueError
        ip = str(ipaddress.ip_address(host))
        port = int(row.get("port", 0))
    except (ValueError, TypeError):
        raise ConnectionError("Invalid ADB endpoint") from None
    if not 1 <= port <= 65535:
        raise ConnectionError("Invalid ADB port")
    secret = row.get("pwd")
    if not isinstance(secret, str) or not secret or any(c in secret for c in "\r\n\0"):
        raise ConnectionError("Missing ADB connection code")
    serial = f"[{ip}]:{port}" if ":" in ip else f"{ip}:{port}"
    try:
        output = _run([adb, "connect", serial]).lower()
        if not any(word in output for word in ("connected to", "already connected")):
            raise ConnectionError("ADB transport connection failed")
        try:
            # Keep the code out of host argv. Pass it as one literal argument on Android.
            _run([adb, "-s", serial, "shell", "-T", "-e", "none",
                  'IFS= read -r code && glogin "$code"'], private_input=secret + "\n")
        except ConnectionError:
            raise ConnectionError(
                "ADB glogin failed; check authorization before using --refresh-adb"
            ) from None
        if _run([adb, "-s", serial, "get-state"]).strip() != "device":
            raise ConnectionError("ADB target is not in device state")
        # Transport readiness alone does not prove glogin authorized shell use.
        marker = "geelark_cli_bridge_ready"
        if _run([adb, "-s", serial, "shell", "echo", marker]).strip() != marker:
            raise ConnectionError("Authenticated ADB shell probe failed")
    finally:
        row.pop("pwd", None)
        secret = None
    return {"phone_id": phone_id, "adb_target": serial, "ip": ip, "port": str(port),
            "connected": True, "glogin_secret_persisted": False, "backend": "geelark-cli"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    connect = sub.add_parser("connect", help="Authenticate an explicitly selected running phone")
    connect.add_argument("phone_id")
    connect.add_argument("--refresh-adb", action="store_true",
                         help="Enable or refresh ADB only with authorization for this device")
    connect.add_argument("--wait-ready", type=int, default=90,
                         help="Wait for an already-starting phone, 0-180 seconds (default 90)")
    args = parser.parse_args()
    try:
        result = connect_phone(args.phone_id, refresh_adb=args.refresh_adb,
                               wait_ready=args.wait_ready)
        print(json.dumps({"connected": result["connected"], "backend": result["backend"]}))
        return 0
    except ConnectionError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
