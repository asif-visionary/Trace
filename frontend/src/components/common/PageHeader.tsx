import type { ReactNode } from 'react';

interface PageHeaderProps {
  title: string;
  subtitle: string;
  badge?: string;
  actions?: ReactNode;
}

export function PageHeader({ title, subtitle, badge, actions }: PageHeaderProps) {
  return (
    <div className="mb-5 flex flex-col gap-3 pb-1 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0 max-w-3xl">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-[22px] font-semibold leading-tight tracking-[-0.015em] text-[#1F2428]">
            {title}
          </h1>
          {badge && (
            <span className="rounded-sm border border-[#B8D7DA] bg-[#EFF7F8] px-2 py-0.5 font-mono text-[11px] font-medium text-[#0F5C66]">
              {badge}
            </span>
          )}
        </div>
        <p className="mt-1.5 text-[13px] leading-relaxed text-[#525960]">{subtitle}</p>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
