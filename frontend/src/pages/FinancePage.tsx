import { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts'
import { AlertTriangle, CheckCircle2, Wallet, Store, TrendingDown } from 'lucide-react'
import { api, formatBRL } from '../api/client'
import type { FinanceSummary } from '../types/api'

export function FinancePage() {
  const [summary, setSummary] = useState<FinanceSummary | null>(null)
  const [limitInput, setLimitInput] = useState('')
  const [alertInput, setAlertInput] = useState('80')
  const [savedMsg, setSavedMsg] = useState<string | null>(null)

  const load = async () => {
    const data = await api.getFinanceSummary()
    setSummary(data)
    setLimitInput(String(data.budget.limit_amount))
    setAlertInput(String(data.budget.alert_threshold_pct))
  }

  useEffect(() => {
    void load()
  }, [])

  const handleBudgetSave = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!summary) return
    await api.updateBudget({
      month_ref: summary.month_ref,
      limit_amount: Number(limitInput),
      alert_threshold_pct: Number(alertInput),
    })
    setSavedMsg('Orçamento mensal atualizado com sucesso!')
    await load()
  }

  if (!summary) {
    return <div className="h-48 bg-white rounded-2xl border border-slate-200 animate-pulse" />
  }

  const barPct = Math.min(100, summary.budget.used_pct)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Controle Financeiro</h1>
        <p className="text-sm text-slate-600 mt-1">
          Acompanhe gastos diários, semanais e mensais, orçamento planejado vs. realizado e variação de preços.
        </p>
      </div>

      {/* Cards de Período */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-slate-200">
          <p className="text-xs font-semibold uppercase text-slate-500">Gasto Hoje</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{formatBRL(summary.day_total)}</p>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200">
          <p className="text-xs font-semibold uppercase text-slate-500">Gasto na Semana</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{formatBRL(summary.week_total)}</p>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200">
          <p className="text-xs font-semibold uppercase text-slate-500">Gasto no Mês ({summary.month_ref})</p>
          <p className="text-2xl font-bold text-blue-600 mt-1">{formatBRL(summary.month_total)}</p>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200">
          <p className="text-xs font-semibold uppercase text-slate-500">Mês Anterior</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{formatBRL(summary.previous_month_total)}</p>
        </div>
      </div>

      {/* Orçamento Planejado vs Realizado */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Wallet className="w-5 h-5 text-blue-600" />
            <h2 className="text-base font-bold text-slate-900">Orçamento Mensal ({summary.month_ref})</h2>
          </div>
          <span
            className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1 rounded-full ${
              summary.budget.status === 'excedido'
                ? 'bg-rose-50 text-rose-700'
                : summary.budget.status === 'alerta'
                  ? 'bg-amber-50 text-amber-700'
                  : 'bg-emerald-50 text-emerald-700'
            }`}
          >
            {summary.budget.status === 'ok' ? (
              <CheckCircle2 className="w-3.5 h-3.5" />
            ) : (
              <AlertTriangle className="w-3.5 h-3.5" />
            )}
            {summary.budget.alert_message}
          </span>
        </div>

        <div className="w-full h-3.5 bg-slate-100 rounded-full overflow-hidden">
          <div
            className={`h-full transition-all ${
              summary.budget.status === 'excedido'
                ? 'bg-rose-600'
                : summary.budget.status === 'alerta'
                  ? 'bg-amber-500'
                  : 'bg-blue-600'
            }`}
            style={{ width: `${barPct}%` }}
          />
        </div>

        <form onSubmit={handleBudgetSave} className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end pt-2">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Limite Mensal (R$)</label>
            <input
              type="number"
              step="0.01"
              min="1"
              value={limitInput}
              onChange={(e) => setLimitInput(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Alertar a partir de (%)</label>
            <input
              type="number"
              min="10"
              max="100"
              step="1"
              value={alertInput}
              onChange={(e) => setAlertInput(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              required
            />
          </div>
          <button
            type="submit"
            className="bg-blue-600 hover:bg-blue-700 text-white px-5 py-2 rounded-xl text-sm font-semibold"
          >
            Atualizar Orçamento
          </button>
        </form>
        {savedMsg && <p className="text-xs font-medium text-emerald-700">{savedMsg}</p>}
      </div>

      {/* Gráficos */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-900 mb-4">Planejado vs. Realizado por Mês</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.monthly_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month_ref" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip formatter={(v) => formatBRL(Number(v))} />
                <Legend />
                <Bar dataKey="budget_limit" name="Orçamento" fill="#CBD5E1" radius={[6, 6, 0, 0]} />
                <Bar dataKey="total_spent" name="Gasto" fill="#2563EB" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-900 mb-4">Categorias que Mais Consomem Dinheiro</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.category_breakdown} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" tick={{ fontSize: 12 }} />
                <YAxis type="category" dataKey="category" width={110} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => formatBRL(Number(v))} />
                <Bar dataKey="total_spent" name="Total Gasto" fill="#2563EB" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Rankings e Comparação de Preços */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-900 mb-3">Produtos Mais Comprados</h2>
          {summary.top_products_by_quantity.length === 0 ? (
            <p className="text-sm text-slate-500">Sem produtos registrados.</p>
          ) : (
            <div className="divide-y divide-slate-100 text-sm">
              {summary.top_products_by_quantity.slice(0, 6).map((p) => (
                <div key={p.product_id} className="py-2.5 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-medium text-slate-900">{p.product_name}</p>
                    <p className="text-xs text-slate-500">
                      {p.purchase_count} compra(s) · Qtd total: {p.total_quantity}
                    </p>
                  </div>
                  <span className="font-bold text-slate-900">{formatBRL(p.total_spent)}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <div className="flex items-center gap-2 mb-3">
            <Store className="w-4 h-4 text-blue-600" />
            <h2 className="text-base font-bold text-slate-900">Estabelecimentos Mais Frequentados</h2>
          </div>
          {summary.top_establishments.length === 0 ? (
            <p className="text-sm text-slate-500">Sem estabelecimentos registrados.</p>
          ) : (
            <div className="divide-y divide-slate-100 text-sm">
              {summary.top_establishments.map((est) => (
                <div key={est.establishment_id} className="py-2.5 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-medium text-slate-900">{est.name}</p>
                    <p className="text-xs text-slate-500">{est.visit_count} visita(s)</p>
                  </div>
                  <span className="font-bold text-slate-900">{formatBRL(est.total_spent)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Comparação de Preços */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6">
        <div className="flex items-center gap-2 mb-3">
          <TrendingDown className="w-4 h-4 text-emerald-600" />
          <h2 className="text-base font-bold text-slate-900">Comparação de Preços Entre Compras</h2>
        </div>
        {summary.price_comparisons.length === 0 ? (
          <p className="text-sm text-slate-500">
            Registre o mesmo produto em ao menos duas compras para comparar preços mínimo, máximo e variação.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-500 bg-slate-50">
                <tr>
                  <th className="px-3 py-2">Produto</th>
                  <th className="px-3 py-2">Menor Preço</th>
                  <th className="px-3 py-2">Maior Preço</th>
                  <th className="px-3 py-2">Último Pago</th>
                  <th className="px-3 py-2">Variação</th>
                  <th className="px-3 py-2">Mais Barato Em</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {summary.price_comparisons.map((cmp) => (
                  <tr key={cmp.product_id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{cmp.product_name}</td>
                    <td className="px-3 py-2 text-emerald-700 font-semibold">{formatBRL(cmp.min_price)}</td>
                    <td className="px-3 py-2 text-rose-700">{formatBRL(cmp.max_price)}</td>
                    <td className="px-3 py-2 font-semibold">{formatBRL(cmp.latest_price)}</td>
                    <td className="px-3 py-2">{cmp.variation_pct}%</td>
                    <td className="px-3 py-2 text-slate-600">{cmp.cheapest_establishment}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
