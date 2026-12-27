import {
  Activity,
  AlertOctagon,
  Briefcase,
  Clock,
  FileText,
  FolderLock,
  LayoutDashboard,
  MessagesSquare,
  Network,
  PanelLeftClose,
  Search,
  Settings,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';

interface SidebarProps {
  open: boolean;
  collapsed: boolean;
  onClose: () => void;
  onToggleCollapse: () => void;
}

const NAV_ITEMS = [
  { to: '/cases', label: 'Case Management', icon: Briefcase },
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/evidence', label: 'Evidence Vault', icon: FolderLock },
  { to: '/communications', label: 'Communications Hub', icon: MessagesSquare },
  { to: '/entities', label: 'Entity Explorer', icon: Search },
  { to: '/graph', label: 'Correlation Graph', icon: Network },
  { to: '/timeline', label: 'Event Timeline', icon: Clock },
  { to: '/findings', label: 'Findings', icon: AlertOctagon },
  { to: '/reports', label: 'Investigation Reports', icon: FileText },
  { to: '/evaluation', label: 'Performance Evaluation', icon: Activity },
];

const ACCENT_PRESETS = [
  { label: 'Forensic Blue-Teal', value: '#0F5C66' },
  { label: 'Deep Navy', value: '#1E4E79' },
  { label: 'Cobalt Blue', value: '#1D4ED8' },
  { label: 'Slate', value: '#334155' },
  { label: 'Obsidian', value: '#111827' },
];

const TIMEZONES = [
  'Asia/Kolkata',
  'UTC',
  'America/New_York',
  'Europe/London',
  'Asia/Singapore',
];

export function Sidebar({
  open,
  collapsed,
  onClose,
  onToggleCollapse,
}: SidebarProps) {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [displayTz, setDisplayTz] = useState('Asia/Kolkata');
  const [accentColor, setAccentColor] = useState('#0F5C66');
  const [textScale, setTextScale] = useState<'standard' | 'large'>('standard');
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    document.documentElement.style.setProperty('--accent-teal', accentColor);
    document.documentElement.style.setProperty(
      '--accent-soft',
      `color-mix(in srgb, ${accentColor} 10%, white)`,
    );
  }, [accentColor]);

  useEffect(() => {
    document.documentElement.style.fontSize = textScale === 'large' ? '17px' : '16px';
  }, [textScale]);

  const formattedTime = new Intl.DateTimeFormat('en-GB', {
    timeZone: displayTz,
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(now);

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-[#1F2428]/25 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col border-r border-[#E2E8F0] bg-white transition-all duration-200 ${
          collapsed
            ? 'lg:hidden'
            : 'lg:sticky lg:top-0 lg:h-screen lg:translate-x-0'
        } ${open ? 'translate-x-0' : '-translate-x-full'}`}
      >
        <div className="flex items-center justify-between border-b border-[#E2DFD7] px-5 py-4">
          <div className="flex items-center gap-3">
            <img
              src="/trace-logo.png"
              alt="Trace Logo"
              className="h-10 w-10 shrink-0 rounded-md object-contain"
            />
            <div>
              <div className="flex items-center gap-1.5">
                <span className="text-[15px] font-semibold tracking-tight text-[#1F2428]">
                  Trace
                </span>
                <span className="rounded bg-[#F4F2EC] px-1.5 py-0.5 font-mono text-[10px] font-medium text-[#525960]">
                  PS01
                </span>
              </div>
              <div className="text-[11px] font-medium text-[#525960]">
                Digital Evidence Intelligence
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={onToggleCollapse}
              className="hidden rounded-lg p-1.5 text-[#475569] transition-colors hover:bg-[#F1F5F9] hover:text-[#0F172A] lg:inline-flex"
              aria-label="Collapse sidebar"
              title="Collapse sidebar"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1 text-[#525960] transition-colors hover:bg-[#F1F5F9] lg:hidden"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Main navigation">
          {NAV_ITEMS.map((item, idx) => {
            const Icon = item.icon;
            const showDivider = idx === 1 || idx === 5 || idx === 8;
            return (
              <div key={item.to}>
                {showDivider && <div className="my-2 border-t border-[#E2E8F0]" />}
                <NavLink
                  to={item.to}
                  end={item.to === '/'}
                  onClick={onClose}
                  className={({ isActive }) =>
                    `group flex items-center gap-2.5 rounded-md px-3 py-2 text-[13px] font-medium transition-colors duration-150 ${
                      isActive
                        ? 'border-l-3 pl-2.5 font-semibold'
                        : 'text-[#525960] hover:bg-[#F6F5F1] hover:text-[#1F2428]'
                    }`
                  }
                  style={({ isActive }) =>
                    isActive
                      ? {
                          borderLeftColor: 'var(--accent-teal)',
                          backgroundColor: 'var(--accent-soft)',
                          color: 'var(--accent-teal)',
                        }
                      : undefined
                  }
                >
                  <Icon className="h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-105" />
                  <span className="truncate">{item.label}</span>
                </NavLink>
              </div>
            );
          })}
        </nav>

        <div className="relative border-t border-[#E2DFD7] bg-[#FAF9F6] px-4 py-3 text-[11px] leading-relaxed text-[#525960]">
          {settingsOpen && (
            <div className="mb-3 space-y-3 rounded-md border border-[#D6D2C7] bg-white p-3 shadow-sm">
              <div className="flex items-center justify-between border-b border-[#EFECE5] pb-1.5">
                <span className="text-xs font-semibold text-[#1F2428]">Workspace Settings</span>
                <button
                  type="button"
                  onClick={() => setSettingsOpen(false)}
                  className="rounded p-0.5 text-[#525960] hover:bg-[#F6F5F1]"
                  aria-label="Close settings"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
              <div>
                <label className="block text-[11px] font-medium text-[#525960]">
                  Display Timezone
                </label>
                <select
                  value={displayTz}
                  onChange={(e) => setDisplayTz(e.target.value)}
                  className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2 py-1 text-xs text-[#1F2428]"
                >
                  {TIMEZONES.map((tz) => (
                    <option key={tz} value={tz}>
                      {tz}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium text-[#525960]">Accent Color</span>
                  <span className="font-mono text-[10px] text-[#767D85]">{accentColor}</span>
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-2">
                  {ACCENT_PRESETS.map((preset) => (
                    <button
                      key={preset.value}
                      type="button"
                      onClick={() => setAccentColor(preset.value)}
                      title={preset.label}
                      className={`h-5 w-5 rounded-full border-2 transition ${
                        accentColor.toLowerCase() === preset.value.toLowerCase()
                          ? 'scale-110 border-[#1F2428]'
                          : 'border-transparent'
                      }`}
                      style={{ backgroundColor: preset.value }}
                      aria-label={`Set accent color ${preset.label}`}
                    />
                  ))}
                  <label
                    className="inline-flex cursor-pointer items-center gap-1 rounded border border-[#D6D2C7] bg-[#FAF9F6] px-1.5 py-0.5 text-[10px] font-medium text-[#1F2428] hover:border-[#0F5C66]"
                    title="Pick a custom accent color"
                  >
                    <span>Custom</span>
                    <input
                      type="color"
                      value={accentColor}
                      onChange={(e) => setAccentColor(e.target.value)}
                      className="h-4 w-4 cursor-pointer border-0 bg-transparent p-0"
                      aria-label="Custom accent color picker"
                    />
                  </label>
                </div>
              </div>
              <div>
                <div className="text-[11px] font-medium text-[#525960]">Text Size</div>
                <div className="mt-1 grid grid-cols-2 gap-1">
                  {(['standard', 'large'] as const).map((mode) => (
                    <button
                      key={mode}
                      type="button"
                      onClick={() => setTextScale(mode)}
                      className={`rounded border px-2 py-1 text-[11px] font-medium capitalize ${
                        textScale === mode
                          ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                          : 'border-[#D6D2C7] bg-white text-[#525960]'
                      }`}
                    >
                      {mode}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="font-mono text-[11px] font-semibold text-[#0F172A]">
                {formattedTime}
              </div>
              <div className="text-[10px] text-[#64748B]">{displayTz}</div>
            </div>
            <button
              type="button"
              onClick={() => setSettingsOpen((v) => !v)}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs font-medium text-[#334155] transition hover:border-[#0F5C66] hover:text-[#0F5C66]"
            >
              <Settings className="h-3.5 w-3.5" />
              Settings
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
