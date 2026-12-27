"""Extended offline parsers for XLSX, PDF, DOCX, Images (EXIF), Chrome/Firefox SQLite, and PCAP/PCAPNG."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.constants import SUPPORT_LEVEL_FULLY, SUPPORT_LEVEL_PARTIAL, SUPPORT_LEVEL_UNSUPPORTED
from app.schemas.investigation import ParsedRecord
from app.services.capabilities import is_ocr_available
from app.services.mapping import redact_sensitive_secrets

_CHROMIUM_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
_IGNORED_SENSITIVE_SQLITE_TABLES: set[str] = {
    "cookies",
    "moz_cookies",
    "logins",
    "moz_logins",
    "credit_cards",
    "autofill",
    "token_service",
}


def _safe_utc_from_chrome_us(chrome_us: Any) -> str | None:
    try:
        val = int(chrome_us)
        if val <= 0:
            return None
        dt = _CHROMIUM_EPOCH + timedelta(microseconds=val)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OverflowError):
        return None


def _safe_utc_from_firefox_us(prtime_us: Any) -> str | None:
    try:
        val = int(prtime_us)
        if val <= 0:
            return None
        dt = datetime.fromtimestamp(val / 1_000_000.0, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OverflowError):
        return None


def parse_xlsx_file(
    file_path: Path,
) -> tuple[list[ParsedRecord], list[str], str, list[str], dict[str, Any]]:
    """Parse an XLSX workbook via openpyxl in read-only data_only mode."""
    import openpyxl

    warnings: list[str] = []
    records: list[ParsedRecord] = []
    raw_lines: list[str] = []
    meta: dict[str, Any] = {"sheets": []}

    try:
        wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    except Exception as exc:
        return [], [f"[XLSX Error] Unable to open workbook: {exc}"], "error", [f"XLSX parse failed: {exc}"], meta

    try:
        for sheet_name in wb.sheetnames:
            meta["sheets"].append(sheet_name)
            ws = wb[sheet_name]
            rows_iter = ws.iter_rows(values_only=True)
            headers: list[str] = []
            for r_idx, row in enumerate(rows_iter, start=1):
                values = ["" if v is None else redact_sensitive_secrets(str(v).strip()) for v in row]
                if not any(values):
                    continue
                if not headers:
                    headers = [v or f"col_{i + 1}" for i, v in enumerate(values)]
                    raw_lines.append(f"[{sheet_name}!Row {r_idx} HEADER] " + " | ".join(headers))
                    continue

                row_dict = {
                    headers[i] if i < len(headers) else f"col_{i + 1}": val
                    for i, val in enumerate(values)
                }
                row_dict["_sheet"] = sheet_name
                row_dict["_row"] = r_idx
                line_num = len(raw_lines) + 1
                summary_line = f"[{sheet_name}!Row {r_idx}] " + " | ".join(
                    f"{k}={v}" for k, v in row_dict.items() if v and not k.startswith("_")
                )
                raw_lines.append(summary_line)

                ts_raw = next(
                    (
                        str(row_dict[k])
                        for k in row_dict
                        if k.lower() in {"timestamp", "event_timestamp", "date", "time", "created_at"}
                        and row_dict.get(k)
                    ),
                    None,
                )
                et = (
                    "FINANCIAL_XLSX_RECORD"
                    if any(k.lower() in {"transaction_id", "upi_id", "amount", "amount_inr", "account", "account_number"} for k in row_dict)
                    else "XLSX_ROW"
                )
                actor = next(
                    (
                        str(row_dict[k])
                        for k in row_dict
                        if k.lower() in {"sender", "from_account", "account", "actor", "employee_id", "user"}
                        and row_dict.get(k)
                    ),
                    None,
                )
                records.append(
                    ParsedRecord(
                        record_id=f"{file_path.name}:{line_num}",
                        source_file=file_path.name,
                        line_number=line_num,
                        line_end=line_num,
                        raw_text=summary_line,
                        timestamp_raw=ts_raw,
                        event_type=et,
                        actor=actor,
                        fields=row_dict,
                    )
                )
    finally:
        wb.close()

    if not raw_lines:
        raw_lines = [f"[{file_path.name}] Empty XLSX workbook."]
        return records, raw_lines, "partial", ["Workbook contained no populated rows."], meta
    return records, raw_lines, "ok", warnings, meta


def parse_pdf_file(
    file_path: Path,
) -> tuple[list[ParsedRecord], list[str], str, list[str], dict[str, Any]]:
    """Parse text-based PDF documents using pypdf with page provenance and URI hyperlink extraction."""
    from pypdf import PdfReader

    warnings: list[str] = []
    records: list[ParsedRecord] = []
    raw_lines: list[str] = []
    meta: dict[str, Any] = {}

    try:
        reader = PdfReader(str(file_path))
    except Exception as exc:
        return [], [f"[PDF Error] Failed to read PDF: {exc}"], "error", [f"PDF parse failed: {exc}"], meta

    doc_info = reader.metadata or {}
    meta["page_count"] = len(reader.pages)
    meta["author"] = str(doc_info.get("/Author", "") or "")
    meta["creator"] = str(doc_info.get("/Creator", "") or "")
    meta["creation_date"] = str(doc_info.get("/CreationDate", "") or "")
    if meta["author"] or meta["creator"] or meta["creation_date"]:
        raw_lines.append(
            f"[PDF Metadata] Pages={meta['page_count']} Author={meta['author'] or 'N/A'} "
            f"Creator={meta['creator'] or 'N/A'} Created={meta['creation_date'] or 'N/A'}"
        )

    extracted_any_text = False
    for page_idx, page in enumerate(reader.pages, start=1):
        try:
            text = redact_sensitive_secrets(page.extract_text() or "")
        except Exception as exc:
            warnings.append(f"Page {page_idx} text extraction warning: {exc}")
            text = ""

        # Collect embedded hyperlink annotations (/Annots -> /A -> /URI)
        uris: list[str] = []
        annots = page.get("/Annots") or []
        try:
            for annot_ref in annots:
                annot_obj = annot_ref.get_object()
                action = annot_obj.get("/A") if hasattr(annot_obj, "get") else None
                if action and hasattr(action, "get") and "/URI" in action:
                    uri_val = str(action["/URI"]).strip()
                    if uri_val and uri_val not in uris:
                        uris.append(uri_val)
        except Exception:
            pass

        page_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if page_lines:
            extracted_any_text = True
        for pl in page_lines:
            raw_lines.append(f"[Page {page_idx}] {pl}")
        for uri in uris:
            extracted_any_text = True
            raw_lines.append(f"[Page {page_idx} Hyperlink] {uri}")

        if page_lines or uris:
            start_ln = len(raw_lines) - len(page_lines) - len(uris) + 1
            end_ln = len(raw_lines)
            records.append(
                ParsedRecord(
                    record_id=f"{file_path.name}:page{page_idx}",
                    source_file=file_path.name,
                    line_number=max(1, start_ln),
                    line_end=max(1, end_ln),
                    raw_text="\n".join(raw_lines[start_ln - 1 : end_ln]),
                    timestamp_raw=None,
                    event_type="PDF_PAGE",
                    fields={
                        "page_number": page_idx,
                        "location_type": "pdf_page",
                        "location_label": f"Page {page_idx}",
                        "urls": uris,
                    },
                )
            )

    if not extracted_any_text:
        msg = "PDF contains no extractable text layer (likely image-only scan); OCR is not enabled."
        warnings.append(msg)
        raw_lines.append(f"[PDF Notice] {msg}")
        return records, raw_lines, "partial", warnings, meta

    return records, raw_lines, "ok", warnings, meta


def parse_docx_file(
    file_path: Path,
) -> tuple[list[ParsedRecord], list[str], str, list[str], dict[str, Any]]:
    """Parse DOCX paragraphs, tables, hyperlinks, and core properties via python-docx."""
    from docx import Document

    warnings: list[str] = []
    records: list[ParsedRecord] = []
    raw_lines: list[str] = []
    meta: dict[str, Any] = {}

    try:
        doc = Document(str(file_path))
    except Exception as exc:
        return [], [f"[DOCX Error] Failed to read DOCX: {exc}"], "error", [f"DOCX parse failed: {exc}"], meta

    cp = doc.core_properties
    meta["author"] = cp.author or ""
    meta["created"] = cp.created.isoformat() if cp.created else ""
    meta["modified"] = cp.modified.isoformat() if cp.modified else ""
    if meta["author"] or meta["created"] or meta["modified"]:
        raw_lines.append(
            f"[DOCX Metadata] Author={meta['author'] or 'N/A'} Created={meta['created'] or 'N/A'} Modified={meta['modified'] or 'N/A'}"
        )

    # Extract hyperlinks from document part relationships
    hyperlinks: list[str] = []
    try:
        for rel in doc.part.rels.values():
            if "hyperlink" in rel.reltype.lower() and rel.target_ref:
                hyperlinks.append(str(rel.target_ref))
    except Exception:
        pass

    for p_idx, para in enumerate(doc.paragraphs, start=1):
        txt = redact_sensitive_secrets(para.text.strip())
        if not txt:
            continue
        line_num = len(raw_lines) + 1
        formatted = f"[Paragraph {p_idx}] {txt}"
        raw_lines.append(formatted)
        records.append(
            ParsedRecord(
                record_id=f"{file_path.name}:p{p_idx}",
                source_file=file_path.name,
                line_number=line_num,
                line_end=line_num,
                raw_text=formatted,
                timestamp_raw=None,
                event_type="DOCX_PARAGRAPH",
                fields={
                    "paragraph_number": p_idx,
                    "location_type": "docx_paragraph",
                    "location_label": f"Paragraph {p_idx}",
                },
            )
        )

    for t_idx, table in enumerate(doc.tables, start=1):
        for r_idx, row in enumerate(table.rows, start=1):
            cells = [redact_sensitive_secrets(c.text.strip().replace("\n", " ")) for c in row.cells]
            if not any(cells):
                continue
            line_num = len(raw_lines) + 1
            formatted = f"[Table {t_idx} Row {r_idx}] " + " | ".join(cells)
            raw_lines.append(formatted)
            records.append(
                ParsedRecord(
                    record_id=f"{file_path.name}:t{t_idx}r{r_idx}",
                    source_file=file_path.name,
                    line_number=line_num,
                    line_end=line_num,
                    raw_text=formatted,
                    timestamp_raw=None,
                    event_type="DOCX_TABLE_ROW",
                    fields={
                        "table_number": t_idx,
                        "row_number": r_idx,
                        "location_type": "docx_paragraph",
                        "location_label": f"Table {t_idx} Row {r_idx}",
                    },
                )
            )

    for h_idx, href in enumerate(hyperlinks, start=1):
        line_num = len(raw_lines) + 1
        formatted = f"[DOCX Hyperlink {h_idx}] {href}"
        raw_lines.append(formatted)
        records.append(
            ParsedRecord(
                record_id=f"{file_path.name}:link{h_idx}",
                source_file=file_path.name,
                line_number=line_num,
                line_end=line_num,
                raw_text=formatted,
                timestamp_raw=None,
                event_type="DOCX_HYPERLINK",
                fields={"url": href, "location_type": "docx_paragraph", "location_label": f"Hyperlink {h_idx}"},
            )
        )

    if not raw_lines:
        raw_lines = [f"[{file_path.name}] Empty DOCX document."]
        return records, raw_lines, "partial", ["DOCX contained no text or table rows."], meta

    return records, raw_lines, "ok", warnings, meta


def parse_image_file(
    file_path: Path,
) -> tuple[list[ParsedRecord], list[str], str, list[str], dict[str, Any]]:
    """Extract safe image metadata (dimensions, format, EXIF) without fabricating OCR text."""
    from PIL import ExifTags, Image

    warnings: list[str] = []
    raw_lines: list[str] = []
    meta: dict[str, Any] = {}

    try:
        with Image.open(file_path) as img:
            meta["format"] = img.format
            meta["width"] = img.width
            meta["height"] = img.height
            meta["mode"] = img.mode
            raw_lines.append(
                f"[Image Metadata] File={file_path.name} Format={img.format} Dimensions={img.width}x{img.height} Mode={img.mode}"
            )
            exif_data = img.getexif()
            exif_count = 0
            if exif_data:
                for tag_id, val in exif_data.items():
                    tag_name = str(ExifTags.TAGS.get(tag_id, tag_id))
                    if tag_name in {"Make", "Model", "Software", "DateTime", "DateTimeOriginal", "Artist"}:
                        exif_count += 1
                        meta[f"exif_{tag_name.lower()}"] = str(val)
                        raw_lines.append(f"[EXIF {tag_name}] {val}")
    except Exception as exc:
        return [], [f"[Image Error] Invalid or corrupted image file: {exc}"], "error", [f"Image parse failed: {exc}"], meta

    ocr_text = ""
    if is_ocr_available():
        try:
            import pytesseract
            from PIL import Image as _Img

            with _Img.open(file_path) as img:
                ocr_text = pytesseract.image_to_string(img).strip()
        except Exception as exc:
            warnings.append(f"OCR execution failed: {exc}")
    else:
        warnings.append(
            "Image metadata & EXIF extracted only. No OCR engine (Tesseract) is installed, so image text extraction is unsupported."
        )
        raw_lines.append("[OCR Status] Image text extraction unsupported (Tesseract OCR engine not installed).")

    ts_raw = meta.get("exif_datetimeoriginal") or meta.get("exif_datetime")
    if ts_raw and isinstance(ts_raw, str):
        # Convert EXIF YYYY:MM:DD HH:MM:SS -> YYYY-MM-DD HH:MM:SS
        parts = ts_raw.split(" ", 1)
        if len(parts) == 2 and ":" in parts[0]:
            ts_raw = parts[0].replace(":", "-") + " " + parts[1]

    records = [
        ParsedRecord(
            record_id=f"{file_path.name}:1",
            source_file=file_path.name,
            line_number=1,
            line_end=len(raw_lines),
            raw_text="\n".join(raw_lines),
            timestamp_raw=ts_raw,
            event_type="IMAGE_METADATA",
            fields={
                "location_type": "image_exif",
                "location_label": "EXIF Header",
                "ocr_extracted": bool(ocr_text),
                **meta,
            },
        )
    ]

    status = "ok" if ocr_text else "partial"
    if ocr_text:
        for idx, line in enumerate(ocr_text.splitlines(), start=len(raw_lines) + 1):
            if line.strip():
                raw_lines.append(f"[OCR] {redact_sensitive_secrets(line.strip())}")
    return records, raw_lines, status, warnings, meta


def parse_sqlite_browser_file(
    file_path: Path,
) -> tuple[list[ParsedRecord], list[str], str, list[str], dict[str, Any]]:
    """
    Read Chrome/Firefox browser history SQLite files strictly in read-only URI mode.
    Explicitly skips password, cookie, and autofill credential tables.
    """
    warnings: list[str] = []
    records: list[ParsedRecord] = []
    raw_lines: list[str] = []
    meta: dict[str, Any] = {"tables": [], "skipped_sensitive_tables": []}

    uri = f"{file_path.resolve().as_uri()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
    except Exception as exc:
        return [], [f"[SQLite Error] Unable to open SQLite DB read-only: {exc}"], "error", [f"SQLite read failed: {exc}"], meta

    try:
        cur = conn.cursor()
        tables = [
            row[0]
            for row in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
        ]
        meta["tables"] = tables
        for tbl in tables:
            if tbl.lower() in _IGNORED_SENSITIVE_SQLITE_TABLES:
                meta["skipped_sensitive_tables"].append(tbl)

        raw_lines.append(f"[SQLite Read-Only] Tables discovered: {', '.join(tables)}")
        if meta["skipped_sensitive_tables"]:
            raw_lines.append(
                f"[Security Guardrail] Skipped sensitive credential/cookie tables: {', '.join(meta['skipped_sensitive_tables'])}"
            )

        matched_browser_schema = False

        # Chrome / Chromium urls + visits
        if "urls" in tables:
            matched_browser_schema = True
            cols = {r[1] for r in cur.execute("PRAGMA table_info(urls)").fetchall()}
            order_col = "last_visit_time DESC" if "last_visit_time" in cols else "rowid"
            rows = cur.execute(f"SELECT rowid, * FROM urls ORDER BY {order_col} LIMIT 500").fetchall()
            for r in rows:
                d = dict(r)
                ts_iso = _safe_utc_from_chrome_us(d.get("last_visit_time"))
                url_val = str(d.get("url") or "")
                title_val = str(d.get("title") or "")
                line_num = len(raw_lines) + 1
                line_txt = f"[Chrome urls:rowid={d.get('rowid')}] ts={ts_iso or 'N/A'} title=\"{title_val}\" url={url_val}"
                raw_lines.append(line_txt)
                records.append(
                    ParsedRecord(
                        record_id=f"{file_path.name}:urls:{d.get('rowid')}",
                        source_file=file_path.name,
                        line_number=line_num,
                        line_end=line_num,
                        raw_text=line_txt,
                        timestamp_raw=ts_iso,
                        event_type="BROWSER_VISIT",
                        fields={
                            "browser": "chrome",
                            "table": "urls",
                            "rowid": d.get("rowid"),
                            "url": url_val,
                            "title": title_val,
                            "visit_count": d.get("visit_count"),
                            "location_type": "sqlite_row",
                            "location_label": f"urls:rowid={d.get('rowid')}",
                        },
                    )
                )

        # Chrome downloads
        if "downloads" in tables:
            matched_browser_schema = True
            rows = cur.execute("SELECT rowid, * FROM downloads LIMIT 250").fetchall()
            for r in rows:
                d = dict(r)
                ts_iso = _safe_utc_from_chrome_us(d.get("start_time"))
                target_path = str(d.get("target_path") or d.get("current_path") or "")
                file_basename = os.path.basename(target_path) if target_path else ""
                tab_url = str(d.get("tab_url") or d.get("referrer") or "")
                line_num = len(raw_lines) + 1
                line_txt = f"[Chrome downloads:rowid={d.get('rowid')}] ts={ts_iso or 'N/A'} file={file_basename or target_path} url={tab_url}"
                raw_lines.append(line_txt)
                records.append(
                    ParsedRecord(
                        record_id=f"{file_path.name}:downloads:{d.get('rowid')}",
                        source_file=file_path.name,
                        line_number=line_num,
                        line_end=line_num,
                        raw_text=line_txt,
                        timestamp_raw=ts_iso,
                        event_type="BROWSER_DOWNLOAD",
                        fields={
                            "browser": "chrome",
                            "table": "downloads",
                            "rowid": d.get("rowid"),
                            "file_name": file_basename or target_path,
                            "url": tab_url,
                            "total_bytes": d.get("total_bytes"),
                            "location_type": "sqlite_row",
                            "location_label": f"downloads:rowid={d.get('rowid')}",
                        },
                    )
                )

        # Firefox moz_places
        if "moz_places" in tables:
            matched_browser_schema = True
            rows = cur.execute("SELECT rowid, * FROM moz_places LIMIT 500").fetchall()
            for r in rows:
                d = dict(r)
                ts_iso = _safe_utc_from_firefox_us(d.get("last_visit_date"))
                url_val = str(d.get("url") or "")
                title_val = str(d.get("title") or "")
                line_num = len(raw_lines) + 1
                line_txt = f"[Firefox moz_places:rowid={d.get('rowid')}] ts={ts_iso or 'N/A'} title=\"{title_val}\" url={url_val}"
                raw_lines.append(line_txt)
                records.append(
                    ParsedRecord(
                        record_id=f"{file_path.name}:moz_places:{d.get('rowid')}",
                        source_file=file_path.name,
                        line_number=line_num,
                        line_end=line_num,
                        raw_text=line_txt,
                        timestamp_raw=ts_iso,
                        event_type="BROWSER_VISIT",
                        fields={
                            "browser": "firefox",
                            "table": "moz_places",
                            "rowid": d.get("rowid"),
                            "url": url_val,
                            "title": title_val,
                            "location_type": "sqlite_row",
                            "location_label": f"moz_places:rowid={d.get('rowid')}",
                        },
                    )
                )

        if not matched_browser_schema:
            warnings.append(
                "SQLite file does not contain standard Chrome (urls/downloads) or Firefox (moz_places) history tables."
            )
            return records, raw_lines, "partial", warnings, meta

    except sqlite3.DatabaseError as exc:
        return [], [f"[SQLite Error] Corrupted or unsupported SQLite database: {exc}"], "error", [f"SQLite error: {exc}"], meta
    finally:
        conn.close()

    return records, raw_lines, "ok" if records else "partial", warnings, meta


def parse_pcap_file(
    file_path: Path,
) -> tuple[list[ParsedRecord], list[str], str, list[str], dict[str, Any]]:
    """
    Safely inspect PCAP/PCAPNG packet metadata offline using Scapy rdpcap.
    Never performs live capture, decryption, or payload execution.
    """
    from scapy.layers.dns import DNS, DNSQR
    from scapy.layers.inet import IP, TCP, UDP
    from scapy.layers.inet6 import IPv6
    from scapy.utils import rdpcap

    warnings: list[str] = [
        "Offline packet metadata & DNS queries extracted; encrypted payloads (e.g. TLS) are not decrypted (PARTIALLY SUPPORTED)."
    ]
    records: list[ParsedRecord] = []
    raw_lines: list[str] = []
    meta: dict[str, Any] = {"packets_total": 0, "dns_queries": 0}

    try:
        packets = rdpcap(str(file_path), count=settings.MAX_PCAP_PACKETS)
    except Exception as exc:
        return [], [f"[PCAP Error] Unable to read PCAP/PCAPNG capture: {exc}"], "error", [f"PCAP parse failed: {exc}"], meta

    meta["packets_total"] = len(packets)
    for frame_idx, pkt in enumerate(packets, start=1):
        try:
            pkt_time = float(pkt.time)
            ts_iso = datetime.fromtimestamp(pkt_time, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            ts_iso = None

        src_ip = None
        dst_ip = None
        if pkt.haslayer(IP):
            src_ip = str(pkt[IP].src)
            dst_ip = str(pkt[IP].dst)
        elif pkt.haslayer(IPv6):
            src_ip = str(pkt[IPv6].src)
            dst_ip = str(pkt[IPv6].dst)

        sport = None
        dport = None
        proto = "OTHER"
        if pkt.haslayer(TCP):
            proto = "TCP"
            sport = int(pkt[TCP].sport)
            dport = int(pkt[TCP].dport)
        elif pkt.haslayer(UDP):
            proto = "UDP"
            sport = int(pkt[UDP].sport)
            dport = int(pkt[UDP].dport)

        dns_qname = None
        if pkt.haslayer(DNS) and pkt.haslayer(DNSQR):
            try:
                raw_q = pkt[DNSQR].qname
                dns_qname = (raw_q.decode("utf-8", errors="ignore") if isinstance(raw_q, bytes) else str(raw_q)).rstrip(".")
                proto = "DNS"
                meta["dns_queries"] += 1
            except Exception:
                pass

        line_num = len(raw_lines) + 1
        dns_part = f" dns_query={dns_qname}" if dns_qname else ""
        port_part = f" sport={sport} dport={dport}" if sport is not None else ""
        line_txt = f"[Frame #{frame_idx}] ts={ts_iso or 'N/A'} proto={proto} src={src_ip or '?'} dst={dst_ip or '?'}{port_part}{dns_part}"
        raw_lines.append(line_txt)

        records.append(
            ParsedRecord(
                record_id=f"{file_path.name}:frame{frame_idx}",
                source_file=file_path.name,
                line_number=line_num,
                line_end=line_num,
                raw_text=line_txt,
                timestamp_raw=ts_iso,
                event_type="PCAP_DNS" if dns_qname else f"PCAP_{proto}",
                actor=src_ip,
                fields={
                    "frame_number": frame_idx,
                    "source_ip": src_ip,
                    "destination_ip": dst_ip,
                    "source_port": sport,
                    "destination_port": dport,
                    "protocol": proto,
                    "domain": dns_qname,
                    "dns_query": dns_qname,
                    "location_type": "pcap_frame",
                    "location_label": f"Frame #{frame_idx}",
                },
            )
        )

    if not records:
        raw_lines.append(f"[{file_path.name}] PCAP contained 0 readable packets.")
        return records, raw_lines, "partial", warnings + ["No readable packets in capture."], meta

    return records, raw_lines, "partial", warnings, meta


def support_level_for_extension(ext: str) -> tuple[str, str]:
    """Return (support_level, parser_name) for a given lowercase file extension."""
    ext = ext.lower()
    if ext == ".eml":
        return SUPPORT_LEVEL_FULLY, "email.parser (eml)"
    if ext == ".mbox":
        return SUPPORT_LEVEL_FULLY, "email.parser (mbox)"
    if ext == ".csv":
        return SUPPORT_LEVEL_FULLY, "pandas_csv_parser"
    if ext in {".json", ".ndjson"}:
        return SUPPORT_LEVEL_FULLY, "json_flattening_parser"
    if ext == ".xlsx":
        return SUPPORT_LEVEL_FULLY, "openpyxl_xlsx_parser"
    if ext == ".pdf":
        return SUPPORT_LEVEL_FULLY, "pypdf_document_parser"
    if ext == ".docx":
        return SUPPORT_LEVEL_FULLY, "python_docx_parser"
    if ext == ".xml":
        return SUPPORT_LEVEL_FULLY, "sms_xml_parser"
    if ext in {".txt", ".log"}:
        return SUPPORT_LEVEL_PARTIAL, "structured_or_line_parser"
    if ext in {".pcap", ".pcapng"}:
        return SUPPORT_LEVEL_PARTIAL, "scapy_offline_rdpcap"
    if ext in {".sqlite", ".db"}:
        return SUPPORT_LEVEL_PARTIAL, "sqlite3_readonly_or_whatsapp"
    if ext in {".crypt12", ".crypt14", ".crypt15"}:
        return SUPPORT_LEVEL_PARTIAL, "whatsapp-chat-exporter==0.13.1"
    if ext in {".jpg", ".jpeg", ".png"}:
        return (
            SUPPORT_LEVEL_FULLY if is_ocr_available() else SUPPORT_LEVEL_PARTIAL,
            "pillow_exif" + ("+tesseract" if is_ocr_available() else ""),
        )
    return SUPPORT_LEVEL_UNSUPPORTED, "unsupported"
