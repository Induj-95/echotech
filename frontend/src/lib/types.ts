export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "admin" | "member";
  teams: string[];
  projects: string[];
  is_active: boolean;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  title: string;
  source_type: string;
  project: string;
  team: string;
  category: string;
  author: string;
  document_date: string;
  summary: string;
  tags: string[];
  access_level: string;
  allowed_teams: string[];
  allowed_projects: string[];
  current_version: number;
  status: "queued" | "processing" | "completed" | "failed";
  error_message?: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  index?: number;
  role?: string;
  document_id: string;
  document_title: string;
  source_type?: string;
  project: string;
  team: string;
  author?: string;
  document_date?: string;
  date?: string;
  page_number: number;
  section_title: string;
  quote: string;
  score?: number;
}

export interface DiscoveryItem {
  id: string;
  trigger_document_id: string;
  historical_document_id: string;
  discovery_type: string;
  title: string;
  summary: string;
  explanation: string;
  recommendation: string;
  semantic_score: number;
  entity_overlap_score: number;
  recency_score: number;
  context_score: number;
  relevance_score: number;
  shared_entities: string[];
  citations: Citation[];
  status: "new" | "acknowledged" | "applied" | "dismissed";
  project: string;
  team: string;
  is_demo: boolean;
  created_at: string;
}

export interface ConflictItem {
  id: string;
  conflict_type: string;
  severity: "high" | "medium" | "low";
  title: string;
  description: string;
  statement_a: string;
  source_a: Record<string, any>;
  date_a?: string | null;
  statement_b: string;
  source_b: Record<string, any>;
  date_b?: string | null;
  confidence: number;
  status: "unresolved" | "resolved" | "dismissed";
  resolution_note?: string | null;
  resolved_by?: string | null;
  resolved_at?: string | null;
  project: string;
  is_demo: boolean;
  created_at: string;
}

export interface DecisionItem {
  id: string;
  document_id: string;
  title: string;
  decision_summary: string;
  decision_maker: string;
  team: string;
  project: string;
  decided_at: string;
  reasoning: string;
  alternatives_considered: string[];
  supporting_evidence: string[];
  outcome: string;
  status: "active" | "changed" | "superseded" | "reverted";
  superseded_by_id?: string | null;
  change_reason: string;
  citations: Citation[];
  is_demo: boolean;
}

export interface GraphNode {
  id: string;
  node_type: string;
  name: string;
  description: string;
  project?: string | null;
  team?: string | null;
  mention_count: number;
  properties: Record<string, any>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relation_type: string;
  weight: number;
  evidence_document_id?: string | null;
  evidence_excerpt: string;
}

export interface AnalyticsOverview {
  totals: {
    documents: number;
    completed_documents: number;
    chunks: number;
    knowledge_units: number;
    decisions_extracted: number;
    projects_represented: number;
    discoveries_generated: number;
    unresolved_conflicts: number;
    total_conflicts: number;
  };
  most_connected_entities: Array<{
    id: string;
    name: string;
    type: string;
    connections: number;
    mentions: number;
  }>;
  recurring_problems: Array<{ topic: string; count: number }>;
  ingestion_trends: Array<{ period: string; documents: number }>;
  discovery_activity: Array<{ type: string; count: number }>;
  project_breakdown: Array<{
    project: string;
    documents: number;
    problems: number;
    solutions: number;
    decisions: number;
  }>;
  knowledge_gaps: Array<{
    area: string;
    gap_type: string;
    severity: string;
    detail: string;
  }>;
  ai_efficiency: {
    total_input_tokens: number;
    total_output_tokens: number;
    estimated_cost_usd: number;
    llm_cache_hits: number;
    cache_backend: string;
    runtime_cache_hits: number;
    runtime_cache_misses: number;
  };
}
