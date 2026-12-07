import '@testing-library/jest-dom/vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'

// Mock ResizeObserver exigido pelo ResponsiveContainer do Recharts em jsdom
class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}
;(globalThis as unknown as { ResizeObserver: typeof ResizeObserverMock }).ResizeObserver = ResizeObserverMock

const mockFinanceSummary = {
  month_ref: '2026-12',
  day_total: 89.21,
  week_total: 150.0,
  month_total: 320.5,
  previous_month_total: 250.0,
  month_change_pct: 28.2,
  total_all_time: 570.5,
  invoice_count_month: 2,
  invoice_count_total: 3,
  average_ticket: 160.25,
  budget: {
    month_ref: '2026-12',
    limit_amount: 1800,
    spent_amount: 320.5,
    remaining_amount: 1479.5,
    used_pct: 17.8,
    alert_threshold_pct: 80,
    status: 'ok',
    alert_message: 'Orçamento sob controle',
  },
  category_breakdown: [
    { category: 'Hortifruti', total_spent: 120, percentage: 37.4, items_count: 4, color_hex: '#16A34A' },
    { category: 'Bebidas', total_spent: 80, percentage: 25.0, items_count: 2, color_hex: '#0EA5E9' },
  ],
  monthly_series: [
    { month_ref: '2026-11', total_spent: 250, invoice_count: 1, budget_limit: 1800 },
    { month_ref: '2026-12', total_spent: 320.5, invoice_count: 2, budget_limit: 1800 },
  ],
  top_products_by_quantity: [],
  top_products_by_spend: [],
  top_establishments: [],
  price_comparisons: [],
}

const mockSmartReport = {
  month_ref: '2026-12',
  generated_at: '2026-12-06T22:00:00Z',
  ai_narrative_mode: 'local_deterministico',
  has_sufficient_data: true,
  financial_score: { score: 82, label: 'Saudável', has_sufficient_data: true, criteria: [] },
  nutritional_score: 76,
  nutritional_label: 'Equilibrada',
  financial_summary: 'Resumo financeiro real.',
  nutritional_summary: 'Resumo nutricional real.',
  executive_summary: 'Resumo executivo.',
  key_issues: [],
  positive_points: ['Orçamento sob controle'],
  improvement_suggestions: [],
  category_trends: [],
  recurring_products: [],
  recommendations: [
    {
      domain: 'nutritional',
      priority: 'media',
      title: 'Ampliar frutas da estação',
      message: 'Inclua mais frutas na lista.',
      impact_note: 'Mais variedade',
    },
  ],
  nutritional_disclaimer: 'Não constitui diagnóstico médico.',
}

const mockInvoices = [
  {
    id: 1,
    access_key: null,
    qr_code_url: null,
    purchased_at: '2026-12-06T12:00:00-03:00',
    total_amount: 89.21,
    items_count: 5,
    data_source: 'XML_IMPORTADO',
    notes: null,
    created_at: '2026-12-06T12:00:00-03:00',
    establishment: { id: 1, cnpj: '00.000.000/0001-91', name: 'SUPERMERCADO MODELO', state_uf: 'RS', city: null },
    items: [],
  },
]

describe('Compra Inteligente AI - Frontend', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input)
        if (url.includes('/finance/summary')) {
          return new Response(JSON.stringify(mockFinanceSummary), { status: 200 })
        }
        if (url.includes('/analytics/smart-report')) {
          return new Response(JSON.stringify(mockSmartReport), { status: 200 })
        }
        if (url.includes('/invoices')) {
          return new Response(JSON.stringify(mockInvoices), { status: 200 })
        }
        return new Response(JSON.stringify({}), { status: 200 })
      })
    )
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('renderiza o Dashboard com KPIs, scores, botão ESCANEAR NOTA FISCAL e recomendações', async () => {
    render(<App />)

    await waitFor(() => {
      expect(screen.getByText('Dashboard Inteligente')).toBeInTheDocument()
    })

    const scanLinks = screen.getAllByText('ESCANEAR NOTA FISCAL')
    expect(scanLinks.length).toBeGreaterThanOrEqual(1)

    expect(screen.getByText('Saúde Financeira')).toBeInTheDocument()
    expect(screen.getByText('82')).toBeInTheDocument()
    expect(screen.getByText('Qualidade Nutricional')).toBeInTheDocument()
    expect(screen.getByText('76')).toBeInTheDocument()
    expect(screen.getByText('SUPERMERCADO MODELO')).toBeInTheDocument()
    expect(screen.getByText('XML Importado')).toBeInTheDocument()
    expect(screen.getByText('Ampliar frutas da estação')).toBeInTheDocument()
  })
})
