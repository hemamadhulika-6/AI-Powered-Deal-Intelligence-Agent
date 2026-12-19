export type Role = "admin" | "manager" | "sales_rep" | "viewer";
export type DealStatus = "active" | "won" | "lost";

export interface User {
  id: number;
  email: string;
  name: string;
  role: Role;
  manager_id?: number | null;
  is_active: boolean;
  is_demo: boolean;
}

export interface SystemStatus {
  app_env: string;
  demo_mode: boolean;
  ai_provider_configured: string;
  external_provider_ready: boolean;
  ai_mode: string;
  model_name: string;
  embedding_model: string;
  embedding_dim: number;
  is_fallback: boolean;
  database_backend: string;
  vector_search_enabled: boolean;
  retrieval_mode: string;
  vector_status_message: string;
  config_warnings: string[];
}

export interface Customer {
  id: number;
  name: string;
  industry?: string | null;
  size_band?: string | null;
  website?: string | null;
  notes?: string | null;
  is_demo: boolean;
  owner_id?: number | null;
  deal_count: number;
  created_at?: string;
}

export interface Deal {
  id: number;
  customer_id: number;
  customer: string;
  name: string;
  value?: number | null;
  currency: string;
  stage: string;
  expected_close_date?: string | null;
  probability_estimate?: number | null;
  probability_note: string;
  owner_id?: number | null;
  owner_name?: string | null;
  status: DealStatus;
  outcome_reason?: string | null;
  is_demo: boolean;
  interaction_count: number;
  open_risk_count: number;
}

export interface DashboardKPIs {
  customers: number;
  interactions: number;
  deals: { active: number; won: number; lost: number };
  total_pipeline_value: number;
  deals_needing_attention: number;
  objections_by_category: Record<string, number>;
  frequent_competitors: { name: string; count: number }[];
  recent_interactions: {
    id: number;
    deal_id: number;
    deal_name: string;
    customer_name: string;
    date: string;
    source_type: string;
    source_name: string;
  }[];
  upcoming_prep_tasks: {
    id: number;
    deal_id: number;
    deal_name: string;
    title: string;
    status: string;
    due_date?: string | null;
  }[];
}

export interface NotificationItem {
  id: number;
  deal_id?: number | null;
  event_type: string;
  title: string;
  message: string;
  severity: string;
  is_read: boolean;
  created_at: string;
}
