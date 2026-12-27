import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  FileUp,
  FolderPlus,
  KeyRound,
  Loader2,
  ShieldCheck,
  Sliders,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { useMemo, useRef, useState, type DragEvent } from 'react';
import { api } from '../../services/api';
import type {
  CaseOverview,
  EvidenceCapabilitiesResponse,
  EvidenceInspectResponse,
  FieldMappingConfig,
} from '../../types';

interface EvidenceWizardProps {
  capabilities: EvidenceCapabilitiesResponse | null;
  activeCaseId: string | null;
  activeCaseLabel?: string | null;
  uploading: boolean;
  onCreateCustomCase: (params: {
    title: string;
    description?: string;
    investigationCategory?: string;
    files?: File[];
    clockOffsets?: Record<string, number>;
    fieldMappings?: FieldMappingConfig[];
    fileCategories?: Record<string, string>;
    whatsappKey?: string;
  }) => Promise<CaseOverview | null>;
  onUploadToCase: (
    files: File[],
    title?: string,
    clockOffsets?: Record<string, number>,
    options?: {
      caseId?: string;
      description?: string;
      investigationCategory?: string;
      fieldMappings?: FieldMappingConfig[];
      fileCategories?: Record<string, string>;
      whatsappKey?: string;
    },
  ) => Promise<CaseOverview | null>;
  onCompleted?: (ov: CaseOverview) => void;
}

type WizardStep = 1 | 2 | 3 | 4;

type WizardStatus =
  | 'Pending'
  | 'Inspecting'
  | 'Mapping Required'
  | 'Ready'
  | 'Processing'
  | 'Processed'
  | 'Partially Processed'
  | 'Rejected'
  | 'Failed';

const STEPS: { step: WizardStep; label: string }[] = [
  { step: 1, label: 'Investigation Details' },
  { step: 2, label: 'Add Evidence' },
  { step: 3, label: 'Review and Configure' },
  { step: 4, label: 'Confirm and Analyze' },
];

const TIMEZONE_OPTIONS = [
  'UTC',
  'Asia/Kolkata',
  'America/New_York',
  'Europe/London',
  'Asia/Singapore',
];

const INVESTIGATION_TYPES = [
  'Custom Multi-Source Case',
  'Kaggle / Public Dataset Import',
  'Phishing & Financial Fraud',
  'Insider Threat & Account Takeover',
  'Incident Triage',
];

function formatCategoryLabel(raw: string): string {
  const acronyms = new Set(['SMS', 'VPN', 'CSV', 'JSON', 'SQL', 'API', 'URL', 'PCAP']);
  return raw
    .replace(/_/g, ' ')
    .split(/\s+/)
    .map((w) => (acronyms.has(w.toUpperCase()) ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1).toLowerCase()))
    .join(' ');
}

const FALLBACK_CATEGORIES = [
  'MIXED EVIDENCE',
  'WHATSAPP',
  'EMAIL',
  'COMMUNICATION',
  'FINANCIAL AND TRANSACTION',
  'NETWORK',
  'DIGITAL DEVICE',
  'DOCUMENT AND FILE',
  'SOCIAL MEDIA AND ONLINE ACTIVITY',
  'CUSTOM DATASET',
];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function getExtension(fileName: string): string {
  const idx = fileName.lastIndexOf('.');
  return idx >= 0 ? fileName.slice(idx).toLowerCase() : '';
}

function inferQuickCapability(
  fileName: string,
  capabilities: EvidenceCapabilitiesResponse | null,
) {
  const ext = getExtension(fileName);
  const lowerName = fileName.toLowerCase();
  if (!capabilities) {
    return {
      ext: ext || '(none)',
      category: lowerName.includes('whatsapp') ? 'WHATSAPP' : 'MIXED EVIDENCE',
      supportLevel: ext ? 'FULLY SUPPORTED' : 'NOT SUPPORTED',
      parserName: 'auto-detect',
    };
  }
  const matches = capabilities.capabilities.filter((c) =>
    c.supported_extensions.includes(ext),
  );
  if (matches.length === 0) {
    return {
      ext: ext || '(none)',
      category: 'CUSTOM DATASET',
      supportLevel: 'NOT SUPPORTED',
      parserName: 'unsupported',
    };
  }
  const preferred =
    matches.find((m) =>
      lowerName.includes('whatsapp') && m.evidence_category === 'WHATSAPP',
    ) ??
    matches.find((m) => m.support_level === 'FULLY SUPPORTED') ??
    matches[0];
  return {
    ext: ext || '(none)',
    category: preferred.evidence_category,
    supportLevel: preferred.support_level,
    parserName: preferred.parser_used,
  };
}

