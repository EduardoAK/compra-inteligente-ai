import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  QrCode,
  TrendingUp,
  ReceiptText,
  Wallet,
  Sparkles,
  AlertTriangle,
  ArrowRight,
  ShoppingCart,
} from 'lucide-react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from 'recharts'
import { api, formatBRL, formatDateBR } from '../api/client'
import { ScoreRing } from '../components/ScoreRing'
import { SourceBadge } from '../components/SourceBadge'
import type { FinanceSummary, Invoice, SmartAnalysisReport } from '../types/api'

export function DashboardPage() {
  const [finance, setFinance] = useState<FinanceSummary | null>(null)
  const [report, setReport] = useState<SmartAnalysisReport | null>(null)
  const [invoices, setInvoices] = useState<Invoice[]>([])
  const [loading, setLoading] = useState(true)
  const [slowLoading, setSlowLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadData = async () => {
    setLoading(true)
    setSlowLoading(false)
    setError(null)
    const timer = window.setTimeout(() => setSlowLoading(true), 3000)
    try {
      const [fin, rep, invs] = await Promise.all([
        api.getFinanceSummary(),
        api.getSmartReport(),
        api.listInvoices(),
      ])
      setFinance(fin)
      setReport(rep)
      setInvoices(invs)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao carregar dashboard.')
    } finally {
      window.clearTimeout(timer)
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadData()
  }, [])

  if (loading) {
    return (
      <div className="space-y-6">
        {slowLoading && (
          <div className="bg-blue-50 border border-blue-200 text-blue-900 rounded-2xl p-4 text-sm">
            <p className="font-semibold">Conectando ao servidor em nuvem...</p>
            <p className="text-xs text-blue-700 mt-0.5">
              Se o servidor estava em repouso por inatividade, a primeira resposta pode levar até 50 segundos. Aguarde um instante.
            </p>
          </div>
        )}
        <div className="space-y-6 animate-pulse">
          <div className="h-24 bg-white rounded-2xl border border-slate-200" />
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-28 bg-white rounded-2xl border border-slate-200" />
            ))}
          </div>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 rounded-2xl p-6 text-rose-800">
        <p className="font-semibold">Não foi possível conectar à API do Compra Inteligente AI</p>
        <p className="text-sm mt-1">{error}</p>
        <button
          type="button"
          onClick={() => void loadData()}
          className="mt-4 px-4 py-2 bg-rose-600 text-white rounded-xl text-sm font-medium"
        >
          Tentar novamente
        </button>
      </div>
    )
  }

  const budgetAvailable = finance ? finance.budget.remaining_amount : 0
  const budgetStatus = finance?.budget.status || 'ok'

  return (
    <div className="space-y-6">
      {/* Banner Principal + Botão de Destaque */}
      <div className="bg-gradient-to-r from-blue-600 to-blue-700 rounded-2xl p-6 text-white shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard Inteligente</h1>
          <p className="text-blue-100 text-sm mt-1">
            Acompanhe seus gastos de supermercado, qualidade nutricional e recomendações em tempo real.
          </p>
        </div>
        <Link
          to="/escanear?autoCamera=1"
          className="inline-flex items-center justify-center gap-2.5 bg-white text-blue-700 hover:bg-blue-50 font-bold text-sm px-6 py-3.5 rounded-xl shadow-sm transition-colors shrink-0"
        >
          <QrCode className="w-5 h-5" />
          ESCANEAR NOTA FISCAL
        </Link>
      </div>

      {/* Alerta de Orçamento se necessário */}
      {finance && budgetStatus !== 'ok' && (
        <div
          className={`rounded-2xl p-4 border flex items-start gap-3 ${
            budgetStatus === 'excedido'
              ? 'bg-rose-50 border-rose-200 text-rose-900'
              : 'bg-amber-50 border-amber-200 text-amber-900'
          }`}
        >
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          <div className="text-sm">
            <p className="font-semibold">Alerta de Orçamento Mensal</p>
            <p>{finance.budget.alert_message}</p>
          </div>
        </div>
      )}

      {/* KPIs Principais */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-500 text-xs font-semibold uppercase">
            <span>Total Gasto no Mês</span>
            <Wallet className="w-4 h-4 text-blue-600" />
          </div>
          <p className="text-2xl font-bold text-slate-900 mt-2">{formatBRL(finance?.month_total || 0)}</p>
          <p className="text-xs text-slate-500 mt-1">
            {finance?.month_change_pct !== null && finance?.month_change_pct !== undefined
              ? `${finance.month_change_pct > 0 ? '+' : ''}${finance.month_change_pct}% vs. mês anterior`
              : 'Primeiro mês registrado'}
          </p>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-500 text-xs font-semibold uppercase">
            <span>Notas Registradas</span>
            <ReceiptText className="w-4 h-4 text-blue-600" />
          </div>
          <p className="text-2xl font-bold text-slate-900 mt-2">{finance?.invoice_count_total || 0}</p>
          <p className="text-xs text-slate-500 mt-1">
            {finance?.invoice_count_month || 0} compra(s) no mês atual
          </p>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-500 text-xs font-semibold uppercase">
            <span>Média por Compra</span>
            <TrendingUp className="w-4 h-4 text-blue-600" />
          </div>
          <p className="text-2xl font-bold text-slate-900 mt-2">{formatBRL(finance?.average_ticket || 0)}</p>
          <p className="text-xs text-slate-500 mt-1">Ticket médio das notas</p>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-500 text-xs font-semibold uppercase">
            <span>Orçamento Disponível</span>
            <ShoppingCart className="w-4 h-4 text-blue-600" />
          </div>
          <p
            className={`text-2xl font-bold mt-2 ${
              budgetAvailable < 0 ? 'text-rose-600' : 'text-emerald-600'
            }`}
          >
            {formatBRL(budgetAvailable)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Limite: {formatBRL(finance?.budget.limit_amount || 0)} ({finance?.budget.used_pct || 0}% usado)
          </p>
        </div>
      </div>

      {/* Indicadores de Saúde Financeira e Qualidade Nutricional */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs flex items-center justify-between">
          <ScoreRing
            score={report?.financial_score.score || 0}
            label={report?.financial_score.label || 'Sem dados'}
            title="Saúde Financeira"
            accent="blue"
          />
          <Link
            to="/financeiro"
            className="text-xs font-semibold text-blue-600 hover:text-blue-700 inline-flex items-center gap-1"
          >
            Detalhes <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs flex items-center justify-between">
          <ScoreRing
            score={report?.nutritional_score || 0}
            label={report?.nutritional_label || 'Sem dados'}
            title="Qualidade Nutricional"
            accent="green"
          />
          <Link
            to="/nutricional"
            className="text-xs font-semibold text-emerald-600 hover:text-emerald-700 inline-flex items-center gap-1"
          >
            Detalhes <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>

      {/* Gráficos Recharts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs">
          <h2 className="text-base font-bold text-slate-900">Evolução dos Gastos vs. Orçamento</h2>
          <p className="text-xs text-slate-500 mb-4">Comparativo mensal em Reais (R$)</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={finance?.monthly_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month_ref" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip formatter={(v) => formatBRL(Number(v))} />
                <Area
                  type="monotone"
                  dataKey="budget_limit"
                  name="Orçamento"
                  stroke="#94A3B8"
                  fill="#F1F5F9"
                  strokeDasharray="4 4"
                />
                <Area
                  type="monotone"
                  dataKey="total_spent"
                  name="Gasto Realizado"
                  stroke="#2563EB"
                  fill="#DBEAFE"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs">
          <h2 className="text-base font-bold text-slate-900">Distribuição por Categoria</h2>
          <p className="text-xs text-slate-500 mb-4">Participação financeira das categorias</p>
          {finance && finance.category_breakdown.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={finance.category_breakdown}
                      dataKey="total_spent"
                      nameKey="category"
                      innerRadius={45}
                      outerRadius={80}
                      paddingAngle={2}
                    >
                      {finance.category_breakdown.map((entry) => (
                        <Cell key={entry.category} fill={entry.color_hex} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(v) => formatBRL(Number(v))} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                {finance.category_breakdown.map((cat) => (
                  <div key={cat.category} className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className="w-2.5 h-2.5 rounded-full shrink-0"
                        style={{ backgroundColor: cat.color_hex }}
                      />
                      <span className="truncate text-slate-700 font-medium">{cat.category}</span>
                    </div>
                    <span className="text-slate-900 font-semibold shrink-0 ml-2">
                      {formatBRL(cat.total_spent)} ({cat.percentage}%)
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="h-56 flex flex-col items-center justify-center text-center text-slate-500 text-sm">
              <p>Nenhuma categoria registrada ainda.</p>
              <Link to="/escanear" className="text-blue-600 font-semibold mt-2">
                Registrar primeira nota fiscal
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Últimas Compras & Recomendações da IA */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-slate-900">Últimas Compras Registradas</h2>
            <Link to="/historico" className="text-xs font-semibold text-blue-600 hover:underline">
              Ver todas
            </Link>
          </div>
          {invoices.length === 0 ? (
            <p className="text-sm text-slate-500">Nenhuma nota fiscal cadastrada até o momento.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {invoices.slice(0, 5).map((inv) => (
                <div key={inv.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900 truncate">{inv.establishment.name}</p>
                    <div className="flex items-center gap-2 mt-1 flex-wrap">
                      <span className="text-xs text-slate-500">{formatDateBR(inv.purchased_at)}</span>
                      <span className="text-xs text-slate-400">· {inv.items_count} itens</span>
                      <SourceBadge source={inv.data_source} />
                    </div>
                  </div>
                  <span className="text-sm font-bold text-slate-900 shrink-0">
                    {formatBRL(inv.total_amount)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-blue-600" />
              <h2 className="text-base font-bold text-slate-900">Recomendações da IA</h2>
            </div>
            <Link to="/analise-ia" className="text-xs font-semibold text-blue-600 hover:underline">
              Relatório completo
            </Link>
          </div>
          {!report || report.recommendations.length === 0 ? (
            <p className="text-sm text-slate-500">
              Importe notas fiscais para receber recomendações personalizadas de economia e equilíbrio nutricional.
            </p>
          ) : (
            <div className="space-y-3">
              {report.recommendations.slice(0, 4).map((rec, idx) => (
                <div
                  key={`${rec.title}-${idx}`}
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-200"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-slate-900">{rec.title}</span>
                    <span
                      className={`text-[11px] font-semibold px-2 py-0.5 rounded-full uppercase ${
                        rec.domain === 'financial'
                          ? 'bg-blue-100 text-blue-700'
                          : 'bg-emerald-100 text-emerald-700'
                      }`}
                    >
                      {rec.domain === 'financial' ? 'Financeiro' : 'Nutrição'}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 mt-1">{rec.message}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
