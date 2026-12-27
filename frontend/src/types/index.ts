export interface SourceReference {
  file_name: string;
  line_number: number;
  line_end: number;
  snippet: string;
  location_type?: string;
  location_label?: string | null;
}

export interface EvidenceFileInfo {
  file_id: string;
  file_name: string;
  file_type: string;
  size_bytes: number;
  sha256: string;
  line_count: number;
  record_count: number;
  parse_status: string;
  parse_warnings: string[];
  clock_offset_seconds: number;
  processing_time_ms: number;
  evidence_category?: string;
  domain_category?: string;
  severity_grade?: string;
  parser_name?: string;
  support_level?: string;
  mapping_required?: boolean;
  applied_mapping?: Record<string, string>;
  entity_count?: number;
  raw_metadata?: Record<string, unknown>;
}

export interface ExtractedEntity {
  entity_id: string;
  entity_type: string;
  raw_values: string[];
  canonical_value: string;
  display_label: string;
  occurrences: number;
  confidence: number;
  source_files: string[];
  source_refs: SourceReference[];
}

export interface GraphNode {
  id: string;
  label: string;
  entity_type: string;
  risk_score: number;
  is_suspect: boolean;
  occurrence_count: number;
  source_files: string[];
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship_type: string;
  reason: string;
  confidence: number;
  source_refs: SourceReference[];
}

export interface GraphResponse {
  case_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  node_count: number;
  edge_count: number;
}

export interface TimelineEvent {
  event_id: string;
  source_file: string;
  line_number: number;
  line_end: number;
  event_type: string;
  actor: string | null;
  summary: string;
  raw_timestamp: string;
  utc_timestamp: string;
  corrected_utc_timestamp: string;
  display_timestamp_ist: string;
  clock_offset_seconds: number;
  clock_corrected: boolean;
  evidence_category?: string;
  severity_grade?: string;
  tags?: string[];
  preset_flags?: string[];
  entities: string[];
  details: Record<string, unknown>;
}

export interface TimelineResponse {
  case_id: string;
  display_timezone: string;
  total_events: number;
  clock_offsets_applied: Record<string, number>;
  events: TimelineEvent[];
}

export interface Finding {
  finding_id: string;
  rule_id: string;
  title: string;
  category: string;
  severity: string;
  risk_contribution: number;
  confidence: number;
  is_gap: boolean;
  description: string;
  rationale: string;
  entities_involved: string[];
  source_refs: SourceReference[];
  timestamp_ist: string | null;
}

export interface RiskScoreBreakdownItem {
  rule_id: string;
  title: string;
  contribution: number;
  severity: string;
}

export interface SuspectProfile {
  suspect_id: string;
  label: string;
  entity_type: string;
  risk_score: number;
  risk_level: string;
  linked_entities: string[];
  rationale: string;
  disclaimer: string;
  source_refs: SourceReference[];
}

export interface FindingsResponse {
  case_id: string;
  overall_risk_score: number;
  risk_level: string;
  score_breakdown: RiskScoreBreakdownItem[];
  suspect_profiles: SuspectProfile[];
  findings: Finding[];
  evidence_gaps: Finding[];
}

export interface RetrievalMatch {
  file_name: string;
  line_number: number;
  snippet: string;
  matched_entities: string[];
  score: number;
}

export interface RetrievalResponse {
  case_id: string;
  query: string;
  total_matches: number;
  matches: RetrievalMatch[];
}

export interface EvaluationSampleSizes {
  evidence_files: number;
  ground_truth_entities: number;
  extracted_entities: number;
  ground_truth_relationships: number;
  ground_truth_ordered_events: number;
  retrieval_queries: number;
  findings_and_claims: number;
}

export interface EvaluationMetrics {
  case_id: string;
  scenario_id: string | null;
  ground_truth_available: boolean;
  entity_precision: number;
  entity_recall: number;
  entity_f1: number;
  relationship_precision: number;
  relationship_recall: number;
  relationship_f1: number;
  relationship_accuracy: number;
  event_ordering_accuracy: number;
  avg_processing_time_ms_per_file: number;
  total_processing_time_ms: number;
  evidence_retrieval_pct: number;
  report_traceability_pct: number;
  sample_sizes: EvaluationSampleSizes;
  methodology: Record<string, string>;
  details: Record<string, unknown>;
}

export interface ScenarioSummary {
  scenario_id: string;
  title: string;
  subtitle: string;
  description: string;
  default_clock_offsets_seconds: Record<string, number>;
  evidence_files: string[];
  has_ground_truth: boolean;
}