export function EvidenceWizard({
  capabilities,
  activeCaseId,
  activeCaseLabel,
  uploading,
  onCreateCustomCase,
  onUploadToCase,
  onCompleted,
}: EvidenceWizardProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);

  // Continuous 4-stage stepper
  const [step, setStep] = useState<WizardStep>(1);
  const [status, setStatus] = useState<WizardStatus>('Pending');

  // Step 1 — Investigation Details
  const [mode, setMode] = useState<'custom_new' | 'attach_current'>('custom_new');
  const [caseTitle, setCaseTitle] = useState('');
  const [caseDescription, setCaseDescription] = useState('');
  const [investigationCategory, setInvestigationCategory] = useState('MIXED EVIDENCE');
  const [investigationType, setInvestigationType] = useState(INVESTIGATION_TYPES[0]);

  // Step 2 — Add Evidence
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [dragActive, setDragActive] = useState(false);

  // Step 3 — Review & Configure
  const [inspectResult, setInspectResult] = useState<EvidenceInspectResponse | null>(null);
  const [fileMappings, setFileMappings] = useState<Record<string, Record<string, string>>>({});
  const [fileTimezones, setFileTimezones] = useState<Record<string, string>>({});
  const [fileTsFormats, setFileTsFormats] = useState<Record<string, string>>({});
  const [fileCategories, setFileCategories] = useState<Record<string, string>>({});
  const [clockRows, setClockRows] = useState<
    Record<string, { value: string; unit: 'seconds' | 'minutes' }>
  >({});
  const [showAdvancedOffsets, setShowAdvancedOffsets] = useState(false);
  const [advancedOffsetsJson, setAdvancedOffsetsJson] = useState('');
  const [whatsappKey, setWhatsappKey] = useState('');
  const [expandedFile, setExpandedFile] = useState<string | null>(null);

  const [localError, setLocalError] = useState<string | null>(null);

  const categoryChoices = useMemo(() => {
    const base = capabilities?.categories ?? FALLBACK_CATEGORIES;
    return Array.from(new Set(['MIXED EVIDENCE', 'WHATSAPP', ...base]));
  }, [capabilities]);

  const acceptList =
    capabilities?.supported_extensions.join(',') ??
    '.csv,.json,.ndjson,.log,.txt,.eml,.mbox,.xml,.xlsx,.pdf,.docx,.pcap,.pcapng,.sqlite,.db,.jpg,.jpeg,.png,.crypt12,.crypt14,.crypt15';

  const hasEncryptedBackup = useMemo(
    () =>
      selectedFiles.some((f) => {
        const ext = getExtension(f.name);
        return ext === '.crypt12' || ext === '.crypt14' || ext === '.crypt15';
      }),
    [selectedFiles],
  );

  function addFiles(incoming: FileList | null) {
    if (!incoming) return;
    setLocalError(null);
    const incomingList = Array.from(incoming);
    setSelectedFiles((prev) => {
      const seen = new Set(prev.map((f) => `${f.name}:${f.size}`));
      const merged = [...prev];
      for (const f of incomingList) {
        if (!seen.has(`${f.name}:${f.size}`)) {
          merged.push(f);
        }
      }
      return merged;
    });
    setInspectResult(null);
    setStatus('Pending');
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    addFiles(e.dataTransfer.files);
  }

  function buildClockOffsetsSeconds(): {
    offsets: Record<string, number>;
    error: string | null;
  } {
    const offsets: Record<string, number> = {};
    for (const file of selectedFiles) {
      const entry = clockRows[file.name];
      if (!entry || !entry.value.trim()) continue;
      const numeric = Number(entry.value);
      if (Number.isNaN(numeric)) {
        return {
          offsets: {},
          error: `Clock offset for "${file.name}" must be a numeric value.`,
        };
      }
      const seconds =
        entry.unit === 'minutes' ? Math.trunc(numeric * 60) : Math.trunc(numeric);
      if (seconds !== 0) {
        offsets[file.name] = seconds;
      }
    }

    if (showAdvancedOffsets && advancedOffsetsJson.trim()) {
      try {
        const obj = JSON.parse(advancedOffsetsJson) as Record<string, unknown>;
        if (typeof obj !== 'object' || obj === null || Array.isArray(obj)) {
          return {
            offsets: {},
            error: 'Advanced clock offsets must be a JSON object such as {"vpn_auth.csv": -120}.',
          };
        }
        for (const [k, v] of Object.entries(obj)) {
          const num = Number(v);
          if (Number.isNaN(num)) {
            return {
              offsets: {},
              error: `Advanced clock offset for "${k}" must be an integer in seconds.`,
            };
          }
          offsets[k] = Math.trunc(num);
        }
      } catch {
        return { offsets: {}, error: 'Advanced clock offsets JSON is invalid.' };
      }
    }

    return { offsets, error: null };
  }

  async function goToStep3Review() {
    setLocalError(null);
    if (selectedFiles.length === 0) {
      if (mode === 'attach_current') {
        setLocalError('Select at least one evidence file before continuing.');
        return;
      }
      setInspectResult(null);
      setStatus('Ready');
      setStep(3);
      return;
    }

    setStatus('Inspecting');
    try {
      const defaultCat =
        investigationCategory === 'MIXED EVIDENCE' ? 'CUSTOM DATASET' : investigationCategory;
      const res = await api.inspectEvidence(selectedFiles, defaultCat);
      setInspectResult(res);

      const initialMaps: Record<string, Record<string, string>> = {};
      const initialTz: Record<string, string> = {};
      const initialCats: Record<string, string> = { ...fileCategories };
      let needsAnyMapping = false;
      let anySupported = false;

      for (const fp of res.files) {
        if (fp.is_supported) anySupported = true;
        if (fp.mapping_required) needsAnyMapping = true;
        initialMaps[fp.file_name] = {
          ...(fp.suggested_mappings ?? {}),
          ...(fileMappings[fp.file_name] ?? {}),
        };
        initialTz[fp.file_name] = fileTimezones[fp.file_name] || 'UTC';
        if (!initialCats[fp.file_name]) {
          initialCats[fp.file_name] = fp.detected_category;
        }
      }
      setFileMappings(initialMaps);
      setFileTimezones(initialTz);
      setFileCategories(initialCats);
      setExpandedFile(res.files[0]?.file_name ?? null);

      if (!anySupported) {
        setStatus('Rejected');
        setLocalError(
          res.files.map((f) => `${f.file_name}: ${f.warnings.join(' ')}`).join(' | '),
        );
      } else if (needsAnyMapping) {
        setStatus('Mapping Required');
      } else {
        setStatus('Ready');
      }
      setStep(3);
    } catch (err) {
      setStatus('Failed');
      setLocalError(err instanceof Error ? err.message : 'File inspection failed.');
    }
  }

  function goToStep4Confirm() {
    setLocalError(null);
    const { error } = buildClockOffsetsSeconds();
    if (error) {
      setLocalError(error);
      return;
    }
    setStep(4);
  }

  async function handleConfirmAndProcess() {
    setLocalError(null);
    if (selectedFiles.length === 0 && mode === 'attach_current') {
      setLocalError('Select at least one evidence file to analyze.');
      return;
    }

    const { offsets, error } = buildClockOffsetsSeconds();
    if (error) {
      setLocalError(error);
      return;
    }

    const mappingConfigs: FieldMappingConfig[] = Array.from(
      new Set([...Object.keys(fileMappings), ...selectedFiles.map((f) => f.name)]),
    ).map((fname) => ({
      file_name: fname,
      field_map: fileMappings[fname] ?? {},
      timestamp_format: fileTsFormats[fname]?.trim() || null,
      timezone: fileTimezones[fname] || 'UTC',
      evidence_category: fileCategories[fname] || null,
    }));

    setStatus('Processing');
    const finalDescription = caseDescription.trim()
      ? `${caseDescription.trim()} [${investigationType}]`
      : `Investigation type: ${investigationType}`;

    const ov =
      mode === 'custom_new'
        ? await onCreateCustomCase({
            title: caseTitle.trim() || 'Custom Digital Forensics Investigation',
            description: finalDescription,
            investigationCategory:
              investigationCategory === 'MIXED EVIDENCE'
                ? 'CUSTOM DATASET'
                : investigationCategory,
            files: selectedFiles,
            clockOffsets: Object.keys(offsets).length > 0 ? offsets : undefined,
            fieldMappings: mappingConfigs,
            fileCategories,
            whatsappKey: whatsappKey.trim() || undefined,
          })
        : await onUploadToCase(
            selectedFiles,
            caseTitle.trim() || undefined,
            Object.keys(offsets).length > 0 ? offsets : undefined,
            {
              caseId: activeCaseId ?? undefined,
              description: finalDescription,
              investigationCategory:
                investigationCategory === 'MIXED EVIDENCE'
                  ? 'CUSTOM DATASET'
                  : investigationCategory,
              fieldMappings: mappingConfigs,
              fileCategories,
              whatsappKey: whatsappKey.trim() || undefined,
            },
          );

    // Ensure any temporary backup key never remains in component state
    setWhatsappKey('');

    if (!ov) {
      setStatus('Failed');
      return;
    }

    const hasWarnings = ov.evidence_files.some(
      (f) => f.parse_status === 'partial' || f.parse_warnings.length > 0,
    );
    setStatus(hasWarnings ? 'Partially Processed' : 'Processed');
    setSelectedFiles([]);
    setInspectResult(null);
    setCaseTitle('');
    setCaseDescription('');
    setClockRows({});
    setAdvancedOffsetsJson('');
    setStep(1);
    if (onCompleted) onCompleted(ov);
  }

  const { offsets: previewOffsets } = buildClockOffsetsSeconds();
  const totalBytes = selectedFiles.reduce((acc, f) => acc + f.size, 0);
  const allWarnings = inspectResult?.files.flatMap((f) => f.warnings) ?? [];

  return (
    <section className="rounded-md border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
      {/* Header + Progress Indicator */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EFECE5] pb-3">
        <div className="flex items-center gap-2">
          <FolderPlus className="h-4 w-4 text-[#0F5C66]" />
          <div>
            <h2 className="text-sm font-semibold text-[#1F2428]">
              Evidence Intake Workflow
            </h2>
            <p className="text-[11px] text-[#525960]">
              Create a new investigation or add evidence files to the active investigation ({step}/4)
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="rounded-sm border border-[#D6D2C7] bg-[#F8F7F4] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#1F2428]">
            Step {step}/4
          </span>
          <span
            className={`rounded-sm border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
              status === 'Processed'
                ? 'border-[#B5DFCA] bg-[#ECF8F1] text-[#15623E]'
                : status === 'Partially Processed' || status === 'Mapping Required'
                  ? 'border-[#E7CFA6] bg-[#FEF7EA] text-[#A86408]'
                  : status === 'Rejected' || status === 'Failed'
                    ? 'border-[#E5B5B5] bg-[#FDF1F1] text-[#9F2D2D]'
                    : 'border-[#B8D7DA] bg-[#EFF7F8] text-[#0B4A52]'
            }`}
          >
            {status}
          </span>
        </div>
      </div>

      {/* Continuous 4-Stage Stepper Bar */}
      <nav aria-label="Evidence intake stages" className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {STEPS.map(({ step: idx, label }) => {
          const isCurrent = step === idx;
          const isCompleted = step > idx;
          return (
            <button
              key={idx}
              type="button"
              onClick={() => {
                if (idx === 1) setStep(1);
                if (idx === 2) setStep(2);
                if (idx === 3 && (inspectResult || selectedFiles.length === 0)) setStep(3);
                if (idx === 4 && inspectResult) setStep(4);
              }}
              className={`flex items-center gap-2 rounded border px-2.5 py-2 text-left transition ${
                isCurrent
                  ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                  : isCompleted
                    ? 'border-[#B5DFCA] bg-[#F3FAF6] text-[#15623E]'
                    : 'border-[#E2DFD7] bg-[#FAF9F6] text-[#525960]'
              }`}
            >
              <span
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full font-mono text-[10px] font-semibold ${
                  isCurrent
                    ? 'bg-[#0F5C66] text-white'
                    : isCompleted
                      ? 'bg-[#15623E] text-white'
                      : 'bg-[#E2DFD7] text-[#525960]'
                }`}
              >
                {idx}
              </span>
              <div className="min-w-0">
                <div className="font-mono text-[9px] uppercase opacity-75">{idx}/4</div>
                <div className="truncate text-[11px] font-semibold">{label}</div>
              </div>
            </button>
          );
        })}
      </nav>

      {/* STEP 1 — INVESTIGATION DETAILS */}
      {step === 1 && (
        <div className="mt-4 space-y-3">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setMode('custom_new')}
              className={`inline-flex items-center gap-1.5 rounded border px-3 py-1.5 text-xs font-medium ${
                mode === 'custom_new'
                  ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                  : 'border-[#D6D2C7] bg-white text-[#525960]'
              }`}
            >
              <FolderPlus className="h-3.5 w-3.5" />
              New Custom Investigation
            </button>
            {activeCaseId && (
              <button
                type="button"
                onClick={() => setMode('attach_current')}
                className={`inline-flex items-center gap-1.5 rounded border px-3 py-1.5 text-xs font-medium ${
                  mode === 'attach_current'
                    ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                    : 'border-[#D6D2C7] bg-white text-[#525960]'
                }`}
              >
                <UploadCloud className="h-3.5 w-3.5" />
                Attach to Current Case{activeCaseLabel ? ` (${activeCaseLabel})` : ''}
              </button>
            )}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="wizard-title"
                className="block text-[11px] font-medium text-[#525960]"
              >
                Investigation Name
              </label>
              <input
                id="wizard-title"
                type="text"
                value={caseTitle}
                onChange={(e) => setCaseTitle(e.target.value)}
                placeholder="e.g., Q4 Vendor Invoice & Chat Audit"
                className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="wizard-type"
                className="block text-[11px] font-medium text-[#525960]"
              >
                Investigation Type
              </label>
              <select
                id="wizard-type"
                value={investigationType}
                onChange={(e) => setInvestigationType(e.target.value)}
                className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428]"
              >
                {INVESTIGATION_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="wizard-category"
                className="block text-[11px] font-medium text-[#525960]"
              >
                Primary Evidence Category
              </label>
              <select
                id="wizard-category"
                value={investigationCategory}
                onChange={(e) => setInvestigationCategory(e.target.value)}
                className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428]"
              >
                {categoryChoices.map((cat) => (
                  <option key={cat} value={cat}>
                    {formatCategoryLabel(cat)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="wizard-description"
                className="block text-[11px] font-medium text-[#525960]"
              >
                Investigation Description
              </label>
              <input
                id="wizard-description"
                type="text"
                value={caseDescription}
                onChange={(e) => setCaseDescription(e.target.value)}
                placeholder="Scope of authorized artifacts and investigative objectives"
                className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
              />
            </div>
          </div>

          <div className="flex justify-end pt-1">
            <button
              type="button"
              onClick={() => {
                setLocalError(null);
                setStep(2);
              }}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#0B4951]"
            >
              <span>Continue to Add Evidence</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 2 — ADD EVIDENCE */}
      {step === 2 && (
        <div className="mt-4 space-y-3">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            onClick={() => inputRef.current?.click()}
            className={`flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed px-4 py-6 text-center transition ${
              dragActive
                ? 'border-[#0F5C66] bg-[#EFF7F8]'
                : 'border-[#CFCAC0] bg-[#FAF9F6] hover:border-[#0F5C66]'
            }`}
          >
            <FileUp className="h-5 w-5 text-[#0F5C66]" />
            <p className="mt-1.5 text-xs font-medium text-[#1F2428]">
              Drop single or multiple evidence files here, or click to browse
            </p>
            <p className="mt-0.5 text-[11px] text-[#525960]">
              Supported formats:{' '}
              <span className="font-mono text-[#1E4E79]">
                {capabilities?.supported_extensions.join(' ') ??
                  '.csv .json .ndjson .eml .mbox .pdf .docx .xlsx .pcap .sqlite'}
              </span>
            </p>
            <input
              ref={inputRef}
              type="file"
              multiple
              accept={acceptList}
              className="hidden"
              onChange={(e) => addFiles(e.target.files)}
            />
          </div>

          {selectedFiles.length > 0 && (
            <div className="space-y-2">
              <div className="text-[11px] font-semibold text-[#525960] uppercase">
                Selected Evidence Files ({selectedFiles.length}) · {formatBytes(totalBytes)}
              </div>
              <div className="divide-y divide-[#EFECE5] rounded border border-[#E2DFD7] bg-[#FAF9F6]">
                {selectedFiles.map((file, idx) => {
                  const quick = inferQuickCapability(file.name, capabilities);
                  const chosenCategory = fileCategories[file.name] ?? quick.category;
                  return (
                    <div
                      key={`${file.name}-${idx}`}
                      className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="truncate font-mono font-medium text-[#1F2428]">
                            {file.name}
                          </span>
                          <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#525960]">
                            {quick.ext}
                          </span>
                          <span className="text-[11px] text-[#767D85]">
                            {formatBytes(file.size)}
                          </span>
                          <span
                            className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${
                              quick.supportLevel === 'FULLY SUPPORTED'
                                ? 'border-[#B5DFCA] bg-[#ECF8F1] text-[#15623E]'
                                : quick.supportLevel === 'PARTIALLY SUPPORTED'
                                  ? 'border-[#E7CFA6] bg-[#FEF7EA] text-[#A86408]'
                                  : 'border-[#E5B5B5] bg-[#FDF1F1] text-[#9F2D2D]'
                            }`}
                          >
                            {quick.supportLevel}
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center gap-2">
                        <select
                          aria-label={`Category for ${file.name}`}
                          value={chosenCategory}
                          onChange={(e) =>
                            setFileCategories((prev) => ({
                              ...prev,
                              [file.name]: e.target.value,
                            }))
                          }
                          className="rounded border border-[#D6D2C7] bg-white px-2 py-1 text-[11px] text-[#1F2428]"
                        >
                          {categoryChoices.map((cat) => (
                            <option key={cat} value={cat}>
                              {cat}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          onClick={() => {
                            setSelectedFiles((prev) => prev.filter((_, i) => i !== idx));
                            setInspectResult(null);
                          }}
                          className="text-[#767D85] hover:text-[#9F2D2D]"
                          aria-label={`Remove ${file.name}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="inline-flex items-center gap-1 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#525960] hover:text-[#1F2428]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Details
            </button>
            <button
              type="button"
              disabled={status === 'Inspecting'}
              onClick={() => void goToStep3Review()}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#0B4951] disabled:opacity-50"
            >
              {status === 'Inspecting' ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sliders className="h-3.5 w-3.5" />
              )}
              <span>
                {status === 'Inspecting'
                  ? 'Inspecting Evidence...'
                  : 'Inspect & Review Configuration'}
              </span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 3 — REVIEW AND CONFIGURE */}
      {step === 3 && (
        <div className="mt-4 space-y-4">
          {inspectResult ? (
            <div className="space-y-3 rounded-md border border-[#C9D8E8] bg-[#F8FAFC] p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-xs font-semibold text-[#1E4E79]">
                  Detected Parsers, Capabilities &amp; Schema Review
                </div>
                <span className="font-mono text-[10px] text-[#525960]">
                  First 10 records inspected per structured file
                </span>
              </div>

              {inspectResult.files.map((fp) => {
                const isExpanded = expandedFile === fp.file_name;
                const currentMap = fileMappings[fp.file_name] ?? {};
                return (
                  <div
                    key={fp.file_name}
                    className="rounded border border-[#D8E1EC] bg-white p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono font-semibold text-[#1F2428]">
                          {fp.file_name}
                        </span>
                        <span className="rounded bg-[#F4F2EC] px-1.5 py-0.5 font-mono text-[10px] text-[#525960]">
                          .{fp.file_type} · {fp.parser_name}
                        </span>
                        <span className="rounded border border-[#D6D2C7] bg-white px-1.5 py-0.5 text-[10px] font-medium text-[#1F2428]">
                          {fileCategories[fp.file_name] ?? fp.detected_category}
                        </span>
                        <span
                          className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${
                            fp.support_level === 'FULLY SUPPORTED'
                              ? 'border-[#B5DFCA] bg-[#ECF8F1] text-[#15623E]'
                              : fp.support_level === 'PARTIALLY SUPPORTED'
                                ? 'border-[#E7CFA6] bg-[#FEF7EA] text-[#A86408]'
                                : 'border-[#E5B5B5] bg-[#FDF1F1] text-[#9F2D2D]'
                          }`}
                        >
                          {fp.support_level}
                        </span>
                        {fp.mapping_required && (
                          <span className="rounded border border-[#E7CFA6] bg-[#FEF7EA] px-1.5 py-0.5 text-[10px] font-semibold text-[#A86408]">
                            Mapping Recommended
                          </span>
                        )}
                      </div>

                      <button
                        type="button"
                        onClick={() =>
                          setExpandedFile(isExpanded ? null : fp.file_name)
                        }
                        className="text-[11px] font-medium text-[#0F5C66] hover:underline"
                      >
                        {isExpanded ? 'Hide Details' : 'Configure Settings'}
                      </button>
                    </div>

                    <div className="mt-1 font-mono text-[10px] text-[#767D85]">
                      SHA-256: {fp.sha256}
                    </div>

                    {fp.warnings.length > 0 && (
                      <div className="mt-2 space-y-1">
                        {fp.warnings.map((w) => (
                          <div
                            key={w}
                            className="flex items-start gap-1.5 rounded bg-[#FEF8EC] px-2.5 py-1 text-[11px] text-[#8F5404]"
                          >
                            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                            <span>{w}</span>
                          </div>
                        ))}
                      </div>
                    )}

                    {isExpanded && fp.is_supported && (
                      <div className="mt-3 space-y-3 border-t border-[#EFECE5] pt-3">
                        <div className="grid gap-2 sm:grid-cols-3">
                          <div>
                            <label className="block text-[10px] font-semibold text-[#525960] uppercase">
                              Evidence Category
                            </label>
                            <select
                              value={fileCategories[fp.file_name] ?? fp.detected_category}
                              onChange={(e) =>
                                setFileCategories((prev) => ({
                                  ...prev,
                                  [fp.file_name]: e.target.value,
                                }))
                              }
                              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2 py-1 text-[11px]"
                            >
                              {categoryChoices.map((cat) => (
                                <option key={cat} value={cat}>
                                  {cat}
                                </option>
                              ))}
                            </select>
                          </div>
                          <div>
                            <label className="block text-[10px] font-semibold text-[#525960] uppercase">
                              Source Timezone
                            </label>
                            <select
                              value={fileTimezones[fp.file_name] ?? 'UTC'}
                              onChange={(e) =>
                                setFileTimezones((prev) => ({
                                  ...prev,
                                  [fp.file_name]: e.target.value,
                                }))
                              }
                              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2 py-1 text-[11px]"
                            >
                              {TIMEZONE_OPTIONS.map((tz) => (
                                <option key={tz} value={tz}>
                                  {tz}
                                </option>
                              ))}
                            </select>
                          </div>
                          <div>
                            <label className="block text-[10px] font-semibold text-[#525960] uppercase">
                              Timestamp Format (Optional)
                            </label>
                            <input
                              type="text"
                              value={fileTsFormats[fp.file_name] ?? ''}
                              onChange={(e) =>
                                setFileTsFormats((prev) => ({
                                  ...prev,
                                  [fp.file_name]: e.target.value,
                                }))
                              }
                              placeholder="%d/%m/%Y %H:%M:%S or auto"
                              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2 py-1 font-mono text-[11px]"
                            />
                          </div>
                        </div>

                        {['csv', 'json', 'ndjson', 'xlsx'].includes(fp.file_type) &&
                        fp.headers.length > 0 ? (
                          <div>
                            <div className="mb-1.5 text-[10px] font-semibold text-[#525960] uppercase">
                              Field Mapping (Unmapped Columns Preserved in Raw Evidence Attributes)
                            </div>
                            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                              {fp.headers.map((col) => (
                                <div
                                  key={col}
                                  className="flex items-center justify-between gap-2 rounded border border-[#E2DFD7] bg-[#FAF9F6] px-2 py-1"
                                >
                                  <span
                                    className="truncate font-mono text-[11px] font-medium text-[#1F2428]"
                                    title={col}
                                  >
                                    {col}
                                  </span>
                                  <select
                                    value={currentMap[col] ?? '__ignore__'}
                                    onChange={(e) =>
                                      setFileMappings((prev) => ({
                                        ...prev,
                                        [fp.file_name]: {
                                          ...(prev[fp.file_name] ?? {}),
                                          [col]: e.target.value,
                                        },
                                      }))
                                    }
                                    className="max-w-[140px] rounded border border-[#D6D2C7] bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#0F5C66]"
                                  >
                                    <option value="__ignore__">(Raw / Ignore)</option>
                                    {inspectResult.canonical_fields.map((cf) => (
                                      <option key={cf} value={cf}>
                                        {cf}
                                      </option>
                                    ))}
                                  </select>
                                </div>
                              ))}
                            </div>
                          </div>
                        ) : (
                          <p className="text-[11px] text-[#525960]">
                            Automatic structured extraction will run using registered parser{' '}
                            <code className="rounded bg-[#F4F2EC] px-1 font-mono">
                              {fp.parser_name}
                            </code>{' '}
                            with timezone{' '}
                            <code className="rounded bg-[#F4F2EC] px-1 font-mono">
                              {fileTimezones[fp.file_name] ?? 'UTC'}
                            </code>
                            .
                          </p>
                        )}

                        {fp.sample_rows.length > 0 && (
                          <div className="overflow-x-auto rounded border border-[#E2DFD7]">
                            <table className="w-full border-collapse text-left font-mono text-[10px]">
                              <thead>
                                <tr className="border-b border-[#E2DFD7] bg-[#F4F2EC] text-[#525960]">
                                  {fp.headers.slice(0, 8).map((h) => (
                                    <th key={h} className="px-2 py-1">
                                      {h}
                                    </th>
                                  ))}
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-[#EFECE5]">
                                {fp.sample_rows.slice(0, 10).map((row, rIdx) => (
                                  <tr key={rIdx}>
                                    {fp.headers.slice(0, 8).map((h) => (
                                      <td
                                        key={h}
                                        className="max-w-[180px] truncate px-2 py-1 text-[#1F2428]"
                                        title={String(row[h] ?? '')}
                                      >
                                        {String(row[h] ?? '')}
                                      </td>
                                    ))}
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="rounded border border-[#E2DFD7] bg-[#FAF9F6] p-3 text-xs text-[#525960]">
              No files queued yet. This will create an empty investigation workspace where evidence can be uploaded later.
            </div>
          )}

          {/* Optional Decryption Key for Authorized Encrypted Android WhatsApp Backups */}
          {hasEncryptedBackup && (
            <div className="rounded-md border border-[#E7CFA6] bg-[#FEF8EC] p-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#8F5404]">
                <KeyRound className="h-3.5 w-3.5" />
                Authorized WhatsApp Encrypted Backup Key (Optional)
              </div>
              <p className="mt-0.5 text-[11px] text-[#7A4B06]">
                For authorized `.crypt12`, `.crypt14`, or `.crypt15` backups only. Keys are used transiently in memory during extraction, never logged, and never persisted to disk or PostgreSQL.
              </p>
              <input
                type="password"
                value={whatsappKey}
                onChange={(e) => setWhatsappKey(e.target.value)}
                autoComplete="off"
                placeholder="Optional 64-hex key or key-file path (leave blank if unavailable)"
                className="mt-2 w-full rounded border border-[#D8BE8F] bg-white px-2.5 py-1.5 font-mono text-xs text-[#1F2428]"
              />
            </div>
          )}

          {/* Per-Source Clock Adjustment Table */}
          {selectedFiles.length > 0 && (
            <div className="rounded-md border border-[#E2DFD7] bg-white p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-[#1F2428]">
                  <Clock className="h-3.5 w-3.5 text-[#0F5C66]" />
                  Source Clock Adjustments &amp; Timezone (Optional)
                </div>
                <button
                  type="button"
                  onClick={() => setShowAdvancedOffsets((v) => !v)}
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-[#0F5C66] hover:underline"
                >
                  {showAdvancedOffsets ? (
                    <ChevronUp className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" />
                  )}
                  Advanced Clock Offsets JSON
                </button>
              </div>
              <p className="mt-0.5 text-[11px] text-[#525960]">
                Negative values subtract drift from raw timestamps for that file only (for example, -120 seconds corrects a clock running 2 minutes fast). Raw timestamps remain preserved.
              </p>

              <div className="mt-2 overflow-x-auto rounded border border-[#E2DFD7]">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E2DFD7] bg-[#F4F2EC] text-[10px] font-semibold text-[#525960] uppercase">
                      <th className="px-3 py-1.5">Source file</th>
                      <th className="px-3 py-1.5">Offset</th>
                      <th className="px-3 py-1.5">Unit</th>
                      <th className="px-3 py-1.5">Timezone</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFECE5]">
                    {selectedFiles.map((file) => {
                      const row = clockRows[file.name] ?? { value: '0', unit: 'seconds' as const };
                      return (
                        <tr key={file.name}>
                          <td className="px-3 py-1.5 font-mono text-[11px] text-[#1F2428]">
                            {file.name}
                          </td>
                          <td className="px-3 py-1.5">
                            <input
                              type="number"
                              value={row.value}
                              onChange={(e) =>
                                setClockRows((prev) => ({
                                  ...prev,
                                  [file.name]: {
                                    value: e.target.value,
                                    unit: row.unit,
                                  },
                                }))
                              }
                              className="w-24 rounded border border-[#D6D2C7] bg-white px-2 py-1 font-mono text-[11px]"
                            />
                          </td>
                          <td className="px-3 py-1.5">
                            <select
                              value={row.unit}
                              onChange={(e) =>
                                setClockRows((prev) => ({
                                  ...prev,
                                  [file.name]: {
                                    value: row.value,
                                    unit: e.target.value as 'seconds' | 'minutes',
                                  },
                                }))
                              }
                              className="rounded border border-[#D6D2C7] bg-white px-2 py-1 text-[11px]"
                            >
                              <option value="seconds">Seconds</option>
                              <option value="minutes">Minutes</option>
                            </select>
                          </td>
                          <td className="px-3 py-1.5">
                            <select
                              value={fileTimezones[file.name] ?? 'UTC'}
                              onChange={(e) =>
                                setFileTimezones((prev) => ({
                                  ...prev,
                                  [file.name]: e.target.value,
                                }))
                              }
                              className="rounded border border-[#D6D2C7] bg-white px-2 py-1 text-[11px]"
                            >
                              {TIMEZONE_OPTIONS.map((tz) => (
                                <option key={tz} value={tz}>
                                  {tz}
                                </option>
                              ))}
                            </select>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {showAdvancedOffsets && (
                <div className="mt-2.5">
                  <label
                    htmlFor="advanced-offsets-json"
                    className="block text-[10px] font-semibold text-[#525960] uppercase"
                  >
                    Advanced Clock Offsets Override (JSON, Seconds)
                  </label>
                  <input
                    id="advanced-offsets-json"
                    type="text"
                    value={advancedOffsetsJson}
                    onChange={(e) => setAdvancedOffsetsJson(e.target.value)}
                    placeholder='{"vpn_auth.csv": -120}'
                    className="mt-1 w-full rounded border border-[#D6D2C7] bg-[#FAF9F6] px-2.5 py-1.5 font-mono text-xs text-[#1F2428]"
                  />
                </div>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="inline-flex items-center gap-1 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#525960] hover:text-[#1F2428]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Add Evidence
            </button>
            <button
              type="button"
              disabled={status === 'Rejected'}
              onClick={goToStep4Confirm}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#0B4951] disabled:opacity-50"
            >
              <span>Review Final Summary</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 4 — CONFIRM AND ANALYZE */}
      {step === 4 && (
        <div className="mt-4 space-y-3">
          <div className="rounded-md border border-[#E2DFD7] bg-[#FAF9F6] p-3.5 text-xs">
            <div className="flex items-center gap-2 font-semibold text-[#1F2428]">
              <ShieldCheck className="h-4 w-4 text-[#0F5C66]" />
              Confirmation Summary (4/4)
            </div>

            <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <div className="text-[10px] font-semibold text-[#767D85] uppercase">
                  Investigation Name
                </div>
                <div className="mt-0.5 font-medium text-[#1F2428]">
                  {mode === 'custom_new'
                    ? caseTitle.trim() || 'Custom Digital Forensics Investigation'
                    : `Append to Active Case (${activeCaseId})`}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold text-[#767D85] uppercase">
                  Category &amp; Type
                </div>
                <div className="mt-0.5 text-[#1F2428]">
                  {investigationCategory} · {investigationType}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold text-[#767D85] uppercase">
                  Files &amp; Total Size
                </div>
                <div className="mt-0.5 font-mono text-[#1F2428]">
                  {selectedFiles.length} file(s) · {formatBytes(totalBytes)}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold text-[#767D85] uppercase">
                  SHA-256 Integrity
                </div>
                <div className="mt-0.5 text-[#15623E]">
                  Original bytes hashed &amp; preserved read-only before parsing
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold text-[#767D85] uppercase">
                  Parsers &amp; Mappings
                </div>
                <div className="mt-0.5 text-[#1F2428]">
                  {(inspectResult?.files.map((f) => f.parser_name) ?? ['auto']).join(', ')} ·{' '}
                  {Object.values(fileMappings).reduce(
                    (n, m) =>
                      n + Object.values(m).filter((v) => v && v !== '__ignore__').length,
                    0,
                  )}{' '}
                  mapped field(s)
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold text-[#767D85] uppercase">
                  Clock Offsets Configured
                </div>
                <div className="mt-0.5 font-mono text-[#1F2428]">
                  {Object.keys(previewOffsets).length > 0
                    ? Object.entries(previewOffsets)
                        .map(([k, v]) => `${k}: ${v > 0 ? `+${v}` : v}s`)
                        .join(', ')
                    : 'None (raw UTC preservation)'}
                </div>
              </div>
            </div>

            {selectedFiles.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5 border-t border-[#E2DFD7] pt-2.5">
                {selectedFiles.map((f) => (
                  <span
                    key={f.name}
                    className="rounded border border-[#D6D2C7] bg-white px-2 py-0.5 font-mono text-[10px] text-[#1F2428]"
                  >
                    {f.name} ({fileCategories[f.name] ?? inferQuickCapability(f.name, capabilities).category})
                  </span>
                ))}
              </div>
            )}

            {allWarnings.length > 0 && (
              <div className="mt-3 rounded border border-[#E7CFA6] bg-[#FEF8EC] px-2.5 py-2 text-[11px] text-[#8F5404]">
                <strong>Review Warnings ({allWarnings.length}):</strong> {allWarnings[0]}
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <button
              type="button"
              onClick={() => setStep(3)}
              className="inline-flex items-center gap-1 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#525960] hover:text-[#1F2428]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Configure
            </button>
            <button
              type="button"
              disabled={
                uploading ||
                status === 'Rejected' ||
                (selectedFiles.length === 0 && mode === 'attach_current')
              }
              onClick={() => void handleConfirmAndProcess()}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-4 py-1.5 text-xs font-medium text-white transition hover:bg-[#0B4951] disabled:opacity-50"
            >
              {uploading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5" />
              )}
              <span>
                {uploading ? 'Processing Investigation...' : 'Process Evidence'}
              </span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {localError && (
        <div className="mt-3 rounded border border-[#E5BABA] bg-[#FDF5F5] px-3 py-2 text-xs text-[#9F2D2D]">
          {localError}
        </div>
      )}
    </section>
  );
}
