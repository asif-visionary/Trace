import { AlertTriangle, HelpCircle, Loader2, Menu, PanelLeftOpen, Radio, RefreshCw, X } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useInvestigation } from '../../hooks/useInvestigation';
import { buildCaseFlowDiagram } from '../../utils/mermaidFlow';
import { MermaidDiagram } from '../common/MermaidDiagram';
import { StatusBadge } from '../common/StatusBadge';
import { AlertsCenter } from './AlertsCenter';

interface HeaderProps {
  sidebarCollapsed: boolean;
  onOpenSidebar: () => void;
  onToggleCollapse: () => void;
}

const PROCESSING_LABELS: Record<string, string> = {
  idle: 'Idle',
  loading_scenarios: 'Connecting',
  loading_demo: 'Loading Demo',
  processing: 'Processing',
  uploading: 'Ingesting Upload',
  ready: 'Ready',
  error: 'Error',
};

export function Header({
  sidebarCollapsed,
  onOpenSidebar,
  onToggleCollapse,
}: HeaderProps) {
  const [infoOpen, setInfoOpen] = useState(false);
  const {
    backendOnline,
    scenarios,
    cases,
    selectedScenarioId,
    scenarioDetail,
    overview,
    timeline,
    findings,
    activeCaseId,
    loading,
    processingStatus,
    selectScenario,
    selectCase,
    refreshActiveCase,
  } = useInvestigation();

  const customCases = cases.filter((c) => !c.scenario_id);
  const currentDropdownValue =
    overview?.scenario_id ?? activeCaseId ?? selectedScenarioId;
  const activeScenario = scenarios.find(
    (s) => s.scenario_id === (overview?.scenario_id ?? selectedScenarioId),
  );
  const activeDescription =
    overview?.description ??
    activeScenario?.description ??
    scenarioDetail?.description ??
    'Review uploaded files, connected people and accounts, timeline events, and findings for this case.';

  const isBusy =
    loading ||
    processingStatus === 'loading_demo' ||
    processingStatus === 'processing' ||
    processingStatus === 'uploading';

  return (
    <header className="sticky top-0 z-20 border-b border-[#E2DFD7] bg-white/95 px-4 py-3 backdrop-blur-xs sm:px-6">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={onOpenSidebar}
            className="shrink-0 rounded-lg border border-[#E2E8F0] p-1.5 text-[#475569] hover:bg-[#F8FAFC] lg:hidden"
            aria-label="Open navigation"
          >
            <Menu className="h-4 w-4" />
          </button>

          {sidebarCollapsed && (
            <button
              type="button"
              onClick={onToggleCollapse}
              className="hidden shrink-0 rounded-lg border border-[#E2E8F0] bg-white p-1.5 text-[#475569] transition hover:border-[#0F5C66] hover:text-[#0F5C66] lg:inline-flex"
              aria-label="Open sidebar"
              title="Open sidebar"
            >
              <PanelLeftOpen className="h-4 w-4" />
            </button>
          )}

          <div className="min-w-0">
            <div className="text-[11px] font-medium text-[#767D85]">
              Current Investigation
            </div>
            <div className="mt-0.5 truncate text-sm font-semibold text-[#1F2428]">
              {overview?.scenario_id === 'scenario_a'
                ? 'Scenario A'
                : overview?.scenario_id === 'scenario_b'
                  ? 'Scenario B'
                  : (overview?.title ?? 'Select or upload an investigation case')}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <label
              htmlFor="scenario-selector"
              className="shrink-0 text-[11px] font-medium text-[#525960]"
            >
              Active Case
            </label>
            <select
              id="scenario-selector"
              value={currentDropdownValue}
              disabled={isBusy || (scenarios.length === 0 && customCases.length === 0)}
              onChange={(e) => {
                const val = e.target.value;
                const isScenario = scenarios.some((s) => s.scenario_id === val);
                if (isScenario) {
                  void selectScenario(val);
                } else {
                  void selectCase(val);
                }
              }}
              className="max-w-[260px] truncate rounded-md border border-[#CFC9BC] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] focus:border-[#0F5C66] focus:outline-none disabled:opacity-60"
            >
              <optgroup label="Reference Scenarios">
                {scenarios.map((s) => (
                  <option key={s.scenario_id} value={s.scenario_id}>
                    {s.subtitle}: {s.title}
                  </option>
                ))}
              </optgroup>
              {customCases.length > 0 && (
                <optgroup label="Custom Cases">
                  {customCases.map((c) => (
                    <option key={c.case_id} value={c.case_id}>
                      {c.title}
                    </option>
                  ))}
                </optgroup>
              )}
            </select>

            <div className="relative">
              <button
                type="button"
                onClick={() => setInfoOpen((v) => !v)}
                className={`flex h-8 w-8 items-center justify-center rounded-md border transition ${
                  infoOpen
                    ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                    : 'border-[#CFC9BC] bg-white text-[#525960] hover:border-[#0F5C66] hover:text-[#0F5C66]'
                }`}
                aria-label="Show scenario and case details"
                title="Click to view case summary and flow diagram"
              >
                <HelpCircle className="h-4 w-4" />
              </button>

              {infoOpen && overview && (
                <div
                  className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/35 p-4 backdrop-blur-[1px]"
                  onClick={() => setInfoOpen(false)}
                >
                  <div
                    className="max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-[#CBD5E1] bg-white p-6 shadow-2xl"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <div className="flex items-start justify-between gap-3 pb-3">
                      <div>
                        <div className="text-[11px] font-medium text-[#0F5C66]">
                          {overview.investigation_category
                            ? overview.investigation_category
                                .replace(/_/g, ' ')
                                .replace(/\b\w/g, (c) => c.toUpperCase())
                            : 'Investigation Summary'}
                        </div>
                        <h3 className="mt-0.5 text-base font-semibold text-[#0F172A]">
                          {overview.title}
                        </h3>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge
                          label={`Risk ${overview.overall_risk_score}/100`}
                          tone={overview.overall_risk_score >= 70 ? 'critical' : 'warning'}
                        />
                        <button
                          type="button"
                          onClick={() => setInfoOpen(false)}
                          className="rounded-lg p-1 text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
                          aria-label="Close details"
                        >
                          <X className="h-4 w-4" />
                        </button>
                      </div>
                    </div>

                    <p className="text-[13px] leading-relaxed text-[#334155]">
                      {activeDescription}
                    </p>

                    <div className="mt-4">
                      <div className="mb-1.5 text-xs font-semibold text-[#0F172A]">
                        Investigation Flow Diagram
                      </div>
                      <MermaidDiagram
                        chart={buildCaseFlowDiagram(overview, timeline, findings)}
                      />
                    </div>

                    <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-center">
                      <div>
                        <div className="text-[11px] text-[#64748B]">Files</div>
                        <div className="font-mono text-xs font-semibold text-[#0F172A]">
                          {overview.total_files}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-[#64748B]">Items</div>
                        <div className="font-mono text-xs font-semibold text-[#0F172A]">
                          {overview.total_entities}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-[#64748B]">Findings</div>
                        <div className="font-mono text-xs font-semibold text-[#B91C1C]">
                          {overview.total_findings}
                        </div>
                      </div>
                    </div>

                    {overview.primary_suspect && (
                      <div className="mt-3 flex items-center justify-between text-xs text-[#475569]">
                        <span>Primary Lead:</span>
                        <span className="rounded-full bg-[#EEF2FF] px-2.5 py-0.5 font-mono font-semibold text-[#4338CA]">
                          {overview.primary_suspect.suspect_id}
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>

          {overview && overview.total_findings > 0 && (
            <Link
              to="/findings"
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-semibold transition ${
                overview.overall_risk_score >= 70
                  ? 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C] hover:bg-[#FEE2E2]'
                  : 'border-[#C7D2FE] bg-[#EEF2FF] text-[#4338CA] hover:bg-[#E0E7FF]'
              }`}
              title="Jump to items needing security review"
            >
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
              <span>
                {overview.total_findings} Finding{overview.total_findings === 1 ? '' : 's'} · Risk {overview.overall_risk_score}
              </span>
            </Link>
          )}

          <div className="hidden h-5 w-px bg-[#E2DFD7] sm:block" />

          <div className="flex items-center gap-1.5">
            <span className="text-[11px] text-[#767D85]">Case:</span>
            <StatusBadge
              label={overview?.status ?? 'unloaded'}
              tone={overview ? 'success' : 'neutral'}
            />
          </div>

          <div className="flex items-center gap-1.5">
            {isBusy && <Loader2 className="h-3.5 w-3.5 animate-spin text-[#0F5C66]" />}
            <StatusBadge
              label={PROCESSING_LABELS[processingStatus] ?? processingStatus}
              tone={
                processingStatus === 'error'
                  ? 'critical'
                  : isBusy
                    ? 'teal'
                    : 'success'
              }
            />
          </div>

          <div
            className="hidden items-center gap-1 rounded border border-[#E2DFD7] bg-[#F6F5F1] px-2 py-1 text-[11px] text-[#525960] md:flex"
            title="Backend API status"
          >
            <Radio
              className={`h-3 w-3 ${backendOnline ? 'text-[#1B653E]' : 'text-[#9F2D2D]'}`}
            />
            <span>{backendOnline ? 'API Connected' : 'API Offline'}</span>
          </div>

          <button
            type="button"
            disabled={!activeCaseId || isBusy}
            onClick={() => void refreshActiveCase()}
            className="inline-flex items-center gap-1 rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs font-medium text-[#1F2428] transition hover:bg-[#F6F5F1] disabled:opacity-50"
            title="Refresh active case from backend"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isBusy ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>

          <AlertsCenter />
        </div>
      </div>
    </header>
  );
}
