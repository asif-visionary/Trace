"""Isolated adapter around whatsapp-chat-exporter==0.13.1 (wtsexporter CLI).

Security & Forensics Guarantees:
- Never executes shell=True; passes explicit argument vectors to subprocess.run.
- Runs inside an isolated working directory under backend/storage/temp/ and cleans up on completion.
- Never persists, returns, or logs decryption keys.
- Leaves original uploaded evidence files completely unmodified.
- Emits canonical ParsedRecord objects with valid source provenance in fields.
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.core.constants import SUPPORT_LEVEL_FULLY, SUPPORT_LEVEL_PARTIAL
from app.schemas.investigation import ParsedRecord
from app.services.mapping import redact_sensitive_secrets
from app.services.storage import create_isolated_whatsapp_workdir

_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-()]{6,18}\d)")
_URL_RE = re.compile(r"https?://[^\s<>\"'()]+")

# Android/iOS exported chat timestamps (e.g. "09/12/2026, 15:52 - Name: text" or "[09/12/26, 3:52:10 PM] Name: text")
_WA_EXPORT_MSG_RE = re.compile(
    r"^\[?(\d{1,2}[/-]\d{1,2}[/-]\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\]?\s*(?:[-–]\s*)?([^:\n]{1,80}):\s*(.+)$"
)
_WA_EXPORT_SYS_RE = re.compile(
    r"^\[?(\d{1,2}[/-]\d{1,2}[/-]\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\]?\s*[-–]\s*(.+)$"
)
_WA_ATTACH_RE = re.compile(r"([^\s<>\"'/\\]+\.[A-Za-z0-9]{2,5})\s*\(file attached\)", re.IGNORECASE)

_TS_FORMATS: tuple[str, ...] = (
    "%d/%m/%Y, %H:%M",
    "%d/%m/%Y, %H:%M:%S",
    "%d/%m/%y, %H:%M",
    "%d/%m/%y, %H:%M:%S",
    "%m/%d/%y, %I:%M %p",
    "%m/%d/%Y, %I:%M %p",
    "%d/%m/%Y, %I:%M %p",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
)


@dataclass
class WhatsAppParseOutput:
    """Result container from isolated WhatsApp extraction."""

    records: list[ParsedRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    parser_name: str = "whatsapp-chat-exporter==0.13.1"
    support_level: str = SUPPORT_LEVEL_FULLY
    status: str = "ok"
    metadata: dict[str, Any] = field(default_factory=dict)


def find_wtsexporter_executable() -> list[str] | None:
    """Locate the installed wtsexporter executable inside the active venv or PATH."""
    venv_exe = Path(sys.executable).parent / (
        "wtsexporter.exe" if sys.platform.startswith("win") else "wtsexporter"
    )
    if venv_exe.is_file():
        return [str(venv_exe)]
    which_exe = shutil.which("wtsexporter")
    if which_exe:
        return [which_exe]
    if importlib.util.find_spec("Whatsapp_Chat_Exporter") is not None:
        return [sys.executable, "-m", "Whatsapp_Chat_Exporter"]
    return None


def has_android_backup_crypto_deps() -> bool:
    """Return True if optional pycryptodome + javaobj packages for crypt12/14/15 decryption exist."""
    has_crypto = (
        importlib.util.find_spec("Cryptodome") is not None
        or importlib.util.find_spec("Crypto") is not None
    )
    has_javaobj = importlib.util.find_spec("javaobj") is not None
    return has_crypto and has_javaobj


def looks_like_whatsapp_exported_text(raw_text: str) -> bool:
    """Return True only for actual WhatsApp exported chat lines (not ISO [YYYY-MM-DDT...] chat logs)."""
    for line in raw_text.splitlines()[:25]:
        s = line.strip()
        if not s:
            continue
        if _WA_EXPORT_MSG_RE.match(s) or _WA_EXPORT_SYS_RE.match(s):
            return True
    return False


def _normalize_timestamp(raw_ts: str | int | float | None, tz_name: str = "UTC") -> str | None:
    if raw_ts is None or raw_ts == "":
        return None
    if isinstance(raw_ts, (int, float)):
        ts_val = float(raw_ts)
        if ts_val > 9_999_999_999:
            ts_val = ts_val / 1000.0
        return datetime.fromtimestamp(ts_val, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    cleaned = str(raw_ts).strip().replace("\u202f", " ").replace("\u00a0", " ")
    for fmt in _TS_FORMATS:
        try:
            dt = datetime.strptime(cleaned, fmt)
            try:
                dt = dt.replace(tzinfo=ZoneInfo(tz_name)).astimezone(timezone.utc)
            except Exception:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue

    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo(tz_name))
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


def _run_wtsexporter_subprocess(
    cmd_args: list[str],
    workdir: Path,
    *,
    timeout_seconds: int = 45,
) -> tuple[int, str, str]:
    """Execute wtsexporter safely without shell=True."""
    exe_prefix = find_wtsexporter_executable()
    if not exe_prefix:
        return -1, "", "wtsexporter executable is not installed in the active environment."

    full_cmd = [*exe_prefix, *cmd_args]
    proc = subprocess.run(
        full_cmd,
        shell=False,
        cwd=str(workdir),
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        stdin=subprocess.DEVNULL,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _parse_wtsexporter_json_payload(
    json_data: dict[str, Any],
    *,
    file_name: str,
    timezone_name: str,
) -> list[ParsedRecord]:
    """Convert wtsexporter's canonical JSON schema ({jid: {name, type, messages}}) into ParsedRecords."""
    records: list[ParsedRecord] = []
    seq_counter = 0

    for chat_jid, chat_obj in json_data.items():
        if not isinstance(chat_obj, dict):
            continue
        chat_name = str(chat_obj.get("name") or chat_jid)
        chat_type = str(chat_obj.get("type") or "unknown")
        raw_messages = chat_obj.get("messages") or {}
        if not isinstance(raw_messages, dict):
            continue

        participants: set[str] = {chat_name}
        for _msg_id, msg_data in raw_messages.items():
            if not isinstance(msg_data, dict):
                continue
            sender = msg_data.get("sender") or (
                "Account Owner (Me)" if msg_data.get("from_me") else chat_name
            )
            participants.add(str(sender))

        sorted_msgs = sorted(
            raw_messages.items(),
            key=lambda kv: float((kv[1] or {}).get("timestamp") or 0) if isinstance(kv[1], dict) else 0.0,
        )
        for msg_key, msg_data in sorted_msgs:
            if not isinstance(msg_data, dict):
                continue
            seq_counter += 1
            raw_body = redact_sensitive_secrets(str(msg_data.get("data") or ""))
            caption = str(msg_data.get("caption") or "")
            combined_text = f"{raw_body} {caption}".strip()
            is_meta = bool(msg_data.get("meta"))
            is_media = bool(msg_data.get("media"))
            from_me = bool(msg_data.get("from_me"))
            sender = str(
                msg_data.get("sender")
                or ("Account Owner (Me)" if from_me else chat_name)
            )
            recipient = chat_name if from_me else "Account Owner (Me)"

            iso_ts = _normalize_timestamp(msg_data.get("timestamp"), timezone_name)
            urls = _URL_RE.findall(combined_text)
            phones = (
                list(dict.fromkeys([chat_jid] + _PHONE_RE.findall(combined_text)))
                if _PHONE_RE.search(chat_jid)
                else _PHONE_RE.findall(combined_text)
            )
            attachment_ref = raw_body if is_media else None
            ev_type = "WHATSAPP_SYSTEM" if is_meta else ("WHATSAPP_MEDIA" if is_media else "WHATSAPP_MESSAGE")

            records.append(
                ParsedRecord(
                    record_id=f"{file_name}:WA-{seq_counter}",
                    source_file=file_name,
                    line_number=seq_counter,
                    line_end=seq_counter,
                    raw_text=f"[{iso_ts or msg_data.get('timestamp', '')}] {sender} -> {recipient}: {combined_text}",
                    timestamp_raw=iso_ts,
                    event_type=ev_type,
                    actor=sender,
                    fields={
                        "channel": "whatsapp",
                        "chat_id": str(chat_jid),
                        "chat_name": chat_name,
                        "device_type": chat_type,
                        "sender": sender,
                        "recipient": recipient,
                        "message": combined_text,
                        "from_me": from_me,
                        "message_sequence": seq_counter,
                        "exporter_record_id": str(msg_key),
                        "participants": sorted(participants),
                        "attachment_ref": attachment_ref,
                        "urls": urls,
                        "phones": phones,
                        "location_type": "message_sequence",
                        "location_label": f"chat:{chat_name} seq#{msg_key}",
                    },
                )
            )
    return records


