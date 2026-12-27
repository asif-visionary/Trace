import type { LucideIcon } from 'lucide-react';

interface StatCardProps {
  label: string;
  value: string | number;
  detail?: string;
  icon?: LucideIcon;
  tone?: 'default' | 'teal' | 'amber' | 'red';
}

const ACCENT_BORDER: Record<NonNullable<StatCardProps['tone']>, string> = {
  default: 'border-l-[#64748B]',
  teal: 'border-l-[var(--accent-teal)]',
  amber: 'border-l-[#4338CA]',
  red: 'border-l-[#B91C1C]',
};

const ICON_TONE: Record<NonNullable<StatCardProps['tone']>, string> = {
  default: 'bg-[#F1F5F9] text-[#475569]',
  teal: 'bg-[var(--accent-soft)] text-[var(--accent-teal)]',
  amber: 'bg-[#EEF2FF] text-[#4338CA]',
  red: 'bg-[#FEF2F2] text-[#B91C1C]',
};

export function StatCard({
  label,
  value,
  detail,
  icon: Icon,
  tone = 'default',
}: StatCardProps) {
  return (
    <div
      className={`rounded-xl border border-[#E2E8F0] border-l-4 bg-white px-4 py-4 shadow-[0_2px_6px_rgba(15,23,42,0.04)] transition-all duration-150 hover:border-[#CBD5E1] hover:shadow-[0_4px_12px_rgba(15,23,42,0.06)] ${ACCENT_BORDER[tone]}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-[#525960]">
          {label}
        </span>
        {Icon && (
          <span
            className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-md ${ICON_TONE[tone]}`}
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
        )}
      </div>
      <div className="mt-2 font-mono text-2xl font-semibold tracking-tight text-[#1F2428] tabular-nums">
        {value}
      </div>
      {detail && <div className="mt-1 text-xs text-[#525960]">{detail}</div>}
    </div>
  );
}
