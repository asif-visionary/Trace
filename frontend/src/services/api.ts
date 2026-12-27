import type {
  AISummaryResponse,
  CaseEvidenceListResponse,
  CaseOverview,
  CommunicationsResponse,
  EvaluationMetrics,
  EvidenceCapabilitiesResponse,
  EvidenceInspectResponse,
  EvidencePreviewResponse,
  ExtractedEntity,
  FieldMappingConfig,
  FindingsResponse,
  GraphResponse,
  HealthResponse,
  ReportMetadata,
  RetrievalResponse,
  ScenarioDetail,
  ScenarioSummary,
  ThreatIntelResponse,
  TimelineResponse,
} from '../types';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api';

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) {
        detail = errBody.detail;
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export const api = {
  getHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>('/health');
  },

  listScenarios(): Promise<ScenarioSummary[]> {
    return requestJson<ScenarioSummary[]>('/scenarios');
  },

  getScenarioDetail(scenarioId: string): Promise<ScenarioDetail> {
    return requestJson<ScenarioDetail>(`/scenarios/${encodeURIComponent(scenarioId)}`);
  },

  loadDemoScenario(scenarioId: string): Promise<CaseOverview> {
    return requestJson<CaseOverview>(
      `/scenarios/${encodeURIComponent(scenarioId)}/load-demo`,
      { method: 'POST' },
    );
  },

  analyzeScenario(
    scenarioId: string,
    clockOffsetsSeconds?: Record<string, number>,
  ): Promise<CaseOverview> {
    return requestJson<CaseOverview>(
      `/scenarios/${encodeURIComponent(scenarioId)}/analyze`,
      {
        method: 'POST',
        body: JSON.stringify(
          clockOffsetsSeconds !== undefined
            ? { clock_offsets_seconds: clockOffsetsSeconds }
            : {},
        ),
      },
    );
  },

  getEvidenceCapabilities(): Promise<EvidenceCapabilitiesResponse> {
    return requestJson<EvidenceCapabilitiesResponse>('/evidence/capabilities');
  },

  inspectEvidence(
    files: File[],
    defaultCategory?: string,
  ): Promise<EvidenceInspectResponse> {
    const formData = new FormData();
    for (const file of files) {
      formData.append('files', file);
    }
    if (defaultCategory && defaultCategory.trim()) {
      formData.append('default_category', defaultCategory.trim());
    }
    return requestJson<EvidenceInspectResponse>('/evidence/inspect', {
      method: 'POST',
      body: formData,
    });
  },

  createCustomCase(params: {
    title: string;
    description?: string;
    investigationCategory?: string;
    files?: File[];
    clockOffsets?: Record<string, number>;
    fieldMappings?: FieldMappingConfig[];
    fileCategories?: Record<string, string>;
    whatsappKey?: string;
  }): Promise<CaseOverview> {
    const formData = new FormData();
    formData.append('title', params.title.trim() || 'Custom Digital Forensics Investigation');
    if (params.description?.trim()) {
      formData.append('description', params.description.trim());
    }
    formData.append(
      'investigation_category',
      params.investigationCategory?.trim() || 'CUSTOM DATASET',
    );
    if (params.clockOffsets && Object.keys(params.clockOffsets).length > 0) {
      formData.append('clock_offsets_json', JSON.stringify(params.clockOffsets));
    }
    if (params.fieldMappings && params.fieldMappings.length > 0) {
      formData.append('field_mappings_json', JSON.stringify(params.fieldMappings));
    }
    if (params.fileCategories && Object.keys(params.fileCategories).length > 0) {
      formData.append('file_categories_json', JSON.stringify(params.fileCategories));
    }
    if (params.whatsappKey?.trim()) {
      formData.append('whatsapp_key', params.whatsappKey.trim());
    }
    for (const file of params.files ?? []) {
      formData.append('files', file);
    }
    return requestJson<CaseOverview>('/cases', {
      method: 'POST',
      body: formData,
    });
  },

  listCases(): Promise<CaseOverview[]> {
    return requestJson<CaseOverview[]>('/cases');
  },

  getCase(caseId: string): Promise<CaseOverview> {
    return requestJson<CaseOverview>(`/cases/${encodeURIComponent(caseId)}`);
  },

  updateCase(
    caseId: string,
    payload: {
      title?: string;
      description?: string;
      investigation_category?: string;
      status?: string;
    },
  ): Promise<CaseOverview> {
    return requestJson<CaseOverview>(`/cases/${encodeURIComponent(caseId)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  uploadEvidence(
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
  ): Promise<CaseOverview> {
    const formData = new FormData();
    for (const file of files) {
      formData.append('files', file);
    }
    if (options?.caseId) {
      formData.append('case_id', options.caseId);
    }
    if (title && title.trim()) {
      formData.append('title', title.trim());
    }
    if (options?.description?.trim()) {
      formData.append('description', options.description.trim());
    }
    if (options?.investigationCategory?.trim()) {
      formData.append('investigation_category', options.investigationCategory.trim());
    }
    if (clockOffsets && Object.keys(clockOffsets).length > 0) {
      formData.append('clock_offsets_json', JSON.stringify(clockOffsets));
    }
    if (options?.fieldMappings && options.fieldMappings.length > 0) {
      formData.append('field_mappings_json', JSON.stringify(options.fieldMappings));
    }
    if (options?.fileCategories && Object.keys(options.fileCategories).length > 0) {
      formData.append('file_categories_json', JSON.stringify(options.fileCategories));
    }
    if (options?.whatsappKey?.trim()) {
      formData.append('whatsapp_key', options.whatsappKey.trim());
    }
    const targetUrl = options?.caseId
      ? `/cases/${encodeURIComponent(options.caseId)}/evidence`
      : '/evidence/upload';
    return requestJson<CaseOverview>(targetUrl, {
      method: 'POST',
      body: formData,
    });
  },

  getCaseEvidence(caseId: string): Promise<CaseEvidenceListResponse> {
    return requestJson<CaseEvidenceListResponse>(
      `/cases/${encodeURIComponent(caseId)}/evidence`,
    );
  },

  applyCaseFieldMapping(
    caseId: string,
    mappings: FieldMappingConfig[],
    reanalyze = true,
  ): Promise<CaseOverview> {
    return requestJson<CaseOverview>(
      `/cases/${encodeURIComponent(caseId)}/field-mapping`,
      {
        method: 'POST',
        body: JSON.stringify({ mappings, reanalyze }),
      },
    );
  },

  reanalyzeCase(
    caseId: string,
    clockOffsetsSeconds?: Record<string, number>,
    mappings?: FieldMappingConfig[],
  ): Promise<CaseOverview> {
    return requestJson<CaseOverview>(
      `/cases/${encodeURIComponent(caseId)}/reanalyze`,
      {
        method: 'POST',
        body: JSON.stringify({
          clock_offsets_seconds: clockOffsetsSeconds,
          mappings,
        }),
      },
    );
  },

  getCaseOverview(caseId: string): Promise<CaseOverview> {
    return requestJson<CaseOverview>(`/cases/${encodeURIComponent(caseId)}/overview`);
  },

  getCaseEntities(caseId: string, entityType?: string): Promise<ExtractedEntity[]> {
    const query = entityType ? `?entity_type=${encodeURIComponent(entityType)}` : '';
    return requestJson<ExtractedEntity[]>(
      `/cases/${encodeURIComponent(caseId)}/entities${query}`,
    );
  },

  getCaseGraph(caseId: string): Promise<GraphResponse> {
    return requestJson<GraphResponse>(`/cases/${encodeURIComponent(caseId)}/graph`);
  },

  getCaseTimeline(caseId: string): Promise<TimelineResponse> {
    return requestJson<TimelineResponse>(`/cases/${encodeURIComponent(caseId)}/timeline`);
  },

  getCaseFindings(caseId: string): Promise<FindingsResponse> {
    return requestJson<FindingsResponse>(`/cases/${encodeURIComponent(caseId)}/findings`);
  },

  getCaseEvaluation(caseId: string): Promise<EvaluationMetrics> {
    return requestJson<EvaluationMetrics>(`/cases/${encodeURIComponent(caseId)}/evaluation`);
  },

  getCaseCommunications(caseId: string): Promise<CommunicationsResponse> {
    return requestJson<CommunicationsResponse>(
      `/cases/${encodeURIComponent(caseId)}/communications`,
    );
  },

  searchCaseEvidence(caseId: string, query: string, limit = 50): Promise<RetrievalResponse> {
    const params = new URLSearchParams({ q: query, limit: String(limit) });
    return requestJson<RetrievalResponse>(
      `/cases/${encodeURIComponent(caseId)}/search?${params.toString()}`,
    );
  },

  getEvidencePreview(caseId: string, fileName: string): Promise<EvidencePreviewResponse> {
    return requestJson<EvidencePreviewResponse>(
      `/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(fileName)}`,
    );
  },

  listCaseReports(caseId: string): Promise<ReportMetadata[]> {
    return requestJson<ReportMetadata[]>(
      `/cases/${encodeURIComponent(caseId)}/reports`,
    );
  },

  getReportMetadata(caseId: string): Promise<ReportMetadata> {
    return requestJson<ReportMetadata>(
      `/cases/${encodeURIComponent(caseId)}/report/metadata`,
    );
  },

  async downloadReportBlob(caseId: string): Promise<Blob> {
    const response = await fetch(
      `${API_BASE_URL}/cases/${encodeURIComponent(caseId)}/report`,
    );
    if (!response.ok) {
      throw new ApiError(response.status, `Failed to download report (${response.status})`);
    }
    return response.blob();
  },

  enrichCaseIndicators(caseId: string): Promise<ThreatIntelResponse> {
    return requestJson<ThreatIntelResponse>(
      `/cases/${encodeURIComponent(caseId)}/enrich`,
      { method: 'POST' },
    );
  },

  draftAiSummary(caseId: string): Promise<AISummaryResponse> {
    return requestJson<AISummaryResponse>(
      `/cases/${encodeURIComponent(caseId)}/ai-summary`,
      { method: 'POST' },
    );
  },
};
