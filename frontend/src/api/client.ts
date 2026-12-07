import type {
  CategoriesResponse,
  ClassifyPreview,
  FinanceSummary,
  Invoice,
  NutritionSummary,
  ProductItem,
  QRCodeLookupResponse,
  SavedAnalysisHistory,
  SmartAnalysisReport,
  UserSettings,
} from '../types/api'

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options?.headers || {}),
    },
  })

  if (!response.ok) {
    let message = `Erro HTTP ${response.status}`
    try {
      const errData = await response.json()
      if (typeof errData?.detail === 'string') {
        message = errData.detail
      } else if (Array.isArray(errData?.detail)) {
        message = errData.detail.map((e: { msg?: string }) => e.msg || '').join(', ')
      }
    } catch {
      // mantém mensagem padrão
    }
    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

export const formatBRL = (value: number): string =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(value || 0)

export const formatDateBR = (iso: string): string =>
  new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(new Date(iso))

export const api = {
  getCategories: () => request<CategoriesResponse>('/categories'),
  getSettings: () => request<UserSettings>('/settings'),
  updateSettings: (body: {
    user_name: string
    default_monthly_budget: number
    alert_threshold_pct: number
  }) => request<UserSettings>('/settings', { method: 'PUT', body: JSON.stringify(body) }),

  listInvoices: () => request<Invoice[]>('/invoices'),
  deleteInvoice: (id: number) => request<void>(`/invoices/${id}`, { method: 'DELETE' }),
  inspectQrCode: (qrContent: string) =>
    request<QRCodeLookupResponse>('/invoices/from-qrcode', {
      method: 'POST',
      body: JSON.stringify({ qr_content: qrContent, save_if_success: true }),
    }),
  uploadXml: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Invoice>('/invoices/from-xml', { method: 'POST', body: form })
  },
  createManualInvoice: (body: {
    establishment_name: string
    cnpj?: string
    state_uf?: string
    purchased_at?: string
    notes?: string
    items: Array<{
      raw_description: string
      quantity: number
      unit: string
      unit_price: number
    }>
  }) => request<Invoice>('/invoices/manual', { method: 'POST', body: JSON.stringify(body) }),
  createDemoInvoice: (scenario: 'equilibrada' | 'ultraprocessados' | 'completa_mensal') =>
    request<Invoice>('/invoices/demo', {
      method: 'POST',
      body: JSON.stringify({ scenario }),
    }),

  listProducts: (params?: { q?: string; financial_category?: string; nutritional_category?: string }) => {
    const sp = new URLSearchParams()
    if (params?.q) sp.set('q', params.q)
    if (params?.financial_category) sp.set('financial_category', params.financial_category)
    if (params?.nutritional_category) sp.set('nutritional_category', params.nutritional_category)
    const qs = sp.toString()
    return request<ProductItem[]>(`/products${qs ? `?${qs}` : ''}`)
  },
  updateProductClassification: (
    productId: number,
    body: { financial_category: string; nutritional_category: string }
  ) =>
    request<ProductItem>(`/products/${productId}/classification`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  previewClassification: (description: string) =>
    request<ClassifyPreview>('/products/classify-preview', {
      method: 'POST',
      body: JSON.stringify({ description }),
    }),
  reclassifyAll: () => request<{ reclassified_products: number }>('/products/reclassify-all', { method: 'POST' }),

  getFinanceSummary: (monthRef?: string) =>
    request<FinanceSummary>(`/finance/summary${monthRef ? `?month_ref=${monthRef}` : ''}`),
  updateBudget: (body: { month_ref: string; limit_amount: number; alert_threshold_pct: number }) =>
    request('/finance/budget', { method: 'PUT', body: JSON.stringify(body) }),

  getNutritionSummary: (monthRef?: string) =>
    request<NutritionSummary>(`/nutrition/summary${monthRef ? `?month_ref=${monthRef}` : ''}`),

  getSmartReport: (monthRef?: string) =>
    request<SmartAnalysisReport>(`/analytics/smart-report${monthRef ? `?month_ref=${monthRef}` : ''}`),
  saveSmartReport: (monthRef?: string) =>
    request<SmartAnalysisReport>(`/analytics/smart-report/save${monthRef ? `?month_ref=${monthRef}` : ''}`, {
      method: 'POST',
    }),
  listAnalysisHistory: () => request<SavedAnalysisHistory[]>('/analytics/history'),
}
