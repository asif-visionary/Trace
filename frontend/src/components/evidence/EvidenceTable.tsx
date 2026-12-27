import { Eye, FileCode2, Fingerprint } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { EvidenceFileInfo } from '../../types';
import { getCategoryStyle, getSeverityStyle } from '../../utils/evidenceGrading';
import { StatusBadge } from '../common/StatusBadge';

interface EvidenceTableProps {
  files: EvidenceFileInfo[];
  selectedFileName?: string | null;
  onSelectFile?: (fileName: string) => void;
}

export function EvidenceTable({
  files,
  selectedFileName,
  onSelectFile,
}: EvidenceTableProps) {
  return (
    <div className="overflow-x-auto rounded-md border border-[#E2DFD7] bg-white shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
      <table className="w-full border-collapse text-left text-xs">
        <thead>
          <tr className="border-b border-[#E2DFD7] bg-[#F4F2EC] text-[11px] font-semibold tracking-wide text-[#525960] uppercase">
            <th className="px-4 py-2.5">File Name</th>
            <th className="px-3 py-2.5">Domain &amp; Grade</th>
            <th className="px-3 py-2.5">Parser / Format</th>
            <th className="px-3 py-2.5 text-right">Recs / Ents</th>
            <th className="px-3 py-2.5">Clock Offset</th>
            <th className="px-3 py-2.5">SHA-256 Digest</th>
            <th className="px-3 py-2.5">Support / Status</th>
            <th className="px-3 py-2.5 text-right">Time</th>
            {onSelectFile && <th className="px-4 py-2.5 text-right">Preview</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-[#EFECE5]">
          {files.map((file) => {
            const isSelected = selectedFileName === file.file_name;
            const cat = getCategoryStyle(file.evidence_category);
            const sev = getSeverityStyle(file.severity_grade);
            return (
              <tr
                key={file.file_id + file.file_name}
                className={`transition-colors duration-150 ${
                  isSelected ? 'bg-[#EFF7F8]' : 'hover:bg-[#FAF9F6]'
                }`}
              >
                <td
                  className={`px-4 py-2.5 font-medium text-[#1F2428] ${
                    isSelected ? 'border-l-3 border-l-[#0F5C66] pl-3.5' : `border-l-3 ${sev.borderLeftClass} pl-3.5`
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <FileCode2 className="h-3.5 w-3.5 shrink-0 text-[#0F5C66]" />
                    <span className="font-mono">{file.file_name}</span>
                  </div>
                  {file.parse_warnings.length > 0 && (
                    <div
                      className="mt-0.5 truncate text-[10px] text-[#A86408]"
                      title={file.parse_warnings.join(' | ')}
                    >
                      {file.parse_warnings[0]}
                    </div>
                  )}
                </td>
                <td className="px-3 py-2.5">
                  <div className="text-[10px] font-semibold text-[#1E4E79]">
                    {file.domain_category ?? 'CUSTOM DATASET'}
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-1">
                    <span
                      className={`inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-[10px] font-medium ${cat.badgeClass}`}
                    >
                      <span className={`h-1.5 w-1.5 rounded-full ${cat.dotClass}`} />
                      {cat.shortLabel}
                    </span>
                    <span
                      className={`inline-flex items-center rounded-sm border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${sev.badgeClass}`}
                    >
                      {sev.label}
                    </span>
                  </div>
                </td>
                <td className="px-3 py-2.5">
                  <span className="font-mono uppercase text-[#1F2428]">
                    .{file.file_type}
                  </span>
                  {file.parser_name && (
                    <div className="font-mono text-[10px] text-[#525960]">
                      {file.parser_name}
                    </div>
                  )}
                </td>
                <td className="px-3 py-2.5 text-right font-mono text-[#1F2428]">
                  <div>{file.record_count} rec</div>
                  <div className="text-[10px] text-[#525960]">
                    {file.entity_count ?? 0} ent · {file.line_count}L
                  </div>
                </td>
                <td className="px-3 py-2.5">
                  {file.clock_offset_seconds !== 0 ? (
                    <StatusBadge
                      label={`${file.clock_offset_seconds > 0 ? '+' : ''}${file.clock_offset_seconds}s`}
                      tone="warning"
                    />
                  ) : (
                    <span className="font-mono text-[11px] text-[#767D85]">0s</span>
                  )}
                </td>
                <td className="px-3 py-2.5">
                  <code
                    className="rounded bg-[#F6F5F1] px-1.5 py-0.5 font-mono text-[11px] text-[#525960]"
                    title={file.sha256}
                  >
                    {file.sha256.slice(0, 16)}…{file.sha256.slice(-8)}
                  </code>
                </td>
                <td className="px-3 py-2.5">
                  <div className="space-y-1">
                    <StatusBadge label={file.parse_status} />
                    {file.support_level && (
                      <div className="text-[9px] font-medium text-[#525960]">
                        {file.support_level}
                      </div>
                    )}
                  </div>
                </td>
                <td className="px-3 py-2.5 text-right font-mono text-[11px] text-[#525960]">
                  {file.processing_time_ms.toFixed(2)} ms
                </td>
                {onSelectFile && (
                  <td className="px-4 py-2.5 text-right">
                    <div className="inline-flex items-center justify-end gap-1.5">
                      <Link
                        to={`/entities?source=${encodeURIComponent(file.file_name)}`}
                        className="inline-flex items-center gap-1 rounded border border-[#D6D2C7] bg-white px-2 py-1 text-[11px] font-medium text-[#1E4E79] transition hover:border-[#1E4E79]"
                        title="View extracted entities from this evidence file"
                      >
                        <Fingerprint className="h-3 w-3" />
                        Entities
                      </Link>
                      <button
                        type="button"
                        onClick={() => onSelectFile(file.file_name)}
                        className="inline-flex items-center gap-1 rounded border border-[#D6D2C7] bg-white px-2.5 py-1 text-[11px] font-medium text-[#1F2428] transition hover:border-[#0F5C66] hover:text-[#0F5C66]"
                      >
                        <Eye className="h-3 w-3" />
                        Inspect
                      </button>
                    </div>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
