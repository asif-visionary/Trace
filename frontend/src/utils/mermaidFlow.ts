import type { CaseOverview, FindingsResponse, TimelineResponse } from '../types';

function sanitizeLabel(raw: string, maxLen = 42): string {
  const cleaned = raw
    .replace(/["`<>[\]{}()#;]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (cleaned.length <= maxLen) return cleaned || 'Item';
  return `${cleaned.slice(0, maxLen - 1)}…`;
}

export function buildCaseFlowDiagram(
  overview: CaseOverview,
  timeline: TimelineResponse | null,
  findings: FindingsResponse | null,
): string {
  const lines: string[] = ['flowchart LR'];

  const fileCount = overview.total_files;
  const recordCount = overview.total_records;
  lines.push(
    `  E["Evidence Files (${fileCount} files, ${recordCount} records)"]`,
  );

  const entityCount = overview.total_entities;
  const linkCount = overview.total_relationships;
  lines.push(
    `  C["Connected Items (${entityCount} items, ${linkCount} links)"]`,
  );
  lines.push('  E --> C');

  const events = timeline?.events ?? [];
  if (events.length > 0) {
    const first = events[0];
    const last = events[events.length - 1];
    const firstLabel = sanitizeLabel(`${first.event_type}: ${first.source_file}`, 36);
    lines.push(`  T1["Start: ${firstLabel}"]`);
    lines.push('  C --> T1');
    if (events.length > 1) {
      const lastLabel = sanitizeLabel(`${last.event_type}: ${last.source_file}`, 36);
      lines.push(`  T2["Latest: ${lastLabel}"]`);
      lines.push('  T1 --> T2');
    }
  } else {
    lines.push('  T1["Timeline Ready"]');
    lines.push('  C --> T1');
  }

  const lastTimelineNode = events.length > 1 ? 'T2' : 'T1';
  const topFinding = findings?.findings[0];
  const findingNodeLabel = topFinding
    ? sanitizeLabel(`${topFinding.title} (Risk ${overview.overall_risk_score}/100)`, 40)
    : `Findings (${overview.total_findings} alerts)`;

  lines.push(`  F["${findingNodeLabel}"]`);
  lines.push(`  ${lastTimelineNode} --> F`);

  if (overview.primary_suspect) {
    const leadLabel = sanitizeLabel(
      `Lead: ${overview.primary_suspect.suspect_id}`,
      34,
    );
    lines.push(`  L["${leadLabel}"]`);
    lines.push('  F --> L');
  }

  if (overview.total_evidence_gaps > 0) {
    lines.push(
      `  G["Missing Records (${overview.total_evidence_gaps} gap${overview.total_evidence_gaps === 1 ? '' : 's'})"]`,
    );
    lines.push('  F -.-> G');
  }

  lines.push('  style E fill:#EFF7F8,stroke:#0F5C66,color:#1F2428');
  lines.push('  style C fill:#F2F6FA,stroke:#1E4E79,color:#1F2428');
  lines.push('  style F fill:#FDF2F2,stroke:#9F2D2D,color:#7D1E1E');

  return lines.join('\n');
}
