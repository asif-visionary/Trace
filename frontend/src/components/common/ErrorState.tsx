import { AlertTriangle, RefreshCw } from 'lucide-react';

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = 'Investigation Engine Error',
  message,
  onRetry,
}: ErrorStateProps) {
  return (
    <div className="rounded-md border border-[#E5BABA] bg-[#FDF5F5] p-4">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#9F2D2D]" />
        <div className="flex-1">
          <h3 className="text-sm font-semibold text-[#7F1D1D]">{title}</h3>
          <p className="mt-1 text-xs leading-relaxed text-[#7F1D1D]">{message}</p>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="mt-3 inline-flex items-center gap-1.5 rounded border border-[#D49B9B] bg-white px-3 py-1.5 text-xs font-medium text-[#7F1D1D] transition hover:bg-[#FAF0F0]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry Request
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
