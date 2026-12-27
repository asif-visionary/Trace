import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { api } from '../services/api';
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
import { fetchComparisonMetricsMap } from './investigationHelpers';
import {
  InvestigationContext,
  type ProcessingStatus,
} from './useInvestigation';

export function InvestigationProvider({ children }: { children: ReactNode }) {
  const [backendOnline, setBackendOnline] = useState<boolean>(false);
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
  const [cases, setCases] = useState<CaseOverview[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('scenario_a');
  const [scenarioDetail, setScenarioDetail] = useState<ScenarioDetail | null>(null);
  const [activeCaseId, setActiveCaseId] = useState<string | null>(null);

  const [overview, setOverview] = useState<CaseOverview | null>(null);
  const [entities, setEntities] = useState<ExtractedEntity[]>([]);
  const [graph, setGraph] = useState<GraphResponse | null>(null);
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [findings, setFindings] = useState<FindingsResponse | null>(null);
  const [evaluation, setEvaluation] = useState<EvaluationMetrics | null>(null);
  const [communications, setCommunications] =
    useState<CommunicationsResponse | null>(null);
  const [capabilities, setCapabilities] =
    useState<EvidenceCapabilitiesResponse | null>(null);
  const [scenarioComparison, setScenarioComparison] = useState<
    Record<string, EvaluationMetrics>
  >({});

  const [loading, setLoading] = useState<boolean>(true);
  const [processingStatus, setProcessingStatus] =
    useState<ProcessingStatus>('loading_scenarios');
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const refreshCaseCatalog = useCallback(async () => {
    try {
      const list = await api.listCases();
      setCases(list);
    } catch {
      // ignore background list failure
    }
  }, []);

  const clearCaseData = useCallback(() => {
    setOverview(null);
    setEntities([]);
    setGraph(null);
    setTimeline(null);
    setFindings(null);
    setEvaluation(null);
    setCommunications(null);
  }, []);

  const fetchCaseBundle = useCallback(
    async (caseId: string, overviewOverride?: CaseOverview) => {
      const [ov, ent, gr, tl, fn, ev, comms] = await Promise.all([
        overviewOverride ? Promise.resolve(overviewOverride) : api.getCaseOverview(caseId),
        api.getCaseEntities(caseId),
        api.getCaseGraph(caseId),
        api.getCaseTimeline(caseId),
        api.getCaseFindings(caseId),
        api.getCaseEvaluation(caseId),
        api.getCaseCommunications(caseId).catch(() => null),
      ]);
      setActiveCaseId(ov.case_id);
      try {
        window.localStorage.setItem('trace_active_case_id', ov.case_id);
      } catch {
        // ignore storage restrictions
      }
      setOverview(ov);
      setEntities(ent);
      setGraph(gr);
      setTimeline(tl);
      setFindings(fn);
      setEvaluation(ev);
      setCommunications(comms);
      if (ov.scenario_id) {
        setSelectedScenarioId(ov.scenario_id);
        setScenarioComparison((prev) => ({ ...prev, [ov.scenario_id!]: ev }));
      }
      void refreshCaseCatalog();
    },
    [refreshCaseCatalog],
  );

  const loadComparisonMetrics = useCallback(async () => {
    try {
      const list = scenarios.length > 0 ? scenarios : await api.listScenarios();
      const map = await fetchComparisonMetricsMap(list, (scenarioId) =>
        api.getCaseEvaluation(scenarioId),
      );
      setScenarioComparison((prev) => ({ ...prev, ...map }));
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Failed to load comparative metrics';
      setError(message);
    }
  }, [scenarios]);

  const loadDemoEvidence = useCallback(
    async (scenarioId?: string) => {
      const targetId = scenarioId ?? selectedScenarioId;
      setLoading(true);
      setProcessingStatus('loading_demo');
      setError(null);
      setStatusMessage(null);
      try {
        const [detail, ov] = await Promise.all([
          api.getScenarioDetail(targetId),
          api.loadDemoScenario(targetId),
        ]);
        setSelectedScenarioId(targetId);
        setScenarioDetail(detail);
        await fetchCaseBundle(ov.case_id, ov);
        setProcessingStatus('ready');
        setStatusMessage(null);
      } catch (err) {
        clearCaseData();
        setProcessingStatus('error');
        setError(err instanceof Error ? err.message : 'Failed to load demo evidence');
      } finally {
        setLoading(false);
      }
    },
    [selectedScenarioId, fetchCaseBundle, clearCaseData],
  );

  const processEvidence = useCallback(
    async (scenarioId?: string, clockOffsets?: Record<string, number>) => {
      const targetId = scenarioId ?? selectedScenarioId;
      setLoading(true);
      setProcessingStatus('processing');
      setError(null);
      setStatusMessage(null);
      try {
        const ov = await api.analyzeScenario(targetId, clockOffsets);
        await fetchCaseBundle(ov.case_id, ov);
        setProcessingStatus('ready');
        setStatusMessage(null);
      } catch (err) {
        clearCaseData();
        setProcessingStatus('error');
        setError(err instanceof Error ? err.message : 'Evidence processing failed');
      } finally {
        setLoading(false);
      }
    },
    [selectedScenarioId, fetchCaseBundle, clearCaseData],
  );

  const selectScenario = useCallback(
    async (scenarioId: string) => {
      setSelectedScenarioId(scenarioId);
      await loadDemoEvidence(scenarioId);
    },
    [loadDemoEvidence],
  );

  const selectCase = useCallback(
    async (caseId: string) => {
      setLoading(true);
      setProcessingStatus('processing');
      setError(null);
      setStatusMessage(null);
      try {
        await fetchCaseBundle(caseId);
        setProcessingStatus('ready');
        setStatusMessage(null);
      } catch (err) {
        clearCaseData();
        setProcessingStatus('error');
        setError(err instanceof Error ? err.message : 'Failed to load persisted case');
      } finally {
        setLoading(false);
      }
    },
    [fetchCaseBundle, clearCaseData],
  );

  const uploadFiles = useCallback(
    async (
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
    ): Promise<CaseOverview | null> => {
      setLoading(true);
      setProcessingStatus('uploading');
      setError(null);
      setStatusMessage(null);
      try {
        const ov = await api.uploadEvidence(files, title, clockOffsets, options);
        await fetchCaseBundle(ov.case_id, ov);
        setProcessingStatus('ready');
        setStatusMessage(null);
        return ov;
      } catch (err) {
        clearCaseData();
        setProcessingStatus('error');
        setError(err instanceof Error ? err.message : 'Evidence upload failed');
        return null;
      } finally {
        setLoading(false);
      }
    },
    [fetchCaseBundle, clearCaseData],
  );

  const createCustomInvestigation = useCallback(
    async (params: {
      title: string;
      description?: string;
      investigationCategory?: string;
      files?: File[];
      clockOffsets?: Record<string, number>;
      fieldMappings?: FieldMappingConfig[];
      fileCategories?: Record<string, string>;
      whatsappKey?: string;
    }): Promise<CaseOverview | null> => {
      setLoading(true);
      setProcessingStatus('uploading');
      setError(null);
      setStatusMessage(null);
      try {
        const ov = await api.createCustomCase(params);
        await fetchCaseBundle(ov.case_id, ov);
        setProcessingStatus('ready');
        setStatusMessage(null);
        return ov;
      } catch (err) {
        clearCaseData();
        setProcessingStatus('error');
        setError(err instanceof Error ? err.message : 'Custom investigation creation failed');
        return null;
      } finally {
        setLoading(false);
      }
    },
    [fetchCaseBundle, clearCaseData],
  );

  const applyCustomFieldMapping = useCallback(
    async (
      mappings: FieldMappingConfig[],
      reanalyze = true,
    ): Promise<CaseOverview | null> => {
      if (!activeCaseId) return null;
      setLoading(true);
      setProcessingStatus('processing');
      setError(null);
      try {
        const ov = await api.applyCaseFieldMapping(activeCaseId, mappings, reanalyze);
        await fetchCaseBundle(ov.case_id, ov);
        setProcessingStatus('ready');
        setStatusMessage(null);
        return ov;
      } catch (err) {
        setProcessingStatus('error');
        setError(err instanceof Error ? err.message : 'Field mapping update failed');
        return null;
      } finally {
        setLoading(false);
      }
    },
    [activeCaseId, fetchCaseBundle],
  );

  const refreshActiveCase = useCallback(async () => {
    if (!activeCaseId) return;
    setLoading(true);
    setError(null);
    try {
      await fetchCaseBundle(activeCaseId);
      setProcessingStatus('ready');
    } catch (err) {
      clearCaseData();
      setProcessingStatus('error');
      setError(err instanceof Error ? err.message : 'Failed to refresh case');
    } finally {
      setLoading(false);
    }
  }, [activeCaseId, fetchCaseBundle, clearCaseData]);

  const updateCaseMetadata = useCallback(
    async (
      caseId: string,
      payload: {
        title?: string;
        description?: string;
        investigation_category?: string;
        status?: string;
      },
    ): Promise<CaseOverview | null> => {
      setLoading(true);
      setError(null);
      setStatusMessage(null);
      try {
        const updated = await api.updateCase(caseId, payload);
        if (activeCaseId === caseId) {
          await fetchCaseBundle(caseId, updated);
        } else {
          await refreshCaseCatalog();
        }
        setStatusMessage(null);
        return updated;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to update case');
        return null;
      } finally {
        setLoading(false);
      }
    },
    [activeCaseId, fetchCaseBundle, refreshCaseCatalog],
  );

  const reanalyzeCase = useCallback(
    async (
      caseId: string,
      clockOffsetsSeconds?: Record<string, number>,
    ): Promise<CaseOverview | null> => {
      setLoading(true);
      setProcessingStatus('processing');
      setError(null);
      setStatusMessage(null);
      try {
        const updated = await api.reanalyzeCase(caseId, clockOffsetsSeconds);
        await fetchCaseBundle(updated.case_id, updated);
        setProcessingStatus('ready');
        setStatusMessage(null);
        return updated;
      } catch (err) {
        setProcessingStatus('error');
        setError(err instanceof Error ? err.message : 'Failed to re-analyze case');
        return null;
      } finally {
        setLoading(false);
      }
    },
    [fetchCaseBundle],
  );

  const clearFeedback = useCallback(() => {
    setError(null);
    setStatusMessage(null);
  }, []);

  useEffect(() => {
    let active = true;
    async function bootstrap() {
      setLoading(true);
      setProcessingStatus('loading_scenarios');
      setError(null);
      try {
        const [health, scenarioList, caps, existingCases] = await Promise.all([
          api.getHealth(),
          api.listScenarios(),
          api.getEvidenceCapabilities().catch(() => null),
          api.listCases().catch(() => []),
        ]);
        if (!active) return;
        setBackendOnline(health.status === 'ok');
        setScenarios(scenarioList);
        setCapabilities(caps);
        setCases(existingCases);

        let savedCaseId: string | null = null;
        try {
          savedCaseId = window.localStorage.getItem('trace_active_case_id');
        } catch {
          savedCaseId = null;
        }
        const matchedSaved = savedCaseId
          ? existingCases.find((c) => c.case_id === savedCaseId)
          : undefined;

        if (matchedSaved) {
          if (matchedSaved.scenario_id) {
            setSelectedScenarioId(matchedSaved.scenario_id);
            const detail = await api.getScenarioDetail(matchedSaved.scenario_id).catch(() => null);
            if (active && detail) setScenarioDetail(detail);
          }
          await fetchCaseBundle(matchedSaved.case_id, matchedSaved);
        } else {
          const initialId = scenarioList[0]?.scenario_id ?? 'scenario_a';
          setSelectedScenarioId(initialId);

          const [detail, ov] = await Promise.all([
            api.getScenarioDetail(initialId),
            api.loadDemoScenario(initialId),
          ]);
          if (!active) return;
          setScenarioDetail(detail);
          await fetchCaseBundle(ov.case_id, ov);
        }
        if (!active) return;
        setProcessingStatus('ready');
      } catch (err) {
        if (!active) return;
        setBackendOnline(false);
        clearCaseData();
        setProcessingStatus('error');
        setError(
          err instanceof Error
            ? `Unable to connect to Trace API: ${err.message}`
            : 'Unable to connect to Trace API',
        );
      } finally {
        if (active) setLoading(false);
      }
    }
    void bootstrap();
    return () => {
      active = false;
    };
  }, [fetchCaseBundle, clearCaseData]);

  return (
    <InvestigationContext.Provider
      value={{
        backendOnline,
        scenarios,
        cases,
        selectedScenarioId,
        scenarioDetail,
        activeCaseId,
        overview,
        entities,
        graph,
        timeline,
        findings,
        evaluation,
        communications,
        capabilities,
        scenarioComparison,
        loading,
        processingStatus,
        error,
        statusMessage,
        selectScenario,
        selectCase,
        loadDemoEvidence,
        processEvidence,
        uploadFiles,
        createCustomInvestigation,
        applyCustomFieldMapping,
        refreshActiveCase,
        updateCaseMetadata,
        reanalyzeCase,
        loadComparisonMetrics,
        clearFeedback,
      }}
    >
      {children}
    </InvestigationContext.Provider>
  );
}
