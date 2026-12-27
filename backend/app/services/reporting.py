"""Source-linked PDF forensic investigation report generator using ReportLab."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import settings
from app.core.constants import LEGAL_DISCLAIMER
from app.schemas.investigation import (
    CaseOverview,
    CommunicationMessage,
    EvaluationMetrics,
    ExtractedEntity,
    Finding,
    GraphResponse,
    ReportMetadata,
    SourceReference,
    SuspectProfile,
    TimelineEvent,
)
from app.services.timeline import format_ist_display


def _esc(text: str) -> str:
    """Escape XML special characters for ReportLab Paragraph."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _format_all_refs(refs: list[SourceReference]) -> str:
    """Format all supporting source references without truncating or discarding any."""
    if not refs:
        return "None"
    parts = [
        f"{r.file_name}:{r.line_number}"
        if r.line_end == r.line_number
        else f"{r.file_name}:{r.line_number}-{r.line_end}"
        for r in refs
    ]
    return ", ".join(parts)


def generate_pdf_report(
    overview: CaseOverview,
    graph: GraphResponse,
    timeline_events: list[TimelineEvent],
    findings: list[Finding],
    evidence_gaps: list[Finding],
    suspect_profiles: list[SuspectProfile],
    evaluation: EvaluationMetrics,
    output_dir: Path | None = None,
    entities: list[ExtractedEntity] | None = None,
    communications: list[CommunicationMessage] | None = None,
) -> tuple[Path, ReportMetadata]:
    """Generate a complete, source-linked multi-page forensic PDF report."""
    target_dir = output_dir or settings.REPORTS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    report_filename = f"{overview.case_id}_report.pdf"
    pdf_path = target_dir / report_filename

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TraceTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "TraceH2",
        parent=styles["Heading2"],
        fontSize=11.5,
        leading=15,
        textColor=colors.HexColor("#111827"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "TraceBody",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#1E293B"),
        wordWrap="CJK",
    )
    cell_style = ParagraphStyle(
        "TraceCell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#1E293B"),
        wordWrap="CJK",
    )
    header_cell_style = ParagraphStyle(
        "TraceHeaderCell",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.2,
        leading=9.0,
        textColor=colors.HexColor("#0F172A"),
    )
    mono_cell_style = ParagraphStyle(
        "TraceMonoCell",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=5.1,
        leading=7.0,
        textColor=colors.HexColor("#1E293B"),
        wordWrap="CJK",
    )

    def _tbl_style() -> TableStyle:
        return TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 7.2),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ])

    generated_at_ist = format_ist_display(datetime.now(timezone.utc))
    story = []

    # 1. Report Title and Case Metadata
    story.append(Paragraph(f"Incident &amp; Digital Evidence Report: {_esc(overview.title)}", title_style))
    story.append(
        Paragraph(
            f"<b>Case Reference:</b> {_esc(overview.case_id)} &nbsp;|&nbsp; "
            f"<b>Status:</b> {_esc(overview.status.replace('_', ' ').title())} &nbsp;|&nbsp; "
            f"<b>Created (IST):</b> {_esc(overview.created_at_ist)} &nbsp;|&nbsp; "
            f"<b>Generated (IST):</b> {_esc(generated_at_ist)} &nbsp;|&nbsp; "
            f"<b>Risk Score:</b> {overview.overall_risk_score:.1f}/100 ({_esc(overview.risk_level)})",
            body_style,
        )
    )
    story.append(Spacer(1, 6))

    # 2. Executive Summary
    story.append(Paragraph("1. Executive Summary &amp; Standards Alignment", h2_style))
    lead_clause = (
        f" Primary lead identified: {overview.primary_suspect.suspect_id} "
        f"(risk score {overview.primary_suspect.risk_score:.1f}/100, {overview.primary_suspect.risk_level})."
        if overview.primary_suspect
        else " No single high-risk lead met threshold criteria."
    )
    story.append(
        Paragraph(
            f"<b>Standards Alignment:</b> NIST SP 800-86, ISO/IEC 27037, CERT-In / IT Act Sec. 65B Ready, MITRE ATT&amp;CK.<br/>"
            f"This report summarizes the digital evidence review for case <b>{_esc(overview.case_id)}</b> "
            f"({_esc(overview.title)}). A total of <b>{overview.total_files}</b> evidence file(s) "
            f"(<b>{overview.total_records}</b> records) were reviewed, identifying <b>{overview.total_entities}</b> "
            f"items, <b>{overview.total_relationships}</b> connections, <b>{overview.total_timeline_events}</b> "
            f"time-ordered events in Asia/Kolkata (IST), <b>{overview.total_findings}</b> finding(s), and "
            f"<b>{overview.total_evidence_gaps}</b> missing-record gap(s).{_esc(lead_clause)}",
            body_style,
        )
    )

    # 3. Investigation Scenario & Clock Configuration
    story.append(Paragraph("2. Investigation Scenario &amp; Clock Configuration", h2_style))
    offsets_str = (
        ", ".join(
            f"{k}: {v:+d}s" for k, v in sorted(overview.clock_offsets_applied.items()) if v != 0
        )
        or "None (0s across all sources)"
    )
    story.append(
        Paragraph(
            f"<b>Scenario ID:</b> {_esc(overview.scenario_id or 'custom-upload')} &nbsp;|&nbsp; "
            f"<b>Title:</b> {_esc(overview.title)}<br/>"
            f"<b>Configured Source Clock Offsets:</b> {_esc(offsets_str)}<br/>"
            f"<b>Internal Comparison Clock:</b> UTC &nbsp;|&nbsp; <b>Display Timezone:</b> Asia/Kolkata (IST)",
            body_style,
        )
    )

    # 4 & 5. Evidence Inventory & Full 64-Character SHA-256 Hashes
    story.append(Paragraph("3. Evidence Files &amp; Integrity Checksums", h2_style))
    ev_rows = [[
        Paragraph("File Name", header_cell_style),
        Paragraph("Category", header_cell_style),
        Paragraph("Lines / Recs", header_cell_style),
        Paragraph("Offset", header_cell_style),
        Paragraph("Status", header_cell_style),
        Paragraph("Integrity Checksum (SHA-256)", header_cell_style),
    ]]
    for ef in overview.evidence_files:
        cat_grade = f"{ef.evidence_category.replace('_', ' ').title()} ({ef.severity_grade.title()})"
        ev_rows.append([
            Paragraph(_esc(ef.file_name), cell_style),
            Paragraph(_esc(cat_grade), cell_style),
            Paragraph(f"{ef.line_count} / {ef.record_count}", cell_style),
            Paragraph(f"{ef.clock_offset_seconds:+d}s" if ef.clock_offset_seconds else "0s", cell_style),
            Paragraph(_esc(ef.parse_status.title()), cell_style),
            Paragraph(_esc(ef.sha256), mono_cell_style),
        ])
    ev_table = Table(ev_rows, colWidths=[31 * mm, 24 * mm, 14 * mm, 11 * mm, 12 * mm, 82 * mm], repeatRows=1)
    ev_table.setStyle(_tbl_style())
    story.append(ev_table)

    # 6. Extracted Entities Table
    story.append(Paragraph("4. Extracted Entities Table", h2_style))
    ent_list = entities or []
    if not ent_list:
        story.append(Paragraph("No extracted entity inventory provided.", body_style))
    else:
        ent_rows = [["Entity Value", "Type", "Hits", "Conf.", "All Supporting Source References"]]
        for ent in ent_list:
            ent_rows.append([
                Paragraph(_esc(ent.canonical_value), mono_cell_style),
                Paragraph(_esc(ent.entity_type), cell_style),
                Paragraph(str(ent.occurrences), cell_style),
                Paragraph(f"{ent.confidence:.2f}", cell_style),
                Paragraph(_esc(_format_all_refs(ent.source_refs)), cell_style),
            ])
        ent_table = Table(ent_rows, colWidths=[42 * mm, 24 * mm, 11 * mm, 12 * mm, 85 * mm], repeatRows=1)
        ent_table.setStyle(_tbl_style())
        story.append(ent_table)

    # 7 & 8. Cross-Source Relationships, Explanations, Confidence & Complete Source References
    story.append(Paragraph("5. Cross-Source Entity Relationships &amp; Explanations", h2_style))
    node_map = {n.id: n.label for n in graph.nodes}
    if not graph.edges:
        story.append(Paragraph("No cross-source relationships established.", body_style))
    else:
        rel_rows = [["Source", "Target", "Type", "Conf.", "Explanation & Complete Source References"]]
        for edge in sorted(graph.edges, key=lambda e: (-e.confidence, e.id)):
            reason_and_refs = (
                f"{edge.reason} Refs: {_format_all_refs(edge.source_refs)}"
            )
            rel_rows.append([
                Paragraph(_esc(node_map.get(edge.source, edge.source)), cell_style),
                Paragraph(_esc(node_map.get(edge.target, edge.target)), cell_style),
                Paragraph(_esc(edge.relationship_type), cell_style),
                Paragraph(f"{edge.confidence:.2f}", cell_style),
                Paragraph(_esc(reason_and_refs), cell_style),
            ])
        rel_table = Table(rel_rows, colWidths=[28 * mm, 28 * mm, 28 * mm, 12 * mm, 78 * mm], repeatRows=1)
        rel_table.setStyle(_tbl_style())
        story.append(rel_table)

    # Suspect Profiles
    story.append(Paragraph("6. Suspect Profiles (Investigation Leads)", h2_style))
    if not suspect_profiles:
        story.append(Paragraph("No suspect profiles identified.", body_style))
    for sp in suspect_profiles:
        story.append(
            Paragraph(
                f"<b>{_esc(sp.label)}</b> — Score: {sp.risk_score:.1f}/100 ({_esc(sp.risk_level)})<br/>"
                f"Rationale: {_esc(sp.rationale)}<br/>"
                f"Linked Entities: {_esc(', '.join(sp.linked_entities))}<br/>"
                f"Complete Source References: {_esc(_format_all_refs(sp.source_refs))}",
                body_style,
            )
        )
        story.append(Spacer(1, 4))

    # 9 & 10. Chronological Event Timeline with Raw & Corrected Timestamps
    story.append(Paragraph("7. Chronological Event Timeline (Raw, Corrected UTC &amp; Asia/Kolkata)", h2_style))
    if not timeline_events:
        story.append(Paragraph("No timestamped timeline events found.", body_style))
    else:
        tl_rows = [["IST Time (Asia/Kolkata)", "Grade / Category", "Raw / Corrected UTC", "Offset", "Source:Line", "Event Summary"]]
        for ev in timeline_events:
            ts_pair = f"Raw: {ev.raw_timestamp}\nCorr UTC: {ev.corrected_utc_timestamp}"
            grade_cat = f"{ev.severity_grade.upper()} ({ev.evidence_category})"
            tl_rows.append([
                Paragraph(_esc(ev.display_timestamp_ist), cell_style),
                Paragraph(_esc(grade_cat), cell_style),
                Paragraph(_esc(ts_pair), mono_cell_style),
                Paragraph(f"{ev.clock_offset_seconds:+d}s" if ev.clock_corrected else "0s", cell_style),
                Paragraph(_esc(f"{ev.source_file}:{ev.line_number}"), cell_style),
                Paragraph(_esc(ev.summary), cell_style),
            ])
        tl_table = Table(tl_rows, colWidths=[27 * mm, 24 * mm, 39 * mm, 11 * mm, 27 * mm, 46 * mm], repeatRows=1)
        tl_table.setStyle(_tbl_style())
        story.append(tl_table)

    if communications:
        story.append(Paragraph("7b. Communication Artifacts: WhatsApp, SMS, Email &amp; Chat", h2_style))
        comm_rows = [["Channel / Grade", "Sender / Parties", "IST Timestamp", "Source:Line", "Content Summary"]]
        for msg in communications:
            parties = msg.sender + (f" -> {msg.recipient}" if msg.recipient else "")
            if msg.subject:
                parties += f" | Subj: {msg.subject}"
            chan_grade = f"{msg.channel.upper()} / {msg.severity_grade.upper()}"
            comm_rows.append([
                Paragraph(_esc(chan_grade), cell_style),
                Paragraph(_esc(parties[:120]), cell_style),
                Paragraph(_esc(msg.display_timestamp_ist), cell_style),
                Paragraph(_esc(f"{msg.source_file}:{msg.line_number}"), cell_style),
                Paragraph(_esc(msg.body[:220]), cell_style),
            ])
        comm_table = Table(comm_rows, colWidths=[25 * mm, 36 * mm, 28 * mm, 27 * mm, 58 * mm], repeatRows=1)
        comm_table.setStyle(_tbl_style())
        story.append(comm_table)

    # 11, 12 & 13. Suspicious Findings, Evidence Gap Observations & Complete Source References
    story.append(Paragraph("8. Suspicious Findings", h2_style))
    if not findings:
        story.append(Paragraph("No suspicious detection rules triggered.", body_style))
    for item in findings:
        story.append(
            Paragraph(
                f"<b>{_esc(item.rule_id)} [{_esc(item.severity.upper())}] (+{item.risk_contribution:.1f} pts): "
                f"{_esc(item.title)}</b><br/>"
                f"Description: {_esc(item.description)}<br/>"
                f"Rationale: {_esc(item.rationale)}<br/>"
                f"Supporting Entities: {_esc(', '.join(item.entities_involved))}<br/>"
                f"<i>Complete Source References:</i> {_esc(_format_all_refs(item.source_refs))}",
                body_style,
            )
        )
        story.append(Spacer(1, 4))

    story.append(Paragraph("9. Evidence Gap Observations (Investigative Leads)", h2_style))
    if not evidence_gaps:
        story.append(Paragraph("No missing corroborating evidence gaps flagged.", body_style))
    for gap in evidence_gaps:
        story.append(
            Paragraph(
                f"<b>{_esc(gap.rule_id)} [INVESTIGATIVE LEAD — {_esc(gap.severity.upper())}] (+{gap.risk_contribution:.1f} pts): "
                f"{_esc(gap.title)}</b><br/>"
                f"Observation: {_esc(gap.description)}<br/>"
                f"Rationale: {_esc(gap.rationale)}<br/>"
                f"Related Entities: {_esc(', '.join(gap.entities_involved))}<br/>"
                f"<i>Complete Source References:</i> {_esc(_format_all_refs(gap.source_refs))}",
                body_style,
            )
        )
        story.append(Spacer(1, 4))

    # 14. Performance Evaluation
    story.append(Paragraph("10. Performance Evaluation", h2_style))
    if evaluation.ground_truth_available:
        eval_text = (
            f"<b>Entity Extraction:</b> Precision {evaluation.entity_precision:.4f} | "
            f"Recall {evaluation.entity_recall:.4f} | F1 {evaluation.entity_f1:.4f}<br/>"
            f"<b>Relationship Identification:</b> Precision {evaluation.relationship_precision:.4f} | "
            f"Recall {evaluation.relationship_recall:.4f} | F1 {evaluation.relationship_f1:.4f} | "
            f"Candidate-Universe Accuracy {evaluation.relationship_accuracy:.4f}<br/>"
            f"<b>Timeline &amp; Retrieval:</b> Event Ordering Accuracy {evaluation.event_ordering_accuracy:.4f} | "
            f"Evidence Retrieval {evaluation.evidence_retrieval_pct:.2f}% | "
            f"Report Traceability {evaluation.report_traceability_pct:.2f}%<br/>"
            f"<b>Measured Execution Latency:</b> {evaluation.total_processing_time_ms:.3f} ms total "
            f"({evaluation.avg_processing_time_ms_per_file:.3f} ms/file across {evaluation.sample_sizes.evidence_files} files)"
        )
    else:
        eval_text = (
            f"<b>Ground Truth:</b> Not available for uploaded ad-hoc case.<br/>"
            f"<b>Report Traceability:</b> {evaluation.report_traceability_pct:.2f}% | "
            f"<b>Measured Execution Latency:</b> {evaluation.total_processing_time_ms:.3f} ms total "
            f"({evaluation.avg_processing_time_ms_per_file:.3f} ms/file)"
        )
    story.append(Paragraph(eval_text, body_style))

    # 15. Investigation Limitations
    story.append(Paragraph("11. Investigation Limitations", h2_style))
    limitations = [
        "Built-in demonstration scenarios use synthetic records, RFC 5737 test IP ranges, and masked synthetic phone identifiers.",
        "Detection relies on deterministic, explainable rules rather than adaptive ML models; novel attack vectors outside configured rules require manual inspection of extracted entities and timelines.",
        "Graph edges reflect record/line co-occurrence and shared pivots; correlation indicates investigative linkage rather than causal proof.",
        "Clock-drift corrections (e.g., -120s on vpn_auth.csv) are explicitly configured per source rather than inferred automatically via NTP telemetry.",
        "Original evidence bytes are preserved read-only on permanent local storage alongside relational database records and SHA-256 verification.",
    ]
    for lim in limitations:
        story.append(Paragraph(f"• {_esc(lim)}", body_style))

    # 16. Investigator Disclaimer
    story.append(Paragraph("12. Investigator Disclaimer", h2_style))
    story.append(Paragraph(f"<i>{_esc(LEGAL_DISCLAIMER)}</i>", body_style))

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Trace Report - {overview.case_id}",
    )
    doc.build(story)

    cited_items = findings + evidence_gaps
    verified_count = sum(1 for c in cited_items if c.source_refs)
    metadata = ReportMetadata(
        case_id=overview.case_id,
        report_file_name=report_filename,
        report_path=f"reports/{overview.case_id}/{report_filename}",
        generated_at_ist=generated_at_ist,
        total_cited_items=len(cited_items),
        verified_cited_items=verified_count,
        traceability_pct=evaluation.report_traceability_pct,
    )
    return pdf_path, metadata
