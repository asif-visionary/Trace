import { Loader2 } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';
import { executeRetryAction } from '../../hooks/investigationHelpers';
import { useInvestigation } from '../../hooks/useInvestigation';
import { ErrorState } from '../common/ErrorState';
import { Header } from './Header';
import { Sidebar } from './Sidebar';

interface AppShellProps {
  children: ReactNode;
}

const PIPELINE_STEPS = [
  'Reading evidence files and checking file integrity...',
  'Finding people, accounts, devices, and key details...',
  'Aligning timestamps and adjusting source clock differences...',
  'Connecting related items and checking for unusual patterns...',
];

export function AppShell({ children }: AppShellProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [stepIdx, setStepIdx] = useState(0);
  const {
    activeCaseId,
    loading,
    processingStatus,
    error,
    refreshActiveCase,
    loadDemoEvidence,
  } = useInvestigation();

  const isBusy =
    loading ||
    processingStatus === 'loading_demo' ||
    processingStatus === 'processing' ||
    processingStatus === 'uploading';

  useEffect(() => {
    if (!isBusy) return;
    const timer = window.setInterval(() => {
      setStepIdx((prev) => (prev + 1) % PIPELINE_STEPS.length);
    }, 650);
    return () => {
      window.clearInterval(timer);
    };
  }, [isBusy]);

  const activeStepLabel = PIPELINE_STEPS[isBusy ? stepIdx % PIPELINE_STEPS.length : 0];

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-[#0F172A]">
      <Sidebar
        open={sidebarOpen}
        collapsed={sidebarCollapsed}
        onClose={() => setSidebarOpen(false)}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          sidebarCollapsed={sidebarCollapsed}
          onOpenSidebar={() => setSidebarOpen(true)}
          onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        />

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl space-y-5">
            {isBusy && !error && (
              <div
                role="status"
                aria-live="polite"
                className="flex items-center justify-between gap-3 rounded-md border border-[#B8D7DA] bg-[#EFF7F8] px-4 py-2.5 text-xs text-[#0B4A52]"
              >
                <div className="flex items-center gap-2.5">
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#0F5C66]" />
                  <span className="font-medium">{activeStepLabel}</span>
                </div>
                <span className="hidden font-mono text-[11px] text-[#0F5C66] sm:inline">
                  Running Pipeline
                </span>
              </div>
            )}

            {error && (
              <ErrorState
                message={error}
                onRetry={() => {
                  void executeRetryAction(
                    activeCaseId,
                    refreshActiveCase,
                    loadDemoEvidence,
                  );
                }}
              />
            )}

            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
