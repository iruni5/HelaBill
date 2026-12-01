/**
 * Hand-written types for docs/api-contract.md. Money, units, rates and confidences are
 * decimal STRINGS. `npm run gen:api` can generate types from the live OpenAPI spec later.
 */

export type Lang = "en" | "si" | "ta";
export type Decimal = string;
export type IsoDate = string;
export type IsoDateTime = string;

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

export interface ErrorBody {
  error: { code: string; message: string; details?: Record<string, unknown>; request_id?: string };
}

// ---------------------------------------------------------------- health & auth

export interface Health {
  status: string;
  version: string;
  environment: string;
  auth_mode: "supabase" | "local";
  ai_available: boolean;
  ocr_available: boolean;
  tariffs: { verified: number; draft: number; allow_draft: boolean };
}

export interface DevAuthResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: { id: string; email: string };
}

// ---------------------------------------------------------------- profile

export interface Premises {
  id: string;
  nickname: string;
  utility: "CEB" | "LECO";
  tariff_category: string;
  account_ref_last4: string | null;
  created_at: IsoDateTime;
}

export interface Me {
  id: string;
  email: string;
  display_name: string | null;
  preferred_language: Lang;
  is_admin: boolean;
  premises: Premises[];
}

// ---------------------------------------------------------------- documents

export type DocStatus =
  "uploaded" | "queued" | "processing" | "needs_review" | "confirmed" | "failed";
export type DocStage = "queued" | "reading" | "extracting" | "checking" | "done" | "failed";
export type FieldStatus = "ok" | "needs_review" | "missing" | "corrected";

export interface UploadAccepted {
  document_id: string;
  job_id: number | string;
  status: DocStatus;
}

export interface DocumentListItem {
  id: string;
  filename: string;
  status: DocStatus;
  created_at: IsoDateTime;
  bill_id: string | null;
}

export interface DocumentStatus extends DocumentListItem {
  mime_type: string;
  stage: DocStage;
  progress_pct: number;
  error_code: string | null;
}

export interface FileUrl {
  url: string;
  expires_at: IsoDateTime;
}

export type FieldName =
  | "account_number"
  | "period_start"
  | "period_end"
  | "billing_days"
  | "prev_reading"
  | "curr_reading"
  | "units_kwh"
  | "tariff_category"
  | "energy_charge"
  | "fixed_charge"
  | "sscl"
  | "arrears"
  | "total_payable"
  | "due_date";

export interface BBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  page_width: number;
  page_height: number;
}

export interface ExtractedField {
  name: FieldName | string;
  value: string | null;
  raw_text: string | null;
  confidence: Decimal | null;
  status: FieldStatus;
  page: number | null;
  bbox: BBox | null;
  user_value: string | null;
}

export interface ValidationCheck {
  rule: string;
  passed: boolean;
  message: string;
  fields: string[];
}

export interface Extraction {
  document_id: string;
  run_id: string;
  route: "text" | "ocr" | "hybrid";
  layout_id: string | null;
  fields: ExtractedField[];
  checks: ValidationCheck[];
  can_confirm: boolean;
  unresolved: string[];
}

// ---------------------------------------------------------------- calculations

export interface LineItem {
  label_key: string;
  kind: "energy" | "fixed" | "levy";
  units: Decimal | null;
  rate: Decimal | null;
  amount: Decimal;
  block_from: Decimal | null;
  block_to: Decimal | null;
  tariff_version_id: string;
  segment: number;
  source_pages: string;
}

export interface Segment {
  index: number;
  tariff_version_id: string;
  start: IsoDate;
  end: IsoDate;
  days: number;
  units_kwh: Decimal;
  regime_id: string;
}

export interface TariffSourceRef {
  title: string;
  url: string;
  pages: string;
}

export type TariffStatus = "draft" | "verified" | "retired";

export interface TariffVersionRef {
  id: string;
  status: TariffStatus;
  effective_from: IsoDate;
  effective_to: IsoDate | null;
  source: TariffSourceRef;
}

export interface Calculation {
  id: string | null;
  created_at: IsoDateTime | null;
  engine_version: string;
  total: Decimal;
  energy_total: Decimal;
  fixed_total: Decimal;
  levy_total: Decimal;
  is_estimate: boolean;
  warnings: string[];
  line_items: LineItem[];
  segments: Segment[];
  tariff_versions: TariffVersionRef[];
}

export interface CalculatorRequest {
  category?: string;
  period_start: IsoDate;
  period_end: IsoDate;
  units_kwh?: Decimal;
  prev_reading?: number;
  curr_reading?: number;
  meter_digits?: number;
}

// ---------------------------------------------------------------- bills

export type BillSource = "upload" | "manual" | "synthetic";

