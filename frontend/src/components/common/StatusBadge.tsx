type BadgeTone =
  | 'critical'
  | 'high'
  | 'medium'
  | 'low'
  | 'info'
  | 'teal'
  | 'neutral'
  | 'warning'
  | 'success';

const TONE_CLASSES: Record<BadgeTone, string> = {
  critical: 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]',
  high: 'border-[#C7D2FE] bg-[#EEF2FF] text-[#4338CA]',
  medium: 'border-[#BAE6FD] bg-[#F0F9FF] text-[#0369A1]',
  low: 'border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]',
  info: 'border-[#BAE6FD] bg-[#F0F9FF] text-[#0369A1]',
  teal: 'border-[#B8D7DA] bg-[var(--accent-soft)] text-[var(--accent-teal)]',
  neutral: 'border-[#E2E8F0] bg-[#F8FAFC] text-[#334155]',
  warning: 'border-[#C7D2FE] bg-[#EEF2FF] text-[#4338CA]',
  success: 'border-[#BBF7D0] bg-[#F0FDF4] text-[#15803D]',
};

const DOT_CLASSES: Record<BadgeTone, string> = {
  critical: 'bg-[#B91C1C]',
  high: 'bg-[#4338CA]',
  medium: 'bg-[#0369A1]',
  low: 'bg-[#64748B]',
  info: 'bg-[#0369A1]',
  teal: 'bg-[var(--accent-teal)]',
  neutral: 'bg-[#475569]',
  warning: 'bg-[#4338CA]',
  success: 'bg-[#15803D]',
};

function inferTone(value: string): BadgeTone {
  const norm = value.trim().toLowerCase();
  if (norm === 'critical' || norm === 'error') return 'critical';
  if (norm === 'high' || norm === 'warning' || norm === 'partial') return 'high';
  if (norm === 'medium' || norm === 'informational' || norm === 'info') return 'medium';
  if (norm === 'ok' || norm === 'ready' || norm === 'analyzed' || norm === 'success') {
    return 'success';
  }
  if (norm === 'low') return 'low';
  return 'neutral';
}

interface StatusBadgeProps {
  label: string;
  tone?: BadgeTone;
  className?: string;
}

const ACRONYMS = new Set([
  'IP', 'UPI', 'CSV', 'JSON', 'EML', 'MBOX', 'XML', 'PDF', 'DOCX', 'PCAP',
  'SMS', 'ID', 'MAC', 'URL', 'API', 'SHA-256', 'IST', 'UTC', 'VPN', 'AD', 'DNS', 'SQL',
]);

function formatBadgeLabel(raw: string): string {
  if (!raw) return raw;
  // Preserve strings with numbers/codes like "Risk 97/100" or "GAP-AUTH-01"
  if (/[-/]/.test(raw) && /\d/.test(raw)) return raw;
  return raw
    .replace(/_/g, ' ')
    .split(/\s+/)
    .map((word) => {
      const upper = word.toUpperCase();
      if (ACRONYMS.has(upper)) return upper;
      if (/^[A-Z]{2,}\d*$/.test(word) && word.length <= 4) return word;
      return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
    })
    .join(' ');
}

export function StatusBadge({ label, tone, className = '' }: StatusBadgeProps) {
  const resolved = tone ?? inferTone(label);
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${TONE_CLASSES[resolved]} ${className}`}
    >
      <span
        className={`h-1.5 w-1.5 shrink-0 rounded-full ${DOT_CLASSES[resolved]}`}
        aria-hidden="true"
      />
      <span>{formatBadgeLabel(label)}</span>
    </span>
  );
}