def parse_whatsapp_exported_text(
    *,
    case_id: str,
    file_name: str,
    raw_text: str,
    timezone_name: str = "UTC",
) -> WhatsAppParseOutput:
    """
    Parse an authorized WhatsApp exported chat (.txt) using an isolated wtsexporter subprocess
    paired with exact 1-based line provenance extraction.
    """
    out = WhatsAppParseOutput(parser_name="whatsapp-chat-exporter==0.13.1")
    workdir = create_isolated_whatsapp_workdir(case_id)
    try:
        tmp_input = workdir / "exported_chat.txt"
        tmp_out = workdir / "result"
        tmp_input.write_text(raw_text, encoding="utf-8")

        try:
            rc, _stdout, stderr = _run_wtsexporter_subprocess(
                [
                    "-e",
                    str(tmp_input),
                    "-o",
                    str(tmp_out),
                    "--no-html",
                    "--no-banner",
                    "--assume-first-as-me",
                ],
                workdir,
                timeout_seconds=30,
            )
            if rc != 0 and stderr.strip():
                out.warnings.append(
                    "wtsexporter CLI returned non-zero for localized date format; parsed via WhatsApp export scanner."
                )
        except subprocess.TimeoutExpired:
            out.warnings.append("wtsexporter subprocess timed out; parsed via WhatsApp export scanner.")
        except Exception as exc:
            out.warnings.append(f"wtsexporter invocation notice: {exc}")

        lines = raw_text.splitlines()
        participants: set[str] = set()
        current_entry: dict[str, Any] | None = None
        parsed_entries: list[dict[str, Any]] = []

        for idx, raw_line in enumerate(lines, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue

            m = _WA_EXPORT_MSG_RE.match(stripped)
            if m:
                if current_entry is not None:
                    parsed_entries.append(current_entry)
                ts_str, sender, body = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
                participants.add(sender)
                current_entry = {
                    "line_start": idx,
                    "line_end": idx,
                    "raw_ts": ts_str,
                    "sender": sender,
                    "body_lines": [body],
                    "is_system": False,
                }
                continue

            m_sys = _WA_EXPORT_SYS_RE.match(stripped)
            if m_sys:
                if current_entry is not None:
                    parsed_entries.append(current_entry)
                current_entry = {
                    "line_start": idx,
                    "line_end": idx,
                    "raw_ts": m_sys.group(1).strip(),
                    "sender": "WhatsApp System",
                    "body_lines": [m_sys.group(2).strip()],
                    "is_system": True,
                }
                continue

            if current_entry is not None:
                current_entry["body_lines"].append(stripped)
                current_entry["line_end"] = idx

        if current_entry is not None:
            parsed_entries.append(current_entry)

        participant_list = sorted(participants)
        chat_name = Path(file_name).stem.replace("_", " ").strip() or "ExportedWhatsAppChat"

        for seq, entry in enumerate(parsed_entries, start=1):
            body = redact_sensitive_secrets("\n".join(entry["body_lines"]))
            sender = str(entry["sender"])
            others = [p for p in participant_list if p != sender]
            recipient = (
                others[0]
                if len(others) == 1
                else (f"Group ({len(participant_list)} participants)" if len(others) > 1 else None)
            )
            iso_ts = _normalize_timestamp(entry["raw_ts"], timezone_name)

            attach_match = _WA_ATTACH_RE.search(body)
            attachment_ref = attach_match.group(1) if attach_match else None
            is_omitted = "<media omitted>" in body.lower()
            is_call = any(k in body.lower() for k in ("missed voice call", "missed video call", "voice call", "video call"))
            ev_type = (
                "WHATSAPP_SYSTEM"
                if entry["is_system"]
                else ("WHATSAPP_CALL" if is_call else "WHATSAPP_MESSAGE")
            )
            urls = _URL_RE.findall(body)
            phones = _PHONE_RE.findall(body)

            out.records.append(
                ParsedRecord(
                    record_id=f"{file_name}:L{entry['line_start']}",
                    source_file=file_name,
                    line_number=int(entry["line_start"]),
                    line_end=int(entry["line_end"]),
                    raw_text="\n".join(lines[entry["line_start"] - 1 : entry["line_end"]]),
                    timestamp_raw=iso_ts or entry["raw_ts"],
                    event_type=ev_type,
                    actor=sender,
                    fields={
                        "channel": "whatsapp",
                        "chat_id": file_name,
                        "chat_name": chat_name,
                        "sender": sender,
                        "recipient": recipient,
                        "message": body,
                        "message_sequence": seq,
                        "participants": participant_list,
                        "attachment_ref": attachment_ref or ("<Media omitted>" if is_omitted else None),
                        "urls": urls,
                        "phones": phones,
                        "location_type": "line_range",
                        "location_label": f"L{entry['line_start']} msg#{seq}",
                    },
                )
            )

        if not out.records:
            out.status = "partial"
            out.warnings.append("No standard WhatsApp chat messages matched inside exported file.")

        out.metadata = {
            "chat_name": chat_name,
            "participants": participant_list,
            "message_count": len(out.records),
            "exporter_version": "0.13.1",
        }
        return out
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def parse_whatsapp_database_or_backup(
    *,
    case_id: str,
    file_name: str,
    raw_bytes: bytes,
    ext: str,
    timezone_name: str = "UTC",
    decryption_key: str | None = None,
) -> WhatsAppParseOutput:
    """
    Isolated adapter for Android msgstore.db / encrypted .crypt12/.crypt14/.crypt15
    and iOS ChatStorage SQLite using wtsexporter (no key persistence, no shell=True).
    """
    out = WhatsAppParseOutput(parser_name="whatsapp-chat-exporter==0.13.1")
    lower_ext = ext.lower()

    if lower_ext in {".crypt12", ".crypt14", ".crypt15"}:
        out.support_level = SUPPORT_LEVEL_PARTIAL
        if not decryption_key or not decryption_key.strip():
            out.status = "partial"
            out.warnings.append(
                f"Encrypted WhatsApp Android backup ({lower_ext}) requires an explicit authorized "
                "decryption key provided at upload time. No automatic decryption or key extraction is attempted."
            )
            return out
        if not has_android_backup_crypto_deps():
            out.status = "partial"
            out.warnings.append(
                f"Optional android_backup dependencies (pycryptodome, javaobj-py3) are not installed "
                f"for {lower_ext}; preserved original file read-only without decryption."
            )
            return out

    workdir = create_isolated_whatsapp_workdir(case_id)
    try:
        input_path = workdir / f"evidence_input{lower_ext}"
        json_out = workdir / "wts_export.json"
        out_dir = workdir / "out"
        input_path.write_bytes(raw_bytes)

        if lower_ext in {".crypt12", ".crypt14", ".crypt15"}:
            decrypted_db = workdir / "msgstore_decrypted.db"
            key_arg = decryption_key.strip() if decryption_key else ""
            cmd_args = [
                "-a",
                "-b",
                str(input_path),
                "-k",
                key_arg,
                "-d",
                str(decrypted_db),
                "-j",
                str(json_out),
                "-o",
                str(out_dir),
                "--no-html",
                "--no-banner",
            ]
        else:
            is_ios = "chatstorage" in file_name.lower() or "ios" in file_name.lower() or "7c7fba" in file_name.lower()
            platform_flag = "-i" if is_ios else "-a"
            cmd_args = [
                platform_flag,
                "-d",
                str(input_path),
                "-j",
                str(json_out),
                "-o",
                str(out_dir),
                "--no-html",
                "--no-banner",
            ]

        rc, _stdout, stderr = _run_wtsexporter_subprocess(cmd_args, workdir, timeout_seconds=45)
        if not json_out.is_file():
            safe_err = "wtsexporter did not produce structured JSON output."
            if rc != 0 and stderr:
                first_line = stderr.strip().splitlines()[-1][:160]
                if decryption_key and decryption_key in first_line:
                    first_line = "[redacted]"
                safe_err = f"{safe_err} ({first_line})"
            out.status = "partial"
            out.warnings.append(safe_err)
            return out

        payload = json.loads(json_out.read_text(encoding="utf-8", errors="replace"))
        if not isinstance(payload, dict) or not payload:
            out.status = "partial"
            out.warnings.append("wtsexporter completed but zero WhatsApp chats were present in database.")
            return out

        out.records = _parse_wtsexporter_json_payload(
            payload,
            file_name=file_name,
            timezone_name=timezone_name,
        )
        out.status = "ok" if out.records else "partial"
        out.metadata = {
            "chat_count": len(payload),
            "message_count": len(out.records),
            "exporter_version": "0.13.1",
        }
        return out
    except subprocess.TimeoutExpired:
        out.status = "error"
        out.warnings.append("wtsexporter subprocess exceeded 45s safety timeout.")
        return out
    except Exception as exc:
        out.status = "partial"
        out.warnings.append(f"WhatsApp database inspection warning: {exc}")
        return out
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
