import {
  Activity,
  AlertOctagon,
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Clock,
  Edit3,
  FileText,
  FolderLock,
  MessagesSquare,
  Network,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Upload,
  X,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { StatusBadge } from '../components/common/StatusBadge';
import { useInvestigation } from '../hooks/useInvestigation';
import type { CaseOverview } from '../types';

const CASE_STATUS_OPTIONS = [
  'Active',
  'In Review',
  'Analyzed',
  'Closed',
  'Archived',
];

const CATEGORY_PRESETS = [
  'Phishing & UPI Fraud',
  'Insider Data Theft',
  'Account Takeover',
  'Financial Fraud',
  'Custom Dataset',
];

function getStatusTone(status: string) {
  const s = status.toLowerCase();
  if (s === 'analyzed' || s === 'active') return 'success' as const;
  if (s === 'in_review') return 'warning' as const;
  if (s === 'closed' || s === 'archived') return 'neutral' as const;
  return 'teal' as const;
}

export function CaseManagement() {
  const navigate = useNavigate();
  const {
    cases,
    activeCaseId,
    overview,
    loading,
    selectCase,
    createCustomInvestigation,
    uploadFiles,
    updateCaseMetadata,
    reanalyzeCase,
  } = useInvestigation();

  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [showCreateForm, setShowCreateForm] = useState(false);

  // Create case form state
  const [newTitle, setNewTitle] = useState('');
  const [newCategory, setNewCategory] = useState('CUSTOM DATASET');
  const [newDescription, setNewDescription] = useState('');
  const [newFiles, setNewFiles] = useState<File[]>([]);
  const [creating, setCreating] = useState(false);

  // Clock-drift parameter tuning per case
  const [tuningCaseId, setTuningCaseId] = useState<string | null>(null);
  const [offsetDrafts, setOffsetDrafts] = useState<Record<string, string>>({});

  // Edit case state
  const [editingCaseId, setEditingCaseId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [editCategory, setEditCategory] = useState('');
  const [editDescription, setEditDescription] = useState('');
  const [editStatus, setEditStatus] = useState('analyzed');
  const [savingEdit, setSavingEdit] = useState(false);

  const availableStatuses = useMemo(
    () => Array.from(new Set(cases.map((c) => c.status).filter(Boolean))).sort(),
    [cases],
  );

  const availableCategories = useMemo(
    () =>
      Array.from(
        new Set(cases.map((c) => c.investigation_category).filter((v): v is string => Boolean(v))),
      ).sort(),
    [cases],
  );

  const filteredCases = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return cases.filter((c) => {
      if (statusFilter !== 'all' && c.status.toLowerCase() !== statusFilter.toLowerCase()) {
        return false;
      }
      if (
        categoryFilter !== 'all' &&
        (c.investigation_category ?? '').toLowerCase() !== categoryFilter.toLowerCase()
      ) {
        return false;
      }
      if (q) {
        const hay = [
          c.case_id,
          c.title,
          c.investigation_category ?? '',
          c.description ?? '',
          c.status,
          c.risk_level,
          String(c.overall_risk_score),
          c.primary_suspect?.suspect_id ?? '',
          c.created_at_ist,
          `${c.total_files} files`,
          `${c.total_entities} entities`,
          `${c.total_relationships} links`,
          `${c.total_timeline_events} events`,
          `${c.total_findings} findings`,
          ...c.evidence_files.map((ef) => ef.file_name),
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [cases, searchQuery, statusFilter, categoryFilter]);

  function startEditing(c: CaseOverview) {
    setEditingCaseId(c.case_id);
    setEditTitle(c.title);
    setEditCategory(c.investigation_category ?? 'CUSTOM DATASET');
    setEditDescription(c.description ?? '');
    setEditStatus(c.status || 'analyzed');
  }

  async function handleCreateCase(e: React.FormEvent) {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setCreating(true);
    try {
      const created = await createCustomInvestigation({
        title: newTitle.trim(),
        investigationCategory: newCategory,
        description: newDescription.trim() || undefined,
        files: newFiles.length > 0 ? newFiles : undefined,
      });
      if (created) {
        setNewTitle('');
        setNewDescription('');
        setNewFiles([]);
        setShowCreateForm(false);
      }
    } finally {
      setCreating(false);
    }
  }

  function startTuning(c: CaseOverview) {
    if (tuningCaseId === c.case_id) {
      setTuningCaseId(null);
      return;
    }
    const initial: Record<string, string> = {};
    for (const ef of c.evidence_files) {
      const current = c.clock_offsets_applied?.[ef.file_name] ?? ef.clock_offset_seconds ?? 0;
      initial[ef.file_name] = String(current);
    }
    setOffsetDrafts(initial);
    setTuningCaseId(c.case_id);
  }

  async function handleApplyOffsets(caseId: string) {
    const parsed: Record<string, number> = {};
    for (const [fileName, raw] of Object.entries(offsetDrafts)) {
      const num = Number.parseInt(raw, 10);
      parsed[fileName] = Number.isFinite(num) ? num : 0;
    }
    await reanalyzeCase(caseId, parsed);
    setTuningCaseId(null);
  }

  async function handleSaveEdit(caseId: string) {
    setSavingEdit(true);
    try {
      const updated = await updateCaseMetadata(caseId, {
        title: editTitle.trim() || undefined,
        investigation_category: editCategory.trim() || undefined,
        description: editDescription.trim(),
        status: editStatus,
      });
      if (updated) {
        setEditingCaseId(null);
      }
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleOpenCaseAndGo(caseId: string, path: string) {
    if (activeCaseId !== caseId) {
      await selectCase(caseId);
    }
    navigate(path);
  }

  if (loading && cases.length === 0) {
    return <LoadingState title="Loading Case Management Directory" />;
  }

  const caseModules = [
    { label: 'Overview', to: '/', icon: Activity },
    { label: 'Evidence Vault', to: '/evidence', icon: FolderLock },
    { label: 'Communications', to: '/communications', icon: MessagesSquare },
    { label: 'Entities', to: '/entities', icon: Search },
    { label: 'Correlation Graph', to: '/graph', icon: Network },
    { label: 'Event Timeline', to: '/timeline', icon: Clock },
    { label: 'Findings', to: '/findings', icon: AlertOctagon },
    { label: 'Reports', to: '/reports', icon: FileText },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Case Management"
        badge={`${cases.length} Case${cases.length === 1 ? '' : 's'}`}
        subtitle="Manage all investigation cases here. Create, edit, update status, or open any case workspace."
        actions={
          <button
            type="button"
            onClick={() => setShowCreateForm((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-3.5 py-2 text-xs font-medium text-white transition hover:bg-[#0B4951]"
          >
            {showCreateForm ? <X className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
            {showCreateForm ? 'Cancel New Case' : 'New Investigation Case'}
          </button>
        }
      />

      {showCreateForm && (
        <form
          onSubmit={(e) => void handleCreateCase(e)}
          className="rounded-md border border-[#B8D7DA] bg-[#FAFDFD] p-5 shadow-xs"
        >
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#1F2428]">
              Create New Investigation Case
            </h2>
            <span className="text-[11px] text-[#525960]">
              Creates a separate case workspace ready for your files
            </span>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-[11px] font-semibold text-[#525960] uppercase">
                Case Title *
              </label>
              <input
                type="text"
                required
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                placeholder="e.g., Q4 Corporate Email Phishing & Wire Fraud"
                className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-3 py-2 text-[13px] text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[#525960] uppercase">
                Investigation Category
              </label>
              <select
                value={newCategory}
                onChange={(e) => setNewCategory(e.target.value)}
                className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-3 py-2 text-[13px] text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
              >
                {CATEGORY_PRESETS.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="block text-[11px] font-semibold text-[#525960] uppercase">
                Scope &amp; Case Notes
              </label>
              <textarea
                rows={2}
                value={newDescription}
                onChange={(e) => setNewDescription(e.target.value)}
                placeholder="Brief summary of incident scope, custodian devices, or initial lead..."
                className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-3 py-2 text-[13px] leading-relaxed text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-[11px] font-semibold text-[#525960] uppercase">
                Attach Evidence Files (Optional)
              </label>
              <input
                type="file"
                multiple
                onChange={(e) => setNewFiles(Array.from(e.target.files ?? []))}
                className="mt-1 block w-full rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs text-[#1F2428] file:mr-3 file:rounded file:border-0 file:bg-[#EFF7F8] file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-[#0B4A52]"
              />
              {newFiles.length > 0 && (
                <div className="mt-1.5 text-[11px] text-[#0F5C66]">
                  {newFiles.length} file(s) ready: {newFiles.map((f) => f.name).join(', ')}
                </div>
              )}
            </div>
          </div>
          <div className="mt-4 flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreateForm(false)}
              className="rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#525960] hover:bg-[#F6F5F1]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating || !newTitle.trim()}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#0B4951] disabled:opacity-50"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              {creating ? 'Creating Case...' : 'Create & Activate Case'}
            </button>
          </div>
        </form>
      )}

      {overview && (
        <section className="rounded-md border border-[#B8D7DA] bg-white p-5 shadow-[0_1px_2px_rgba(24,28,32,0.04)]">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#EFECE5] pb-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded bg-[#EFF7F8] px-2 py-0.5 text-[11px] font-semibold text-[#0B4A52] uppercase">
                  <Briefcase className="h-3 w-3" />
                  Active Case Layer
                </span>
                <span className="rounded border border-[#DDD9CE] bg-[#F6F5F1] px-2 py-0.5 font-mono text-xs font-semibold text-[#1F2428]">
                  {overview.case_id}
                </span>
                <StatusBadge label={overview.status} tone={getStatusTone(overview.status)} />
                {overview.investigation_category && (
                  <StatusBadge label={overview.investigation_category} tone="teal" />
                )}
              </div>
              <h2 className="text-base font-semibold text-[#1F2428]">{overview.title}</h2>
              {overview.description && (
                <p className="max-w-3xl text-[13px] leading-relaxed text-[#525960]">
                  {overview.description}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => startEditing(overview)}
                className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] hover:border-[#0F5C66]"
              >
                <Edit3 className="h-3.5 w-3.5" />
                Edit Metadata
              </button>
              <button
                type="button"
                onClick={() => void reanalyzeCase(overview.case_id)}
                className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] hover:border-[#0F5C66]"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Re-analyze Case
              </button>
            </div>
          </div>

          <div className="mt-4">
            <div className="mb-2 text-[11px] font-semibold tracking-wide text-[#525960] uppercase">
              Access Active Case Modules ({overview.case_id})
            </div>
            <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-4">
              {caseModules.map((mod) => {
                const Icon = mod.icon;
                return (
                  <Link
                    key={mod.to}
                    to={mod.to}
                    className="flex items-center justify-between rounded border border-[#E2DFD7] bg-[#FAF9F6] px-3 py-2 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66] hover:bg-[#EFF7F8]"
                  >
                    <span className="flex items-center gap-2">
                      <Icon className="h-3.5 w-3.5 text-[#0F5C66]" />
                      {mod.label}
                    </span>
                    <ArrowRight className="h-3.5 w-3.5 text-[#767D85]" />
                  </Link>
                );
              })}
            </div>
          </div>
        </section>
      )}

      <section className="rounded-md border border-[#E2DFD7] bg-white p-4">
        <div className="grid gap-3 md:grid-cols-4">
          <div className="md:col-span-2">
            <label className="block text-[11px] font-semibold text-[#525960] uppercase">
              Search Cases &amp; Metrics
            </label>
            <div className="relative mt-1">
              <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-[#767D85]" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search ID, title, status, risk, suspect, file, or counts..."
                className="w-full rounded border border-[#D6D2C7] bg-[#FAF9F6] py-1.5 pr-3 pl-8 text-[13px] text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
              />
            </div>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-[#525960] uppercase">
              Category
            </label>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-[13px] text-[#1F2428]"
            >
              <option value="all">All Categories</option>
              {availableCategories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-[#525960] uppercase">
              Lifecycle Status
            </label>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-[13px] text-[#1F2428]"
            >
              <option value="all">All Statuses ({cases.length})</option>
              {availableStatuses.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      {filteredCases.length === 0 ? (
        <EmptyState
          title="No Matching Cases"
          description="Adjust your search or status filter, or create a new investigation case."
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {filteredCases.map((c) => {
            const isActive = c.case_id === activeCaseId;
            const isEditing = editingCaseId === c.case_id;

            return (
              <div
                key={c.case_id}
                className={`rounded-md border p-5 transition ${
                  isActive
                    ? 'border-[#0F5C66] bg-[#FAFDFD] ring-1 ring-[#0F5C66]/40'
                    : 'border-[#E2DFD7] bg-white hover:border-[#CFC9BC]'
                }`}
              >
                {isEditing ? (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-semibold text-[#0F5C66]">
                        Editing {c.case_id}
                      </span>
                      <button
                        type="button"
                        onClick={() => setEditingCaseId(null)}
                        className="text-xs text-[#525960] hover:text-[#1F2428]"
                      >
                        Cancel
                      </button>
                    </div>
                    <div>
                      <label className="block text-[11px] font-medium text-[#525960]">
                        Title
                      </label>
                      <input
                        type="text"
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        className="mt-1 w-full rounded border border-[#D6D2C7] px-2.5 py-1.5 text-[13px] text-[#1F2428]"
                      />
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <label className="block text-[11px] font-medium text-[#525960]">
                          Category
                        </label>
                        <input
                          type="text"
                          value={editCategory}
                          onChange={(e) => setEditCategory(e.target.value)}
                          className="mt-1 w-full rounded border border-[#D6D2C7] px-2.5 py-1.5 text-xs text-[#1F2428]"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] font-medium text-[#525960]">
                          Status
                        </label>
                        <select
                          value={editStatus}
                          onChange={(e) => setEditStatus(e.target.value)}
                          className="mt-1 w-full rounded border border-[#D6D2C7] px-2.5 py-1.5 text-xs text-[#1F2428]"
                        >
                          {CASE_STATUS_OPTIONS.map((st) => (
                            <option key={st} value={st}>
                              {st}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>
                    <div>
                      <label className="block text-[11px] font-medium text-[#525960]">
                        Description
                      </label>
                      <textarea
                        rows={2}
                        value={editDescription}
                        onChange={(e) => setEditDescription(e.target.value)}
                        className="mt-1 w-full rounded border border-[#D6D2C7] px-2.5 py-1.5 text-[13px] leading-relaxed text-[#1F2428]"
                      />
                    </div>
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        disabled={savingEdit}
                        onClick={() => void handleSaveEdit(c.case_id)}
                        className="rounded bg-[#0F5C66] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#0B4951] disabled:opacity-50"
                      >
                        {savingEdit ? 'Saving...' : 'Save Changes'}
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="rounded border border-[#DDD9CE] bg-[#F6F5F1] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#1F2428]">
                            {c.case_id}
                          </span>
                          <StatusBadge label={c.status} tone={getStatusTone(c.status)} />
                          {c.scenario_id && (
                            <StatusBadge label="Synthetic Scenario" tone="info" />
                          )}
                          {isActive && (
                            <span className="inline-flex items-center gap-1 rounded bg-[#EFF7F8] px-2 py-0.5 text-[10px] font-semibold text-[#0B4A52] uppercase">
                              <ShieldCheck className="h-3 w-3" />
                              Active
                            </span>
                          )}
                        </div>
                        <h3 className="text-sm font-semibold text-[#1F2428]">{c.title}</h3>
                      </div>
                      <span className="font-mono text-xs font-semibold text-[#9F2D2D]">
                        Risk {c.overall_risk_score}/100
                      </span>
                    </div>

                    {c.description && (
                      <p className="mt-2 text-[13px] leading-relaxed text-[#525960]">
                        {c.description}
                      </p>
                    )}

                    <div className="mt-3 grid grid-cols-2 gap-2 rounded border border-[#EFECE5] bg-[#FAF9F6] p-2.5 text-center sm:grid-cols-5">
                      <div>
                        <div className="text-[10px] text-[#767D85] uppercase">Files</div>
                        <div className="font-mono text-xs font-semibold text-[#1F2428]">
                          {c.total_files}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-[#767D85] uppercase">Entities</div>
                        <div className="font-mono text-xs font-semibold text-[#1F2428]">
                          {c.total_entities}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-[#767D85] uppercase">Links</div>
                        <div className="font-mono text-xs font-semibold text-[#1F2428]">
                          {c.total_relationships}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-[#767D85] uppercase">Events</div>
                        <div className="font-mono text-xs font-semibold text-[#1F2428]">
                          {c.total_timeline_events}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-[#767D85] uppercase">Findings</div>
                        <div className="font-mono text-xs font-semibold text-[#9F2D2D]">
                          {c.total_findings}
                        </div>
                      </div>
                    </div>

                    {tuningCaseId === c.case_id && c.evidence_files.length > 0 && (
                      <div className="mt-3 space-y-2.5 rounded-md border border-[#B8D7DA] bg-[#FAFDFD] p-3">
                        <div className="flex items-center justify-between">
                          <span className="text-[11px] font-semibold text-[#0B4A52] uppercase">
                            Clock-Drift Offset Parameters (Seconds)
                          </span>
                          <button
                            type="button"
                            onClick={() => setTuningCaseId(null)}
                            className="text-[11px] text-[#525960] hover:text-[#1F2428]"
                          >
                            Close
                          </button>
                        </div>
                        <div className="grid gap-2 sm:grid-cols-2">
                          {c.evidence_files.map((ef) => (
                            <label
                              key={ef.file_name}
                              className="flex items-center justify-between gap-2 rounded border border-[#E2DFD7] bg-white px-2.5 py-1.5 text-xs"
                            >
                              <span className="truncate font-mono text-[11px] text-[#1F2428]" title={ef.file_name}>
                                {ef.file_name}
                              </span>
                              <input
                                type="number"
                                step={1}
                                value={offsetDrafts[ef.file_name] ?? '0'}
                                onChange={(e) =>
                                  setOffsetDrafts((prev) => ({
                                    ...prev,
                                    [ef.file_name]: e.target.value,
                                  }))
                                }
                                className="w-20 rounded border border-[#D6D2C7] px-2 py-0.5 text-right font-mono text-xs text-[#1F2428]"
                              />
                            </label>
                          ))}
                        </div>
                        <div className="flex justify-end">
                          <button
                            type="button"
                            onClick={() => void handleApplyOffsets(c.case_id)}
                            className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-3 py-1 text-xs font-medium text-white hover:bg-[#0B4951]"
                          >
                            <RefreshCw className="h-3 w-3" />
                            Apply &amp; Re-analyze
                          </button>
                        </div>
                      </div>
                    )}

                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#767D85]">
                      <span>Created: {c.created_at_ist} IST</span>
                      <div className="flex flex-wrap items-center gap-2">
                        <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#D6D2C7] bg-white px-2.5 py-1 text-xs font-medium text-[#1F2428] hover:border-[#0F5C66]">
                          <Upload className="h-3 w-3" />
                          Add Files
                          <input
                            type="file"
                            multiple
                            className="hidden"
                            onChange={(e) => {
                              const selected = Array.from(e.target.files ?? []);
                              if (selected.length > 0) {
                                void uploadFiles(selected, undefined, undefined, {
                                  caseId: c.case_id,
                                });
                              }
                              e.target.value = '';
                            }}
                          />
                        </label>
                        {c.evidence_files.length > 0 && (
                          <button
                            type="button"
                            onClick={() => startTuning(c)}
                            className={`inline-flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-medium ${
                              tuningCaseId === c.case_id
                                ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                                : 'border-[#D6D2C7] bg-white text-[#1F2428] hover:border-[#0F5C66]'
                            }`}
                          >
                            <SlidersHorizontal className="h-3 w-3" />
                            Offsets
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => startEditing(c)}
                          className="rounded border border-[#D6D2C7] bg-white px-2.5 py-1 text-xs font-medium text-[#1F2428] hover:border-[#0F5C66]"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => void reanalyzeCase(c.case_id)}
                          className="rounded border border-[#D6D2C7] bg-white px-2.5 py-1 text-xs font-medium text-[#1F2428] hover:border-[#0F5C66]"
                        >
                          Re-analyze
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleOpenCaseAndGo(c.case_id, '/')}
                          className="inline-flex items-center gap-1 rounded bg-[#0F5C66] px-3 py-1 text-xs font-medium text-white hover:bg-[#0B4951]"
                        >
                          {isActive ? 'Open Overview' : 'Activate & Open'}
                          <ArrowRight className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
