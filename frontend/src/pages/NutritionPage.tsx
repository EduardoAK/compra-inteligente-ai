import { useEffect, useState } from 'react'
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Cell } from 'recharts'
import { ShieldAlert, CheckCircle2, AlertTriangle, ArrowLeftRight } from 'lucide-react'
import { api } from '../api/client'
import { ScoreRing } from '../components/ScoreRing'
import type { NutritionSummary } from '../types/api'

export function NutritionPage() {
  const [data, setData] = useState<NutritionSummary | null>(null)

  useEffect(() => {
    void api.getNutritionSummary().then(setData)
  }, [])

  if (!data) {
    return <div className="h-48 bg-white rounded-2xl border border-slate-200 animate-pulse" />
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Análise Nutricional das Compras</h1>
        <p className="text-sm text-slate-600 mt-1">
          Avaliação da composição da cesta alimentar por categorias e sugestões de equilíbrio.
        </p>
      </div>

      {/* Aviso não clínico obrigatório */}
      <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 flex items-start gap-3 text-blue-950">
        <ShieldAlert className="w-5 h-5 text-blue-700 shrink-0 mt-0.5" />
        <p className="text-xs leading-relaxed">{data.disclaimer}</p>
      </div>

      {/* Score + Métricas principais */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6 flex flex-col justify-between">
          <ScoreRing
            score={data.quality_score}
            label={data.quality_label}
            title="Qualidade Nutricional"
            accent="green"
          />
          <p className="text-xs text-slate-500 mt-4">
            Analisados {data.food_items_analyzed} item(ns) alimentício(s) ({data.non_food_items_excluded} item(ns) de higiene/limpeza excluídos da base).
          </p>
        </div>

        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 grid grid-cols-2 sm:grid-cols-4 gap-4 items-center">
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">In Natura / Proteínas</p>
            <p className="text-2xl font-bold text-emerald-600 mt-1">{data.fresh_and_protein_share_pct}%</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Ultraprocessados</p>
            <p className="text-2xl font-bold text-rose-600 mt-1">{data.ultraprocessed_share_pct}%</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Açúcar / Bebidas</p>
            <p className="text-2xl font-bold text-amber-600 mt-1">{data.sugary_drinks_and_sweets_share_pct}%</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase text-slate-500">Variedade Hortifruti</p>
            <p className="text-2xl font-bold text-slate-900 mt-1">{data.fresh_produce_variety_count} itens</p>
          </div>
        </div>
      </div>

      {/* Critérios Transparentes */}
      {data.score_criteria.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-900 mb-4">Critérios da Pontuação (0 a 100)</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.score_criteria.map((c) => (
              <div key={c.name} className="p-4 rounded-xl bg-slate-50 border border-slate-200">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-bold text-slate-900">{c.name}</span>
                  <span className="text-xs font-bold text-blue-700">
                    {c.points} / {c.max_points} pts
                  </span>
                </div>
                <p className="text-xs text-slate-600 mt-1">{c.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Gráfico por Grupo + Destaques/Alertas */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-900 mb-4">Distribuição por Grupo Nutricional</h2>
          {data.group_breakdown.length === 0 ? (
            <p className="text-sm text-slate-500">Sem alimentos suficientes registrados.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.group_breakdown} layout="vertical" margin={{ left: 25 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" tick={{ fontSize: 12 }} />
                  <YAxis type="category" dataKey="category" width={140} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="items_count" name="Qtd de Ocorrências" radius={[0, 6, 6, 0]}>
                    {data.group_breakdown.map((g) => (
                      <Cell key={g.category} fill={g.color_hex} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <h2 className="text-base font-bold text-slate-900">Pontos Positivos e Alertas</h2>
          <div className="space-y-2">
            {data.highlights.map((h) => (
              <div key={h} className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{h}</span>
              </div>
            ))}
            {data.alerts.map((a) => (
              <div key={a} className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{a}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Substituições Equilibradas */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6">
        <div className="flex items-center gap-2 mb-4">
          <ArrowLeftRight className="w-4 h-4 text-emerald-600" />
          <h2 className="text-base font-bold text-slate-900">Sugestões de Substituições Mais Equilibradas</h2>
        </div>
        {data.substitutions.length === 0 ? (
          <p className="text-sm text-slate-500">
            Nenhuma substituição prioritária detectada nos itens registrados até o momento.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.substitutions.map((s, idx) => (
              <div key={`${s.purchased_item}-${idx}`} className="p-4 rounded-xl border border-slate-200 bg-slate-50">
                <p className="text-xs font-semibold text-rose-700 uppercase">{s.nutritional_category}</p>
                <p className="text-sm font-bold text-slate-900 mt-0.5">Item comprado: {s.purchased_item}</p>
                <p className="text-sm font-semibold text-emerald-700 mt-1.5">Alternativa: {s.suggested_swap}</p>
                <p className="text-xs text-slate-600 mt-1">{s.reason}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