export interface ScenarioFileMetadata {
  file_name: string;
  size_bytes: number;
  sha256: string;
  line_count: number;
}

export interface ScenarioDetail extends ScenarioSummary {
  files_metadata: ScenarioFileMetadata[];
}

export interface CaseOverview {
  case_id: string;
  scenario_id: string | null;
  title: string;
  description?: string | null;
  investigation_category?: string;
  status: string;
  created_at_utc: string;
  created_at_ist: string;
  total_files: number;
  total_records: number;
  total_entities: number;
  total_relationships: number;
  total_timeline_events: number;
  total_findings: number;
  total_evidence_gaps: number;
  overall_risk_score: number;
  risk_level: string;
  primary_suspect: SuspectProfile | null;
  evidence_files: EvidenceFileInfo[];
  clock_offsets_applied: Record<string, number>;
  disclaimer: string;
}

export interface ReportMetadata {
  case_id: string;
  report_file_name: string;
  report_path: string;
  generated_at_ist: string;
  total_cited_items: number;
  verified_cited_items: number;
  traceability_pct: number;
}

export interface EvidenceLine {
  line_number: number;
  text: string;
}

export interface EvidencePreviewResponse {
  case_id: string;
  file_name: string;
  file_type: string;
  sha256: string;
  line_count: number;
  clock_offset_seconds: number;
  lines: EvidenceLine[];
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  display_timezone: string;
}

export interface CommunicationMessage {
  message_id: string;
  channel: 'whatsapp' | 'sms' | 'email' | 'chat' | string;
  source_file: string;
  line_number: number;
  line_end: number;
  sender: string;
  recipient: string | null;
  subject: string | null;
  body: string;
  raw_timestamp: string;
  display_timestamp_ist: string;
  corrected_utc_timestamp: string;
  severity_grade: string;
  tags: string[];
  entities: string[];
  metadata: Record<string, unknown>;
}

export interface CommunicationsResponse {
  case_id: string;
  total_messages: number;
  channel_counts: Record<string, number>;
  flagged_count: number;
  messages: CommunicationMessage[];
}

export interface EvidenceCapabilityItem {
  capability_id: string;
  evidence_category: string;
  evidence_type: string;
  supported_extensions: string[];
  parser_used: string;
  support_level: 'FULLY SUPPORTED' | 'PARTIALLY SUPPORTED' | 'NOT SUPPORTED' | string;
  extractable_information: string[];
  known_limitations: string[];
  manual_mapping_required: boolean;
  additional_software_required: string | null;
}

export interface EvidenceCapabilitiesResponse {
  categories: string[];
  support_levels: string[];
  supported_extensions: string[];
  canonical_fields: string[];
  ocr_engine_available: boolean;
  max_upload_bytes: number;
  capabilities: EvidenceCapabilityItem[];
}

export interface FieldMappingConfig {
  file_name: string;
  field_map: Record<string, string>;
  timestamp_format?: string | null;
  timezone: string;
  evidence_category?: string | null;
}

export interface InspectFilePreview {
  file_name: string;
  file_type: string;
  size_bytes: number;
  sha256: string;
  detected_category: string;
  support_level: string;
  parser_name: string;
  is_supported: boolean;
  mapping_required: boolean;
  warnings: string[];
  headers: string[];
  sample_rows: Record<string, unknown>[];
  suggested_mappings: Record<string, string>;
  metadata: Record<string, unknown>;
}

export interface EvidenceInspectResponse {
  files: InspectFilePreview[];
  canonical_fields: string[];
  categories: string[];
}

export interface CaseEvidenceListResponse {
  case_id: string;
  investigation_category: string;
  evidence_files: EvidenceFileInfo[];
}

export interface ThreatIntelItem {
  indicator: string;
  indicator_type: string;
  status: string;
  is_public_routable: boolean;
  cached: boolean;
  fetched_at_utc?: string | null;
  sources: string[];
  asn?: string | null;
  as_name?: string | null;
  country?: string | null;
  abuse_confidence_score?: number | null;
  total_reports?: number | null;
  notes: string;
}

export interface ThreatIntelResponse {
  case_id: string;
  providers_configured: string[];
  total_indicators: number;
  public_queried: number;
  reserved_skipped: number;
  items: ThreatIntelItem[];
  disclaimer: string;
}

export interface AISummaryResponse {
  case_id: string;
  available: boolean;
  provider: string;
  model?: string | null;
  generated_at_utc: string;
  summary_markdown: string;
  disclaimer: string;
}
