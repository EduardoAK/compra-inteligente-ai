export type DataSourceType = 'SEFAZ_REAL' | 'XML_IMPORTADO' | 'MANUAL' | 'DEMO_SIMULADA'

export interface CategoryItem {
  id: number
  name: string
  kind: 'financial' | 'nutritional'
  slug: string
  description: string
  color_hex: string
}

export interface CategoriesResponse {
  financial: CategoryItem[]
  nutritional: CategoryItem[]
}

export interface UserSettings {
  user_name: string
  default_monthly_budget: number
  alert_threshold_pct: number
  ai_provider: string
  ai_configured: boolean
  database_backend: string
}

export interface Establishment {
  id: number
  cnpj: string | null
  name: string
  state_uf: string | null
  city: string | null
}

export interface InvoiceItem {
  id: number
  product_id: number
  raw_description: string
  quantity: number
  unit: string
  unit_price: number
  total_price: number
  financial_category: string
  nutritional_category: string
  classification_confidence: string
}

export interface Invoice {
  id: number
  access_key: string | null
  qr_code_url: string | null
  purchased_at: string
  total_amount: number
  items_count: number
  data_source: DataSourceType
  notes: string | null
  created_at: string
  establishment: Establishment
  items: InvoiceItem[]
}

export interface QRCodeMetadata {
  raw_content: string
  url: string | null
  access_key: string | null
  cnpj_from_key: string | null
  state_uf: string | null
  is_official_sefaz_domain: boolean
}

export interface QRCodeLookupResponse {
  status: 'success' | 'blocked_or_unavailable' | 'unsupported_portal_layout' | 'invalid_qr'
  message: string
  metadata: QRCodeMetadata
  invoice: Invoice | null
  fallback_suggestions: string[]
}

export interface ProductItem {
  id: number
  normalized_name: string
  display_name: string
  financial_category: string
  nutritional_category: string
  classification_confidence: string
  classification_source: string
  user_corrected: boolean
  last_unit_price: number | null
  updated_at: string
  occurrences: number
}

export interface ClassifyPreview {
  raw_description: string
  expanded_text: string
  tokens: string[]
  financial_category: string
  nutritional_category: string
  classification_confidence: string
  classification_source: string
  explanation: string
}

export interface BudgetStatus {
  month_ref: string
  limit_amount: number
  spent_amount: number
  remaining_amount: number
  used_pct: number
  alert_threshold_pct: number
  status: 'ok' | 'alerta' | 'excedido'
  alert_message: string
}

export interface CategorySpend {
  category: string
  total_spent: number
  percentage: number
  items_count: number
  color_hex: string
}

export interface MonthlyComparison {
  month_ref: string
  total_spent: number
  invoice_count: number
  budget_limit: number
}

export interface TopProduct {
  product_id: number
  product_name: string
  financial_category: string
  total_quantity: number
  purchase_count: number
  total_spent: number
  avg_unit_price: number
}

export interface EstablishmentSpend {
  establishment_id: number
  name: string
  cnpj: string | null
  visit_count: number
  total_spent: number
}

export interface PriceComparison {
  product_id: number
  product_name: string
  min_price: number
  max_price: number
  latest_price: number
  variation_pct: number
  cheapest_establishment: string
  latest_establishment: string
  records_count: number
}

export interface FinanceSummary {
  month_ref: string
  day_total: number
  week_total: number
  month_total: number
  previous_month_total: number
  month_change_pct: number | null
  total_all_time: number
  invoice_count_month: number
  invoice_count_total: number
  average_ticket: number
  budget: BudgetStatus
  category_breakdown: CategorySpend[]
  monthly_series: MonthlyComparison[]
  top_products_by_quantity: TopProduct[]
  top_products_by_spend: TopProduct[]
  top_establishments: EstablishmentSpend[]
  price_comparisons: PriceComparison[]
}

export interface ScoreCriterion {
  name: string
  points: number
  max_points: number
  description: string
}

export interface NutritionGroupBreakdown {
  category: string
  items_count: number
  total_spent: number
  percentage_of_food: number
  color_hex: string
}

export interface FoodSubstitution {
  purchased_item: string
  nutritional_category: string
  suggested_swap: string
  reason: string
}

export interface NutritionSummary {
  month_ref: string
  has_sufficient_data: boolean
  quality_score: number
  quality_label: string
  food_items_analyzed: number
  non_food_items_excluded: number
  unknown_items_count: number
  fresh_produce_variety_count: number
  protein_items_count: number
  ultraprocessed_share_pct: number
  sugary_drinks_and_sweets_share_pct: number
  fresh_and_protein_share_pct: number
  group_breakdown: NutritionGroupBreakdown[]
  score_criteria: ScoreCriterion[]
  highlights: string[]
  alerts: string[]
  substitutions: FoodSubstitution[]
  disclaimer: string
}

export interface RecommendationItem {
  domain: 'financial' | 'nutritional'
  priority: 'alta' | 'media' | 'baixa'
  title: string
  message: string
  impact_note: string | null
}

export interface CategoryTrend {
  category: string
  current_spent: number
  previous_spent: number
  change_pct: number | null
}

export interface RecurringProduct {
  product_id: number
  product_name: string
  occurrences: number
  total_spent: number
  avg_unit_price: number
}

export interface SmartAnalysisReport {
  month_ref: string
  generated_at: string
  ai_narrative_mode: string
  has_sufficient_data: boolean
  financial_score: {
    score: number
    label: string
    has_sufficient_data: boolean
    criteria: ScoreCriterion[]
  }
  nutritional_score: number
  nutritional_label: string
  financial_summary: string
  nutritional_summary: string
  executive_summary: string
  key_issues: string[]
  positive_points: string[]
  improvement_suggestions: string[]
  category_trends: CategoryTrend[]
  recurring_products: RecurringProduct[]
  recommendations: RecommendationItem[]
  nutritional_disclaimer: string
}

export interface SavedAnalysisHistory {
  id: number
  month_ref: string
  financial_score: number
  nutritional_score: number
  financial_summary: string
  nutritional_summary: string
  created_at: string
}
