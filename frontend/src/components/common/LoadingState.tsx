import { Loader2 } from 'lucide-react';

interface LoadingStateProps {
  title?: string;
  description?: string;
}

export function LoadingState({
  title = 'Analyzing digital evidence',
  description = 'Querying the Trace forensic engine and correlating source records...',
}: LoadingStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-md border border-[#E2DFD7] bg-white px-6 py-12 text-center">
      <Loader2 className="h-6 w-6 animate-spin text-[#0F5C66]" />
      <p className="mt-3 text-sm font-medium text-[#1F2428]">{title}</p>
      <p className="mt-1 max-w-md text-xs text-[#525960]">{description}</p>
    </div>
  );
}
