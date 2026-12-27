import { FileUp, Trash2, UploadCloud } from 'lucide-react';
import { useRef, useState, type DragEvent } from 'react';

const ALLOWED_EXTENSIONS = ['.csv', '.json', '.log', '.txt', '.eml', '.mbox', '.xml'];

interface EvidenceUploaderProps {
  uploading: boolean;
  onUpload: (
    files: File[],
    title?: string,
    clockOffsets?: Record<string, number>,
  ) => Promise<void>;
}

export function EvidenceUploader({ uploading, onUpload }: EvidenceUploaderProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [caseTitle, setCaseTitle] = useState('');
  const [clockOffsetsText, setClockOffsetsText] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  function addFiles(incoming: FileList | null) {
    if (!incoming) return;
    setLocalError(null);
    const valid: File[] = [];
    const rejected: string[] = [];

    for (const file of Array.from(incoming)) {
      const lower = file.name.toLowerCase();
      if (ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
        valid.push(file);
      } else {
        rejected.push(file.name);
      }
    }

    if (rejected.length > 0) {
      setLocalError(
        `Unsupported extension for: ${rejected.join(', ')}. Supported: ${ALLOWED_EXTENSIONS.join(', ')}`,
      );
    }

    if (valid.length > 0) {
      setSelectedFiles((prev) => {
        const seen = new Set(prev.map((f) => `${f.name}:${f.size}`));
        const merged = [...prev];
        for (const f of valid) {
          if (!seen.has(`${f.name}:${f.size}`)) {
            merged.push(f);
          }
        }
        return merged;
      });
    }
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    addFiles(e.dataTransfer.files);
  }

  async function handleSubmit() {
    setLocalError(null);
    if (selectedFiles.length === 0) {
      setLocalError('Select at least one evidence file to ingest.');
      return;
    }

    let parsedOffsets: Record<string, number> | undefined;
    if (clockOffsetsText.trim()) {
      try {
        const obj = JSON.parse(clockOffsetsText) as Record<string, unknown>;
        if (typeof obj !== 'object' || obj === null || Array.isArray(obj)) {
          setLocalError('Clock offsets must be a JSON object, e.g. {"vpn_auth.csv": -120}.');
          return;
        }
        parsedOffsets = {};
        for (const [k, v] of Object.entries(obj)) {
          const num = Number(v);
          if (Number.isNaN(num)) {
            setLocalError(`Clock offset for "${k}" must be an integer in seconds.`);
            return;
          }
          parsedOffsets[k] = Math.trunc(num);
        }
      } catch {
        setLocalError('Invalid JSON in clock offsets field.');
        return;
      }
    }

    await onUpload(selectedFiles, caseTitle, parsedOffsets);
    setSelectedFiles([]);
    setCaseTitle('');
    setClockOffsetsText('');
  }

  return (
    <section className="rounded-md border border-[#E2DFD7] bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EFECE5] pb-3">
        <div className="flex items-center gap-2">
          <UploadCloud className="h-4 w-4 text-[#0F5C66]" />
          <h2 className="text-sm font-semibold text-[#1F2428]">
            Ingest Custom Evidence Files
          </h2>
        </div>
        <span className="font-mono text-[11px] text-[#767D85]">
          Supported: {ALLOWED_EXTENSIONS.join(' ')}
        </span>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={`mt-3 flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed px-4 py-6 text-center transition ${
          dragActive
            ? 'border-[#0F5C66] bg-[#EFF7F8]'
            : 'border-[#CFCAC0] bg-[#FAF9F6] hover:border-[#0F5C66]'
        }`}
      >
        <FileUp className="h-6 w-6 text-[#0F5C66]" />
        <p className="mt-2 text-xs font-medium text-[#1F2428]">
          Drag and drop multiple evidence files here, or click to browse
        </p>
        <p className="mt-0.5 text-[11px] text-[#525960]">
          Supports WhatsApp exports (.txt/.csv/.json), SMS backups (.xml/.csv), Email (.eml/.mbox), and Auth/Cloud/Web/Firewall logs.
        </p>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ALLOWED_EXTENSIONS.join(',')}
          className="hidden"
          onChange={(e) => addFiles(e.target.files)}
        />
      </div>

      {selectedFiles.length > 0 && (
        <div className="mt-3 space-y-1.5">
          <div className="text-[11px] font-semibold text-[#525960] uppercase">
            Queued Files ({selectedFiles.length})
          </div>
          {selectedFiles.map((file, idx) => (
            <div
              key={`${file.name}-${idx}`}
              className="flex items-center justify-between rounded border border-[#E2DFD7] bg-[#F6F5F1] px-3 py-1.5 text-xs"
            >
              <span className="font-mono text-[#1F2428]">
                {file.name}{' '}
                <span className="text-[#767D85]">
                  ({(file.size / 1024).toFixed(1)} KB)
                </span>
              </span>
              <button
                type="button"
                onClick={() =>
                  setSelectedFiles((prev) => prev.filter((_, i) => i !== idx))
                }
                className="text-[#767D85] hover:text-[#9F2D2D]"
                aria-label={`Remove ${file.name}`}
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div>
          <label
            htmlFor="upload-case-title"
            className="block text-[11px] font-medium text-[#525960]"
          >
            Investigation Title (Optional)
          </label>
          <input
            id="upload-case-title"
            type="text"
            value={caseTitle}
            onChange={(e) => setCaseTitle(e.target.value)}
            placeholder="e.g., Branch Phishing Triage"
            className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
          />
        </div>
        <div>
          <label
            htmlFor="upload-clock-offsets"
            className="block text-[11px] font-medium text-[#525960]"
          >
            Source Clock Offsets JSON (Optional)
          </label>
          <input
            id="upload-clock-offsets"
            type="text"
            value={clockOffsetsText}
            onChange={(e) => setClockOffsetsText(e.target.value)}
            placeholder='{"vpn_auth.csv": -120}'
            className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 font-mono text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
          />
        </div>
      </div>

      {localError && (
        <div className="mt-3 rounded border border-[#E5BABA] bg-[#FDF5F5] px-3 py-2 text-xs text-[#9F2D2D]">
          {localError}
        </div>
      )}

      <div className="mt-3 flex justify-end">
        <button
          type="button"
          disabled={uploading || selectedFiles.length === 0}
          onClick={() => void handleSubmit()}
          className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-4 py-1.5 text-xs font-medium text-white transition hover:bg-[#0B4951] disabled:opacity-50"
        >
          <UploadCloud className="h-3.5 w-3.5" />
          {uploading ? 'Ingesting & Analyzing...' : 'Upload & Run Investigation'}
        </button>
      </div>
    </section>
  );
}
