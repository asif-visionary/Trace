import { Clock, Filter, Layers, MessagesSquare, Network, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { EmptyState } from '../components/common/EmptyState';
import { ErrorState } from '../components/common/ErrorState';
import { PageHeader } from '../components/common/PageHeader';
import { CapabilityMatrixPanel } from '../components/evidence/CapabilityMatrixPanel';
import { EvidencePreview } from '../components/evidence/EvidencePreview';
import { EvidenceTable } from '../components/evidence/EvidenceTable';
import { EvidenceWizard } from '../components/evidence/EvidenceWizard';
import { useInvestigation } from '../hooks/useInvestigation';
import { api } from '../services/api';
import type { RetrievalResponse } from '../types';

export function EvidenceVault() {
  const {
    overview,
    activeCaseId,
    capabilities,
    processingStatus,
    uploadFiles,
    createCustomInvestigation,
  } = useInvestigation();

  const [searchParams] = useSearchParams();
  const initialFileParam = searchParams.get('file');
  const initialLineParam = searchParams.get('line');

  const [selectedFile, setSelectedFile] = useState<string | null>(initialFileParam);
  const [highlightLine, setHighlightLine] = useState<number | null>(
    initialLineParam && !Number.isNaN(Number(initialLineParam))
      ? Number(initialLineParam)
      : null,
  );
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResult, setSearchResult] = useState<RetrievalResponse | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const [showCapabilities, setShowCapabilities] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [supportFilter, setSupportFilter] = useState<string>('ALL');
  const [formatFilter, setFormatFilter] = useState<string>('ALL');
  const [inventorySearch, setInventorySearch] = useState<string>('');

  const availableFormats = useMemo(() => {
    const files = overview?.evidence_files ?? [];
    return Array.from(new Set(files.map((f) => `.${f.file_type.toLowerCase()}`))).sort();
  }, [overview]);

  const filteredFiles = useMemo(() => {
    const files = overview?.evidence_files ?? [];
    const q = inventorySearch.trim().toLowerCase();
    return files.filter((f) => {
      if (categoryFilter !== 'ALL' && (f.domain_category ?? 'CUSTOM DATASET') !== categoryFilter) {
        return false;
      }
      if (supportFilter !== 'ALL' && (f.support_level ?? 'FULLY SUPPORTED') !== supportFilter) {
        return false;
      }
      if (formatFilter !== 'ALL' && `.${f.file_type.toLowerCase()}` !== formatFilter) {
        return false;
      }
      if (q) {
        const hay = [
          f.file_name,
          f.file_type,
          f.parser_name ?? '',
          f.sha256,
          f.evidence_category ?? '',
          f.support_level ?? '',
          f.parse_status ?? '',
          `${f.line_count} lines`,
          `${f.record_count} records`,
          `${f.clock_offset_seconds}s`,
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [overview, categoryFilter, supportFilter, formatFilter, inventorySearch]);

  const effectiveFile =
    selectedFile ?? filteredFiles[0]?.file_name ?? overview?.evidence_files[0]?.file_name ?? null;

  async function handleSearch() {
    if (!activeCaseId || !searchQuery.trim()) return;
    setSearching(true);
    setSearchError(null);
    try {
      const res = await api.searchCaseEvidence(activeCaseId, searchQuery.trim());
      setSearchResult(res);
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : 'Search failed');
    } finally {
      setSearching(false);
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Evidence Vault & Custom Intake"
        badge={activeCaseId ?? undefined}
        subtitle="Upload, review, and check all evidence files for this case, and inspect any file line by line."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowCapabilities((s) => !s)}
              className={`inline-flex items-center gap-1.5 rounded border px-3 py-1.5 text-xs font-medium transition-colors ${
                showCapabilities
                  ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                  : 'border-[#D6D2C7] bg-white text-[#1F2428] hover:border-[#0F5C66]'
              }`}
            >
              <Layers className="h-3.5 w-3.5" />
              {showCapabilities ? 'Hide Capability Matrix' : 'Capability Matrix'}
            </button>
            <Link
              to="/communications"
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition-colors hover:border-[#0F5C66] hover:text-[#0F5C66]"
            >
              <MessagesSquare className="h-3.5 w-3.5" />
              Communications Hub
            </Link>
            <Link
              to="/timeline?preset=suspicious-all"
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition-colors hover:border-[#0F5C66] hover:text-[#0F5C66]"
            >
              <Clock className="h-3.5 w-3.5" />
              Flagged Timeline
            </Link>
            <Link
              to="/graph"
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition-colors hover:border-[#0F5C66] hover:text-[#0F5C66]"
            >
              <Network className="h-3.5 w-3.5" />
              Correlation Graph
            </Link>
          </div>
        }
      />

      {showCapabilities && <CapabilityMatrixPanel capabilities={capabilities} />}

      <div className="grid gap-5 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <EvidenceWizard
            capabilities={capabilities}
            activeCaseId={activeCaseId}
            activeCaseLabel={
              overview?.scenario_id === 'scenario_a'
                ? 'Scenario A'
                : overview?.scenario_id === 'scenario_b'
                  ? 'Scenario B'
                  : overview?.title
            }
            uploading={processingStatus === 'uploading'}
            onCreateCustomCase={createCustomInvestigation}
            onUploadToCase={uploadFiles}
            onCompleted={(ov) => {
              if (ov.evidence_files.length > 0) {
                setSelectedFile(ov.evidence_files[0].file_name);
                setHighlightLine(null);
                setSearchResult(null);
              }
            }}
          />
        </div>

        <section className="flex flex-col rounded-md border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
          <div className="border-b border-[#EFECE5] pb-3">
            <h2 className="text-sm font-semibold text-[#1F2428]">
              Keyword &amp; Identifier Retrieval
            </h2>
            <p className="mt-0.5 text-[11px] text-[#525960]">
              Query raw ingested lines across all case files (IP, UPI, transaction ID, token, URL, account) and jump to the matching line.
            </p>
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void handleSearch();
              }}
              disabled={!activeCaseId}
              placeholder="Search any IP, account, phone, email, or phrase..."
              className="min-w-[180px] flex-1 rounded border border-[#D6D2C7] bg-[#FAF9F6] px-3 py-1.5 font-mono text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none disabled:opacity-60"
            />
            <button
              type="button"
              disabled={!activeCaseId || searching || !searchQuery.trim()}
              onClick={() => void handleSearch()}
              className="inline-flex items-center gap-1.5 rounded bg-[#1E4E79] px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-[#173D5F] disabled:opacity-50"
            >
              <Search className="h-3.5 w-3.5" />
              {searching ? 'Searching...' : 'Search'}
            </button>
          </div>

          {searchError && (
            <div className="mt-3">
              <ErrorState message={searchError} />
            </div>
          )}

          {searchResult ? (
            <div className="mt-3 flex-1 space-y-2">
              <div className="text-[11px] font-medium text-[#525960]">
                Found {searchResult.total_matches} matching line(s) for{' '}
                <code className="rounded bg-[#F6F5F1] px-1 font-mono text-[#1F2428]">
                  {searchResult.query}
                </code>
              </div>
              {searchResult.matches.length === 0 ? (
                <p className="text-xs text-[#767D85]">No matching lines found.</p>
              ) : (
                <div className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
                  {searchResult.matches.map((m, idx) => (
                    <button
                      key={`${m.file_name}:${m.line_number}:${idx}`}
                      type="button"
                      onClick={() => {
                        setSelectedFile(m.file_name);
                        setHighlightLine(m.line_number);
                      }}
                      className="w-full rounded border border-[#E2DFD7] bg-[#FAF9F6] px-3 py-2 text-left transition hover:border-[#0F5C66]"
                    >
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-mono font-semibold text-[#1E4E79]">
                          {m.file_name}:{m.line_number}
                        </span>
                        <span className="font-mono text-[#767D85]">
                          score {m.score.toFixed(2)}
                        </span>
                      </div>
                      <p className="mt-1 truncate font-mono text-[11px] text-[#1F2428]">
                        {m.snippet}
                      </p>
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="mt-3 flex flex-1 items-center justify-center rounded border border-dashed border-[#E2DFD7] bg-[#FAF9F6] p-4 text-center text-[11px] text-[#767D85]">
              Enter an identifier or keyword above to retrieve exact source file lines ranked by relevance.
            </div>
          )}
        </section>
      </div>

      {!overview ? (
        <EmptyState
          title="No Evidence Inventory Loaded"
          description="Create a Custom Investigation above, upload files, or load a synthetic scenario from the header selector."
        />
      ) : (
        <>
          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Filter className="h-4 w-4 text-[#0F5C66]" />
                <h2 className="text-sm font-semibold text-[#1F2428]">
                  Preserved Evidence Inventory ({filteredFiles.length} / {overview.evidence_files.length} files)
                </h2>
              </div>
              <span className="text-[11px] text-[#525960]">
                Original uploaded bytes and timestamps are preserved unmodified.
              </span>
            </div>

            <div className="grid gap-2.5 rounded-md border border-[#E2DFD7] bg-white p-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="block text-[10px] font-semibold text-[#767D85] uppercase">
                  Category Filter
                </label>
                <select
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                  className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428]"
                >
                  <option value="ALL">All Evidence</option>
                  {(capabilities?.categories ?? []).map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[10px] font-semibold text-[#767D85] uppercase">
                  Capability Filter
                </label>
                <select
                  value={supportFilter}
                  onChange={(e) => setSupportFilter(e.target.value)}
                  className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428]"
                >
                  <option value="ALL">All Support Levels</option>
                  {(capabilities?.support_levels ?? ['FULLY SUPPORTED', 'PARTIALLY SUPPORTED', 'NOT SUPPORTED']).map((lvl) => (
                    <option key={lvl} value={lvl}>
                      {lvl}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[10px] font-semibold text-[#767D85] uppercase">
                  Format Filter
                </label>
                <select
                  value={formatFilter}
                  onChange={(e) => setFormatFilter(e.target.value)}
                  className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 font-mono text-xs text-[#1F2428]"
                >
                  <option value="ALL">All Formats</option>
                  {availableFormats.map((fmt) => (
                    <option key={fmt} value={fmt}>
                      {fmt}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[10px] font-semibold text-[#767D85] uppercase">
                  Search Inventory
                </label>
                <input
                  type="text"
                  value={inventorySearch}
                  onChange={(e) => setInventorySearch(e.target.value)}
                  placeholder="Search by file name, type, or checksum..."
                  className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428]"
                />
              </div>
            </div>

            <EvidenceTable
              files={filteredFiles}
              selectedFileName={effectiveFile}
              onSelectFile={(fname) => {
                setSelectedFile(fname);
                setHighlightLine(null);
              }}
            />
          </section>

          {activeCaseId && (
            <section className="space-y-2">
              <h2 className="text-sm font-semibold text-[#1F2428]">
                Source File Preview (1-Based Provenance Lines)
              </h2>
              <EvidencePreview
                caseId={activeCaseId}
                fileName={effectiveFile}
                highlightLine={highlightLine}
              />
            </section>
          )}
        </>
      )}
    </div>
  );
}
