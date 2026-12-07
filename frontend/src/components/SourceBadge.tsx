import type { DataSourceType } from '../types/api'

const SOURCE_CONFIG: Record<DataSourceType, { label: string; classes: string }> = {
  SEFAZ_REAL: { label: 'SEFAZ Real', classes: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  XML_IMPORTADO: { label: 'XML Importado', classes: 'bg-blue-50 text-blue-700 border-blue-200' },
  MANUAL: { label: 'Manual', classes: 'bg-slate-100 text-slate-700 border-slate-200' },
  DEMO_SIMULADA: { label: 'Simulada (Demo)', classes: 'bg-amber-50 text-amber-700 border-amber-200' },
}

export function SourceBadge({ source }: { source: DataSourceType }) {
  const cfg = SOURCE_CONFIG[source] || SOURCE_CONFIG.MANUAL
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cfg.classes}`}>
      {cfg.label}
    </span>
  )
}

export function ConfidenceBadge({ confidence }: { confidence: string }) {
  const map: Record<string, string> = {
    alta: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    media: 'bg-blue-50 text-blue-700 border-blue-200',
    estimada: 'bg-amber-50 text-amber-700 border-amber-200',
    desconhecida: 'bg-rose-50 text-rose-700 border-rose-200',
  }
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border capitalize ${
        map[confidence] || map.estimada
      }`}
    >
      {confidence}
    </span>
  )
}