export interface Bill {
  id: string;
  premises_id: string;
  document_id: string | null;
  source: BillSource;
  period_start: IsoDate;
  period_end: IsoDate;
  days: number;
  prev_reading: number | null;
  curr_reading: number | null;
  meter_rollover: boolean;
  units_kwh: Decimal;
  tariff_category: string;
  printed_total: Decimal | null;
  printed_breakdown: Record<string, unknown>;
  due_date: IsoDate | null;
  confirmed_at: IsoDateTime;
}

export interface BillSummary {
  id: string;
  period_start: IsoDate;
  period_end: IsoDate;
  days: number;
  units_kwh: Decimal;
  printed_total: Decimal | null;
  calculated_total: Decimal | null;
  difference: Decimal | null;
  daily_avg_kwh: Decimal;
  cost_per_kwh: Decimal | null;
  is_estimate: boolean;
  source: BillSource;
  regime_ids: string[];
  tariff_version_ids: string[];
}

export interface BillWrite {
  premises_id?: string;
  period_start: IsoDate;
  period_end: IsoDate;
  units_kwh?: Decimal;
  prev_reading?: number;
  curr_reading?: number;
  meter_digits?: number;
  printed_total?: Decimal;
  due_date?: IsoDate;
  tariff_category?: string;
}

export interface BillWithCalculation {
  bill: Bill;
  calculation: Calculation;
}

export interface BillDetail extends BillWithCalculation {
  document: { id: string; filename: string } | null;
  /** Server-computed summary, including difference = printed − calculated. */
  summary: BillSummary;
}

export interface BillCompare {
  a: BillSummary;
  b: BillSummary;
  deltas: {
    units: Decimal | null;
    units_pct: Decimal | null;
    total: Decimal | null;
    total_pct: Decimal | null;
    daily_avg: Decimal | null;
    cost_per_unit: Decimal | null;
    days: number | null;
  };
  explanation_keys: string[];
  different_premises: boolean;
}

// ---------------------------------------------------------------- tariffs

export interface TariffListItem extends TariffVersionRef {
  category: string;
}

export interface TariffDetail extends TariffListItem {
  base_period_days: number;
  regimes: Array<{
    id: string;
    min_kwh_exclusive: Decimal | null;
    max_kwh: Decimal | null;
    blocks: Array<{
      from: Decimal;
      to: Decimal | null;
      energy_rate: Decimal;
      fixed_charge: Decimal;
    }>;
  }>;
  levies: Array<{ id: string; rate: Decimal; base: string }>;
  policies: Record<string, string>;
  policies_verified: string[];
  advisories: string[];
  notes: string;
}

// ---------------------------------------------------------------- analytics

export interface AnalyticsFlag {
  code: string;
  severity: "info" | "warn";
  params: Record<string, string | number | null>;
}

export interface AnalyticsSummary {
  latest_bill: BillSummary | null;
  previous_bill: BillSummary | null;
  change_vs_previous: {
    units: Decimal | null;
    units_pct: Decimal | null;
    total: Decimal | null;
    total_pct: Decimal | null;
    daily_avg: Decimal | null;
    daily_avg_pct: Decimal | null;
  } | null;
  avg_daily_kwh: Decimal | null;
  avg_cost_per_kwh: Decimal | null;
  bill_count: number;
  has_demo_data: boolean;
  flags: AnalyticsFlag[];
}

export interface ConsumptionPoint {
  bill_id: string;
  period_start: IsoDate;
  period_end: IsoDate;
  days: number;
  units_kwh: Decimal;
  daily_avg: Decimal;
  total: Decimal | null;
  is_estimate: boolean;
  source: BillSource;
}

// ---------------------------------------------------------------- assistant

export interface Citation {
  id: string;
  chunk_id: number | string;
  document_id: string;
  title: string;
  publisher: string;
  published_on: IsoDate | null;
  url: string;
  page: number | null;
  section: string | null;
  snippet: string;
}

export interface Conversation {
  id: string;
  title: string | null;
  language: Lang;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

export interface ChatMessage {
  id: number | string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  created_at: IsoDateTime;
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessage[];
}

export interface AssistantUsage {
  requests_today: number;
  daily_limit: number;
  available: boolean;
}

export interface DoneEvent {
  message_id: number | string;
  content: string;
  citations: Citation[];
  usage: { requests_today: number; daily_limit: number };
  guard?: { numeric_removed: number; citations_removed: number };
}

// ---------------------------------------------------------------- knowledge

export interface KnowledgeDocument {
  id: string;
  title: string;
  publisher: string;
  doc_type: string;
  published_on: IsoDate | null;
  url: string;
  language: Lang;
  status: string;
}

export interface KnowledgeResult {
  document: {
    id: string;
    title: string;
    publisher: string;
    url: string;
    published_on: IsoDate | null;
  };
  section: string | null;
  page: number | null;
  snippet: string;
  score: number | string;
}
