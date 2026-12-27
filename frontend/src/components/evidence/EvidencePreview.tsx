import { FileText, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { api } from '../../services/api';
import type { EvidencePreviewResponse } from '../../types';
import { ErrorState } from '../common/ErrorState';
import { LoadingState } from '../common/LoadingState';
import { StatusBadge } from '../common/StatusBadge';

interface EvidencePreviewProps {
  caseId: string;
  fileName: string | null;
  highlightLine?: number | null;
  onClose?: () => void;
}

export function EvidencePreview({
  caseId,
  fileName,
  highlightLine,
  onClose,
}: EvidencePreviewProps) {
  const [preview, setPreview] = useState<EvidencePreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadedKey, setLoadedKey] = useState<string | null>(null);

  const containerRef = useRef<HTMLDivElement | null>(null);
  const highlightedLineRef = useRef<HTMLDivElement | null>(null);
  const lastScrolledTargetRef = useRef<string | null>(null);

  const targetKey = caseId && fileName ? `${caseId}:${fileName}` : null;

  useEffect(() => {
    if (!caseId || !fileName) {
      return;
    }
    const key = `${caseId}:${fileName}`;
    lastScrolledTargetRef.current = null;
    let active = true;
    api
      .getEvidencePreview(caseId, fileName)
      .then((data) => {
        if (active) {
          setPreview(data);
          setError(null);
          setLoadedKey(key);
        }
      })
      .catch((err) => {
        if (active) {
          setPreview(null);
          setError(
            err instanceof Error ? err.message : 'Unable to load source file preview',
          );
          setLoadedKey(key);
        }
      });

    return () => {
      active = false;
    };
  }, [caseId, fileName]);

  useEffect(() => {
    if (!targetKey || loadedKey !== targetKey || !preview) {
      return;
    }
    if (!highlightLine) {
      if (containerRef.current && lastScrolledTargetRef.current !== `${targetKey}:top`) {
        containerRef.current.scrollTop = 0;
        lastScrolledTargetRef.current = `${targetKey}:top`;
      }
      return;
    }
    const scrollKey = `${targetKey}:${highlightLine}`;
    if (lastScrolledTargetRef.current === scrollKey) {
      return;
    }
    if (highlightedLineRef.current) {
      highlightedLineRef.current.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      });
      lastScrolledTargetRef.current = scrollKey;
    }
  }, [targetKey, loadedKey, preview, highlightLine]);

  if (!fileName || !targetKey) {
    return (
      <div className="rounded-md border border-dashed border-[#D6D2C7] bg-white p-6 text-center text-xs text-[#767D85]">
        Select any evidence file above to view its original lines and file check details.
      </div>
    );
  }

  if (loadedKey !== targetKey) {
    return (
      <LoadingState
        title={`Loading ${fileName}`}
        description="Fetching preserved source lines..."
      />
    );
  }

  if (error) {
    return <ErrorState message={error} />;
  }

  if (!preview) return null;

  return (
    <section className="overflow-hidden rounded-md border border-[#E2DFD7] bg-white shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2DFD7] bg-[#F4F2EC] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <FileText className="h-4 w-4 text-[#0F5C66]" />
          <span className="font-mono text-xs font-semibold text-[#1F2428]">
            {preview.file_name}
          </span>
          <StatusBadge label={preview.file_type} tone="teal" />
          <span className="font-mono text-[11px] text-[#525960]">
            {preview.line_count} lines
          </span>
          {highlightLine && (
            <StatusBadge label={`Focus Line ${highlightLine}`} tone="warning" />
          )}
          {preview.clock_offset_seconds !== 0 && (
            <StatusBadge
              label={`Offset ${preview.clock_offset_seconds}s`}
              tone="warning"
            />
          )}
        </div>
        <div className="flex items-center gap-2">
          <span
            className="hidden font-mono text-[11px] text-[#525960] sm:inline"
            title={preview.sha256}
          >
            SHA-256: {preview.sha256.slice(0, 14)}…
          </span>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="rounded p-1 text-[#525960] transition-colors hover:bg-[#E8E5DC]"
              aria-label="Close source preview"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      <div
        ref={containerRef}
        className="max-h-84 overflow-auto bg-[#FCFBF9] font-mono text-[12px] leading-relaxed"
      >
        {preview.lines.map((line) => {
          const isHighlighted = highlightLine === line.line_number;
          return (
            <div
              key={line.line_number}
              ref={isHighlighted ? highlightedLineRef : null}
              className={`flex border-b border-[#F3F0EA] transition-colors ${
                isHighlighted
                  ? 'border-l-3 border-l-[#D97706] bg-[#FEF3C7]/65 font-medium text-[#1F2428]'
                  : 'text-[#31373D] hover:bg-[#F7F5F0]/70'
              }`}
            >
              <span className="w-11 shrink-0 select-none border-r border-[#EAE7DF] bg-[#F7F5F0] px-2.5 py-1 text-right text-[#767D85]">
                {line.line_number}
              </span>
              <span className="whitespace-pre-wrap break-all px-3 py-1">
                {line.text || ' '}
              </span>
            </div>
          );
        })}
      </div>
    </section>
  );
}
