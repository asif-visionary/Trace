import { createContext, useContext } from 'react';
import type {
  CaseOverview,
  CommunicationsResponse,
  EvaluationMetrics,
  EvidenceCapabilitiesResponse,
  ExtractedEntity,
  FieldMappingConfig,
  FindingsResponse,
  GraphResponse,
  ScenarioDetail,
  ScenarioSummary,
  TimelineResponse,
} from '../types';

export type ProcessingStatus =
  | 'idle'
  | 'loading_scenarios'
  | 'loading_demo'
  | 'processing'
  | 'uploading'
  | 'ready'
  | 'error';

export interface InvestigationContextValue {
  backendOnline: boolean;
  scenarios: ScenarioSummary[];
  cases: CaseOverview[];
  selectedScenarioId: string;
  scenarioDetail: ScenarioDetail | null;
  activeCaseId: string | null;
  overview: CaseOverview | null;
  entities: ExtractedEntity[];
  graph: GraphResponse | null;
  timeline: TimelineResponse | null;
  findings: FindingsResponse | null;
  evaluation: EvaluationMetrics | null;
  communications: CommunicationsResponse | null;
  capabilities: EvidenceCapabilitiesResponse | null;
  scenarioComparison: Record<string, EvaluationMetrics>;
  loading: boolean;
  processingStatus: ProcessingStatus;
  error: string | null;
  statusMessage: string | null;
  selectScenario: (scenarioId: string) => Promise<void>;
  selectCase: (caseId: string) => Promise<void>;
  loadDemoEvidence: (scenarioId?: string) => Promise<void>;
  processEvidence: (
    scenarioId?: string,
    clockOffsets?: Record<string, number>,
  ) => Promise<void>;
  uploadFiles: (
    files: File[],
    title?: string,
    clockOffsets?: Record<string, number>,
    options?: {
      caseId?: string;
      description?: string;
      investigationCategory?: string;
      fieldMappings?: FieldMappingConfig[];
      fileCategories?: Record<string, string>;
      whatsappKey?: string;
    },
  ) => Promise<CaseOverview | null>;
  createCustomInvestigation: (params: {
    title: string;
    description?: string;
    investigationCategory?: string;
    files?: File[];
    clockOffsets?: Record<string, number>;
    fieldMappings?: FieldMappingConfig[];
    fileCategories?: Record<string, string>;
    whatsappKey?: string;
  }) => Promise<CaseOverview | null>;
  applyCustomFieldMapping: (
    mappings: FieldMappingConfig[],
    reanalyze?: boolean,
  ) => Promise<CaseOverview | null>;
  refreshActiveCase: () => Promise<void>;
  updateCaseMetadata: (
    caseId: string,
    payload: {
      title?: string;
      description?: string;
      investigation_category?: string;
      status?: string;
    },
  ) => Promise<CaseOverview | null>;
  reanalyzeCase: (
    caseId: string,
    clockOffsetsSeconds?: Record<string, number>,
  ) => Promise<CaseOverview | null>;
  loadComparisonMetrics: () => Promise<void>;
  clearFeedback: () => void;
}

export const InvestigationContext = createContext<
  InvestigationContextValue | undefined
>(undefined);

export function useInvestigation(): InvestigationContextValue {
  const ctx = useContext(InvestigationContext);
  if (!ctx) {
    throw new Error(
      'useInvestigation must be used inside an InvestigationProvider',
    );
  }
  return ctx;
}
