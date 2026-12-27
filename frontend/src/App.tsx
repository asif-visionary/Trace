import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { AppShell } from './components/layout/AppShell';
import { InvestigationProvider } from './hooks/InvestigationProvider';
import { CaseManagement } from './pages/CaseManagement';
import { Communications } from './pages/Communications';
import { EntityExplorer } from './pages/EntityExplorer';
import { Evaluation } from './pages/Evaluation';
import { EvidenceVault } from './pages/EvidenceVault';
import { Findings } from './pages/Findings';
import { GraphView } from './pages/GraphView';
import { Overview } from './pages/Overview';
import { Reports } from './pages/Reports';
import { TimelineView } from './pages/TimelineView';

export function App() {
  return (
    <BrowserRouter>
      <InvestigationProvider>
        <AppShell>
          <ErrorBoundary>
            <Routes>
              <Route path="/cases" element={<CaseManagement />} />
              <Route path="/" element={<Overview />} />
              <Route path="/evidence" element={<EvidenceVault />} />
              <Route path="/communications" element={<Communications />} />
              <Route path="/entities" element={<EntityExplorer />} />
              <Route path="/graph" element={<GraphView />} />
              <Route path="/timeline" element={<TimelineView />} />
              <Route path="/findings" element={<Findings />} />
              <Route path="/reports" element={<Reports />} />
              <Route path="/evaluation" element={<Evaluation />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </ErrorBoundary>
        </AppShell>
      </InvestigationProvider>
    </BrowserRouter>
  );
}

export default App;
