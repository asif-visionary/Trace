import { FolderSearch } from 'lucide-react';
import type { ReactNode } from 'react';

interface EmptyStateProps {
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-[#D6D2C7] bg-white px-6 py-10 text-center">
      <FolderSearch className="h-6 w-6 text-[#767D85]" />
      <p className="mt-3 text-sm font-medium text-[#1F2428]">{title}</p>
      <p className="mt-1 max-w-md text-xs text-[#525960]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
