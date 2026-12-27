import {
  AlertCircle,
  Clock,
  FileCode2,
  Mail,
  MessageSquare,
  MessagesSquare,
  Search,
  Smartphone,
  UploadCloud,
} from 'lucide-react';
import { useDeferredValue, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { EvidencePreview } from '../components/evidence/EvidencePreview';
import { useInvestigation } from '../hooks/useInvestigation';
import type { CommunicationMessage } from '../types';
import { getCategoryStyle, getSeverityStyle } from '../utils/evidenceGrading';

const CHANNEL_ICONS: Record<string, typeof MessageSquare> = {
  whatsapp: MessageSquare,
  sms: Smartphone,
  email: Mail,
  chat: MessagesSquare,
};

const CHANNEL_TO_CATEGORY: Record<string, string> = {
  whatsapp: 'whatsapp',
  sms: 'sms',
  email: 'email',
  chat: 'system_log',
};

type MessagePreset = 'all' | 'flagged' | 'urls' | 'financial_or_token';

export function Communications() {
  const { activeCaseId, communications, overview, loading } = useInvestigation();

  const [channelFilter, setChannelFilter] = useState<string>('all');
  const [preset, setPreset] = useState<MessagePreset>('all');
  const [searchTerm, setSearchTerm] = useState('');
  const deferredSearch = useDeferredValue(searchTerm);
  const [selectedMsg, setSelectedMsg] = useState<CommunicationMessage | null>(null);

  const messages = useMemo(() => communications?.messages ?? [], [communications]);

  const filteredMessages = useMemo(() => {
    const q = deferredSearch.trim().toLowerCase();
    return messages.filter((msg) => {
      if (channelFilter !== 'all' && msg.channel !== channelFilter) return false;
      if (
        preset === 'flagged' &&
        msg.severity_grade !== 'critical' &&
        msg.severity_grade !== 'high'
      ) {
        return false;
      }
      if (
        preset === 'urls' &&
        !(msg.tags.includes('contains-url') || msg.tags.includes('phishing-url') || /https?:\/\//i.test(msg.body))
      ) {
        return false;
      }
      if (
        preset === 'financial_or_token' &&
        !(
          msg.tags.includes('token-mention') ||
          msg.tags.includes('social-engineering') ||
          /\b(?:ACC-|TXN-|TOK-|OTP|UPI|PIN)\b/i.test(msg.body)
        )
      ) {
        return false;
      }
      if (q) {
        const hay = [
          msg.sender,
          msg.recipient ?? '',
          msg.subject ?? '',
          msg.body,
          msg.source_file,
          msg.channel,
          msg.severity_grade ?? '',
          msg.display_timestamp_ist,
          String(msg.line_number),
          ...msg.tags,
          ...msg.entities,
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [messages, channelFilter, preset, deferredSearch]);

  const activeMessage = useMemo(() => {
    if (!selectedMsg) return null;
    return messages.find((m) => m.message_id === selectedMsg.message_id) ?? null;
  }, [selectedMsg, messages]);

  if (loading && !communications) {
    return (
      <LoadingState
        title="Indexing Communication Evidence"
        description="Reconstructing WhatsApp chats, SMS exports, Email threads, and chat logs..."
      />
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Communications Hub"
        badge={overview?.case_id}
        subtitle="All WhatsApp, SMS, email, and chat messages in one place, with risk labels and direct links to the original file lines."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/timeline?preset=whatsapp-flagged"
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition-colors hover:border-[#0F5C66] hover:text-[#0F5C66]"
            >
              <Clock className="h-3.5 w-3.5" />
              Preset Flagged Timeline
            </Link>
            <Link
              to="/evidence"
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#0B4951]"
            >
              <UploadCloud className="h-3.5 w-3.5" />
              Upload WhatsApp / SMS / Email
            </Link>
          </div>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {(
          [
            ['all', 'All Channels', communications?.total_messages ?? 0, 'border-l-[#0F5C66]'],
            ['whatsapp', 'WhatsApp Chats', communications?.channel_counts?.whatsapp ?? 0, 'border-l-[#15623E]'],
            ['sms', 'SMS History', communications?.channel_counts?.sms ?? 0, 'border-l-[#5B3B8C]'],
            ['email', 'Email History', communications?.channel_counts?.email ?? 0, 'border-l-[#1D4678]'],
            ['chat', 'Chat Exports', communications?.channel_counts?.chat ?? 0, 'border-l-[#525960]'],
          ] as const
        ).map(([key, label, count, border]) => (
          <button
            key={key}
            type="button"
            onClick={() => setChannelFilter(key)}
            className={`rounded-md border border-[#E2DFD7] border-l-3 ${border} bg-white px-3.5 py-2.5 text-left shadow-[0_1px_2px_rgba(24,28,32,0.03)] transition ${
              channelFilter === key
                ? 'ring-2 ring-[#0F5C66]'
                : 'hover:bg-[#FAF9F6]'
            }`}
          >
            <div className="text-[11px] font-semibold text-[#525960] uppercase">
              {label}
            </div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#1F2428] tabular-nums">
              {count}
            </div>
          </button>
        ))}
      </div>

      <section className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#E2DFD7] bg-white p-3.5 shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
        <div className="flex flex-wrap items-center gap-1.5">
          {(
            [
              ['all', `All Messages (${messages.length})`],
              ['flagged', `Flagged Suspicious (${communications?.flagged_count ?? 0})`],
              ['urls', 'Contains URLs / Links'],
              ['financial_or_token', 'Accounts, OTP, UPI & Tokens'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setPreset(id)}
              className={`rounded border px-2.5 py-1 text-xs font-medium transition-colors ${
                preset === id
                  ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                  : 'border-[#D6D2C7] bg-white text-[#525960] hover:border-[#0F5C66]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="relative min-w-[230px] flex-1 sm:max-w-xs">
          <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-[#767D85]" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filter sender, recipient, subject, text..."
            aria-label="Filter communications"
            className="w-full rounded border border-[#D6D2C7] bg-white py-1.5 pr-3 pl-8 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
          />
        </div>
      </section>

      {filteredMessages.length === 0 ? (
        <EmptyState
          title="No Communication Records Match"
          description={
            messages.length === 0
              ? 'Upload WhatsApp (.txt/.csv), SMS (.xml/.csv), or Email (.eml/.mbox/.csv) evidence in the Evidence Vault to populate this channel view.'
              : 'Adjust channel tabs or keyword filters to view captured communications.'
          }
          action={
            messages.length === 0 ? (
              <Link
                to="/evidence"
                className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#0B4951]"
              >
                <UploadCloud className="h-3.5 w-3.5" />
                Go to Evidence Vault
              </Link>
            ) : undefined
          }
        />
      ) : (
        <div className="grid gap-5 xl:grid-cols-3">
          <div className="min-w-0 space-y-2.5 xl:col-span-2">
            {filteredMessages.map((msg) => {
              const cat = getCategoryStyle(CHANNEL_TO_CATEGORY[msg.channel] ?? 'system_log');
              const sev = getSeverityStyle(msg.severity_grade);
              const ChanIcon = CHANNEL_ICONS[msg.channel] ?? MessageSquare;
              const isSelected = activeMessage?.message_id === msg.message_id;
              const isSuspicious =
                msg.severity_grade === 'critical' || msg.severity_grade === 'high';

              return (
                <button
                  key={msg.message_id}
                  type="button"
                  onClick={() => setSelectedMsg(msg)}
                  className={`w-full rounded-md border border-l-3 p-3.5 text-left shadow-[0_1px_2px_rgba(24,28,32,0.03)] transition-colors ${
                    isSelected
                      ? 'border-[#0F5C66] border-l-[#0F5C66] bg-[#EFF7F8]/60 ring-1 ring-[#0F5C66]'
                      : `${sev.borderLeftClass} ${
                          isSuspicious
                            ? 'border-[#E7BDBD] bg-[#FFFDFD] hover:bg-[#FDF6F6]'
                            : 'border-[#E2DFD7] bg-white hover:border-[#CFC9BC] hover:bg-[#FAF9F6]'
                        }`
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={`inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${cat.badgeClass}`}
                      >
                        <ChanIcon className="h-3 w-3" />
                        {msg.channel}
                      </span>
                      <span
                        className={`inline-flex items-center rounded-sm border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${sev.badgeClass}`}
                      >
                        {sev.label}
                      </span>
                      <span className="font-mono text-[11px] font-semibold text-[#1F2428]">
                        {msg.sender}
                      </span>
                      {msg.recipient && (
                        <span className="font-mono text-[11px] text-[#525960]">
                          → {msg.recipient}
                        </span>
                      )}
                      {isSuspicious && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#9F2D2D]">
                          <AlertCircle className="h-3.5 w-3.5" />
                          Flagged
                        </span>
                      )}
                    </div>

                    <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[#1E4E79]">
                      <FileCode2 className="h-3 w-3" />
                      {msg.source_file}:{msg.line_number}
                    </span>
                  </div>

                  {msg.subject && (
                    <div className="mt-1.5 text-xs font-semibold text-[#1F2428]">
                      Subject: {msg.subject}
                    </div>
                  )}

                  <p className="mt-1.5 whitespace-pre-wrap text-xs leading-relaxed text-[#31373D]">
                    {msg.body}
                  </p>

                  <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-[#EFECE5] pt-2 text-[10px] text-[#525960]">
                    <div className="flex flex-wrap items-center gap-2 font-mono">
                      <span>IST: {msg.display_timestamp_ist}</span>
                      {msg.raw_timestamp && (
                        <span className="text-[#767D85]">
                          Raw: {msg.raw_timestamp}
                        </span>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {msg.tags.map((tag) => (
                        <span
                          key={tag}
                          className="rounded bg-[#F4F2EC] px-1.5 py-0.5 font-mono text-[10px] text-[#525960]"
                        >
                          #{tag}
                        </span>
                      ))}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          <div className="xl:sticky xl:top-20 xl:self-start">
            {activeCaseId && activeMessage ? (
              <EvidencePreview
                caseId={activeCaseId}
                fileName={activeMessage.source_file}
                highlightLine={activeMessage.line_number}
                onClose={() => setSelectedMsg(null)}
              />
            ) : (
              <div className="rounded-md border border-dashed border-[#D6D2C7] bg-white p-6 text-center text-xs text-[#767D85]">
                Select any WhatsApp, SMS, email, or chat message to view the original lines in the source file.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
