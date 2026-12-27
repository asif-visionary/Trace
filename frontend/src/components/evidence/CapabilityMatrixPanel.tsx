import { CheckCircle2, Info, Layers, ShieldAlert, XCircle } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { EvidenceCapabilitiesResponse } from '../../types';

interface CapabilityMatrixPanelProps {
  capabilities: EvidenceCapabilitiesResponse | null;
}

function SupportPill({ level }: { level: string }) {
  if (level === 'FULLY SUPPORTED') {
    return (
      <span className="inline-flex items-center gap-1 rounded-sm border border-[#B5DFCA] bg-[#ECF8F1] px-2 py-0.5 text-[10px] font-semibold text-[#15623E]">
        <CheckCircle2 className="h-3 w-3" />
        Fully Supported
      </span>
    );
  }
  if (level === 'PARTIALLY SUPPORTED') {
    return (
      <span className="inline-flex items-center gap-1 rounded-sm border border-[#E7CFA6] bg-[#FEF7EA] px-2 py-0.5 text-[10px] font-semibold text-[#A86408]">
        <Info className="h-3 w-3" />
        Partially Supported
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-sm border border-[#E5B5B5] bg-[#FDF1F1] px-2 py-0.5 text-[10px] font-semibold text-[#9F2D2D]">
      <XCircle className="h-3 w-3" />
      Not Supported
    </span>
  );
}

export function CapabilityMatrixPanel({ capabilities }: CapabilityMatrixPanelProps) {
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [supportFilter, setSupportFilter] = useState<string>('ALL');
  const [formatFilter, setFormatFilter] = useState<string>('ALL');

  const allExtensions = useMemo(() => {
    if (!capabilities) return [];
    const exts = new Set<string>();
    for (const item of capabilities.capabilities) {
      for (const e of item.supported_extensions) exts.add(e);
    }
    return Array.from(exts).sort();
  }, [capabilities]);

  const filtered = useMemo(() => {
    if (!capabilities) return [];
    return capabilities.capabilities.filter((item) => {
      if (categoryFilter !== 'ALL' && item.evidence_category !== categoryFilter) return false;
      if (supportFilter !== 'ALL' && item.support_level !== supportFilter) return false;
      if (formatFilter !== 'ALL' && !item.supported_extensions.includes(formatFilter)) {
        return false;
      }
      return true;
    });
  }, [capabilities, categoryFilter, supportFilter, formatFilter]);

  if (!capabilities) {
    return (
      <div className="rounded-md border border-[#E2DFD7] bg-white p-4 text-xs text-[#525960]">
        Loading central backend evidence capability registry...
      </div>
    );
  }

  return (
    <section className="rounded-md border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EFECE5] pb-3">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-[#0F5C66]" />
          <div>
            <h2 className="text-sm font-semibold text-[#1F2428]">
              Evidence Capability Registry
            </h2>
            <p className="text-[11px] text-[#525960]">
              Live backend format capabilities ({capabilities.capabilities.length} types) · Max file size:{' '}
              {(capabilities.max_upload_bytes / (1024 * 1024)).toFixed(0)} MB · OCR:{' '}
              {capabilities.ocr_engine_available ? 'Installed' : 'Not Installed (metadata-only)'}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => {
            setCategoryFilter('ALL');
            setSupportFilter('ALL');
            setFormatFilter('ALL');
          }}
          className="text-[11px] font-medium text-[#0F5C66] hover:underline"
        >
          Reset Capability Filters
        </button>
      </div>

      <div className="mt-3 space-y-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setCategoryFilter('ALL')}
            className={`rounded border px-2 py-0.5 text-[11px] font-medium ${
              categoryFilter === 'ALL'
                ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                : 'border-[#D6D2C7] bg-white text-[#525960]'
            }`}
          >
            All Categories
          </button>
          {capabilities.categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={`rounded border px-2 py-0.5 text-[11px] font-medium ${
                categoryFilter === cat
                  ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                  : 'border-[#D6D2C7] bg-white text-[#525960] hover:border-[#0F5C66]'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label
              htmlFor="cap-support-filter"
              className="block text-[10px] font-semibold text-[#767D85] uppercase"
            >
              Filter by Support Level
            </label>
            <select
              id="cap-support-filter"
              value={supportFilter}
              onChange={(e) => setSupportFilter(e.target.value)}
              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428]"
            >
              <option value="ALL">All Support Levels</option>
              {capabilities.support_levels.map((lvl) => (
                <option key={lvl} value={lvl}>
                  {lvl}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label
              htmlFor="cap-format-filter"
              className="block text-[10px] font-semibold text-[#767D85] uppercase"
            >
              Filter by File Format
            </label>
            <select
              id="cap-format-filter"
              value={formatFilter}
              onChange={(e) => setFormatFilter(e.target.value)}
              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 font-mono text-xs text-[#1F2428]"
            >
              <option value="ALL">All Formats</option>
              {allExtensions.map((ext) => (
                <option key={ext} value={ext}>
                  {ext}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="mt-3 overflow-x-auto rounded border border-[#E2DFD7]">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-[#E2DFD7] bg-[#F4F2EC] text-[10px] font-semibold tracking-wide text-[#525960] uppercase">
              <th className="px-3 py-2">Category &amp; Evidence Type</th>
              <th className="px-3 py-2">Formats</th>
              <th className="px-3 py-2">Parser</th>
              <th className="px-3 py-2">Support Level</th>
              <th className="px-3 py-2">Extractable Details &amp; Limitations</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EFECE5]">
            {filtered.map((item) => (
              <tr key={item.capability_id} className="align-top hover:bg-[#FAF9F6]">
                <td className="px-3 py-2">
                  <div className="text-[10px] font-semibold text-[#0F5C66] uppercase">
                    {item.evidence_category}
                  </div>
                  <div className="font-medium text-[#1F2428]">{item.evidence_type}</div>
                </td>
                <td className="px-3 py-2 font-mono text-[11px] text-[#1E4E79]">
                  {item.supported_extensions.join(', ')}
                </td>
                <td className="px-3 py-2 font-mono text-[11px] text-[#525960]">
                  {item.parser_used}
                  {item.manual_mapping_required && (
                    <div className="mt-0.5 text-[10px] text-[#A86408]">
                      Mapping wizard supported
                    </div>
                  )}
                </td>
                <td className="px-3 py-2">
                  <SupportPill level={item.support_level} />
                </td>
                <td className="px-3 py-2 text-[11px] text-[#31373D]">
                  {item.extractable_information.length > 0 && (
                    <ul className="list-disc space-y-0.5 pl-4">
                      {item.extractable_information.map((info) => (
                        <li key={info}>{info}</li>
                      ))}
                    </ul>
                  )}
                  {item.known_limitations.map((lim) => (
                    <div
                      key={lim}
                      className="mt-1 flex items-start gap-1 text-[10px] text-[#6B4005]"
                    >
                      <ShieldAlert className="mt-0.5 h-3 w-3 shrink-0 text-[#A86408]" />
                      <span>{lim}</span>
                    </div>
                  ))}
                  {item.additional_software_required && (
                    <div className="mt-1 font-mono text-[10px] text-[#9F2D2D]">
                      Requires: {item.additional_software_required}
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
