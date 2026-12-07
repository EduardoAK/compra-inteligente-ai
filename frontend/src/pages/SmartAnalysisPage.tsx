import { useEffect, useState } from 'react'
import { Sparkles, Save, AlertTriangle, CheckCircle2, TrendingUp, Repeat } from 'lucide-react'
import { api, formatBRL, formatDateBR } from '../api/client'
import { ScoreRing } from '../components/ScoreRing'
import type { SavedAnalysisHistory, SmartAnalysisReport } from '../types/api'

export function SmartAnalysisPage() {
  const [report, setReport] = useState<SmartAnalysisReport | null>(null)
  const [history, setHistory] = useState<SavedAnalysisHistory[]>([])
  const [saving, setSaving] = useState(false)
  const [savedBanner, setSavedBanner] = useState<string | null>(null)

  const load = async () => {
    const [rep, hist] = await Promise.all([api.getSmartReport(), api.listAnalysisHistory()])
    setReport(rep)
    setHistory(hist)
  }

  useEffect(() => {
    void load()
  }, [])

  const handleSaveSnapshot = async () => {
    setSaving(true)
    setSavedBanner(null)
    try {
      const saved = await api.saveSmartReport()
      setReport(saved)
      setHistory(await api.listAnalysisHistory())
      setSavedBanner('Snapshot da Análise Inteligente salvo no banco de dados!')
    } finally {
      setSaving(false)
    }
  }

  if (!report) {
    return <div className="h-60 bg-white rounded-2xl border border-slate-200 animate-pulse" />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-blue-600" />
            <h1 className="text-2xl font-bold text-slate-900">Análise Inteligente</h1>
          </div>
          <p className="text-sm text-slate-600 mt-1">
            Síntese automática calculada a partir das suas notas fiscais reais ({report.month_ref}) · Modo:{' '}
            <span className="font-semibold">
              {report.ai_narrative_mode === 'llm_enriquecido' ? 'IA Generativa + Motor Local' : 'Motor Local Determinístico'}
            </span>
          </p>
        </div>

        <button
          type="button"
          disabled={saving || !report.has_sufficient_data}
          onClick={() => void handleSaveSnapshot()}
          className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-4 py-2.5 rounded-xl text-sm font-semibold"
        >
          <Save className="w-4 h-4" />
          {saving ? 'Salvando...' : 'Salvar Relatório no Histórico'}
        </button>
      </div>

      {savedBanner && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl p-3 text-sm font-medium">
          {savedBanner}
        </div>
      )}

      {/* Síntese Executiva */}
      <div className="bg-gradient-to-br from-slate-900 to-blue-950 text-white rounded-2xl p-6 space-y-3">
        <p className="text-xs font-semibold uppercase tracking-wider text-blue-300">Resumo Geral da IA</p>
        <p className="text-sm leading-relaxed text-slate-100">{report.executive_summary}</p>
      </div>

      {/* Scores */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <ScoreRing
            score={report.financial_score.score}
            label={report.financial_score.label}
            title="Pontuação Financeira"
            accent="blue"
          />
          <p className="text-sm text-slate-700">{report.financial_summary}</p>
          <div className="space-y-2">
            {report.financial_score.criteria.map((c) => (
              <div key={c.name} className="text-xs p-2.5 rounded-lg bg-slate-50 border border-slate-100 flex justify-between gap-2">
                <div>
                  <span className="font-semibold text-slate-800">{c.name}: </span>
                  <span className="text-slate-600">{c.description}</span>
                </div>
                <span className="font-bold text-blue-700 shrink-0">
                  {c.points}/{c.max_points}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <ScoreRing
            score={report.nutritional_score}
            label={report.nutritional_label}
            title="Pontuação Nutricional"
            accent="green"
          />
          <p className="text-sm text-slate-700">{report.nutritional_summary}</p>
          <p className="text-xs text-slate-500 bg-slate-50 p-3 rounded-xl border border-slate-200">
            {report.nutritional_disclaimer}
          </p>
        </div>
      </div>

      {/* Problemas vs Pontos Positivos */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600" />
            Principais Problemas Identificados
          </h2>
          {report.key_issues.length === 0 ? (
            <p className="text-sm text-slate-500">Nenhum ponto crítico detectado até o momento.</p>
          ) : (
            <ul className="space-y-2 text-sm text-slate-700">
              {report.key_issues.map((issue) => (
                <li key={issue} className="p-3 rounded-xl bg-rose-50 border border-rose-100 text-rose-900 text-xs">
                  {issue}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            Pontos Positivos das Compras
          </h2>
          {report.positive_points.length === 0 ? (
            <p className="text-sm text-slate-500">Continue registrando compras para identificar avanços.</p>
          ) : (
            <ul className="space-y-2 text-sm text-slate-700">
              {report.positive_points.map((pt) => (
                <li key={pt} className="p-3 rounded-xl bg-emerald-50 border border-emerald-100 text-emerald-900 text-xs">
                  {pt}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Recomendações Personalizadas & Sugestões de Melhoria */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
        <h2 className="text-base font-bold text-slate-900">Recomendações Personalizadas</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {report.recommendations.map((rec, i) => (
            <div key={`${rec.title}-${i}`} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-sm text-slate-900">{rec.title}</span>
                <span
                  className={`text-[11px] font-semibold px-2 py-0.5 rounded-full uppercase ${
                    rec.priority === 'alta'
                      ? 'bg-rose-100 text-rose-700'
                      : rec.priority === 'media'
                        ? 'bg-amber-100 text-amber-700'
                        : 'bg-blue-100 text-blue-700'
                  }`}
                >
                  Prioridade {rec.priority}
                </span>
              </div>
              <p className="text-xs text-slate-700">{rec.message}</p>
              {rec.impact_note && <p className="text-[11px] font-semibold text-blue-700">{rec.impact_note}</p>}
            </div>
          ))}
        </div>

        {report.improvement_suggestions.length > 0 && (
          <div className="pt-2">
            <h3 className="text-sm font-bold text-slate-800 mb-2">Sugestões Práticas de Melhoria</h3>
            <ul className="list-disc list-inside text-xs text-slate-700 space-y-1">
              {report.improvement_suggestions.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Tendências por Categoria e Compras Recorrentes */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2 mb-3">
            <TrendingUp className="w-4 h-4 text-blue-600" />
            Comparação por Categoria (Mês Atual vs. Anterior)
          </h2>
          {report.category_trends.length === 0 ? (
            <p className="text-sm text-slate-500">Sem dados comparativos suficientes.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="px-3 py-2">Categoria</th>
                    <th className="px-3 py-2">Atual</th>
                    <th className="px-3 py-2">Anterior</th>
                    <th className="px-3 py-2">Variação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.category_trends.map((t) => (
                    <tr key={t.category}>
                      <td className="px-3 py-2 font-medium text-slate-800">{t.category}</td>
                      <td className="px-3 py-2">{formatBRL(t.current_spent)}</td>
                      <td className="px-3 py-2 text-slate-500">{formatBRL(t.previous_spent)}</td>
                      <td className="px-3 py-2 font-semibold">
                        {t.change_pct !== null ? `${t.change_pct > 0 ? '+' : ''}${t.change_pct}%` : 'Novo'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2 mb-3">
            <Repeat className="w-4 h-4 text-blue-600" />
            Compras Recorrentes Identificadas
          </h2>
          {report.recurring_products.length === 0 ? (
            <p className="text-sm text-slate-500">
              Produtos comprados em 2 ou mais notas aparecerão aqui automaticamente.
            </p>
          ) : (
            <div className="divide-y divide-slate-100 text-xs">
              {report.recurring_products.map((rp) => (
                <div key={rp.product_id} className="py-2.5 flex items-center justify-between">
                  <div>
                    <p className="font-semibold text-slate-900">{rp.product_name}</p>
                    <p className="text-slate-500">
                      {rp.occurrences} ocorrências · Preço médio: {formatBRL(rp.avg_unit_price)}
                    </p>
                  </div>
                  <span className="font-bold text-slate-900">{formatBRL(rp.total_spent)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Snapshots Salvos */}
      {history.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-900 mb-3">Histórico de Análises Salvas</h2>
          <div className="divide-y divide-slate-100 text-xs">
            {history.map((h) => (
              <div key={h.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-slate-800">
                  Mês {h.month_ref} · Salvo em {formatDateBR(h.created_at)}
                </span>
                <div className="flex gap-3">
                  <span className="text-blue-700 font-bold">Financeiro: {h.financial_score}/100</span>
                  <span className="text-emerald-700 font-bold">Nutricional: {h.nutritional_score}/100</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
