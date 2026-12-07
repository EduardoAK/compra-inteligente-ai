import { useEffect, useState } from 'react'
import { ChevronDown, ChevronUp, Trash2, Search } from 'lucide-react'
import { api, formatBRL, formatDateBR } from '../api/client'
import { SourceBadge, ConfidenceBadge } from '../components/SourceBadge'
import type { Invoice } from '../types/api'

export function HistoryPage() {
  const [invoices, setInvoices] = useState<Invoice[]>([])
  const [search, setSearch] = useState('')
  const [sourceFilter, setSourceFilter] = useState('ALL')
  const [expandedId, setExpandedId] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      setInvoices(await api.listInvoices())
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const handleDelete = async (id: number) => {
    await api.deleteInvoice(id)
    setInvoices((prev) => prev.filter((inv) => inv.id !== id))
  }

  const filtered = invoices.filter((inv) => {
    const matchesSearch =
      !search.trim() ||
      inv.establishment.name.toLowerCase().includes(search.toLowerCase()) ||
      inv.items.some((i) => i.raw_description.toLowerCase().includes(search.toLowerCase()))
    const matchesSource = sourceFilter === 'ALL' || inv.data_source === sourceFilter
    return matchesSearch && matchesSource
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Histórico de Compras</h1>
        <p className="text-sm text-slate-600 mt-1">
          Consulte todas as notas fiscais registradas, origem dos dados e detalhamento dos produtos.
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar por estabelecimento ou produto..."
            className="w-full pl-9 pr-4 py-2 rounded-xl border border-slate-300 text-sm"
          />
        </div>
        <select
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
          className="px-3.5 py-2 rounded-xl border border-slate-300 text-sm bg-white"
        >
          <option value="ALL">Todas as origens</option>
          <option value="SEFAZ_REAL">SEFAZ Real</option>
          <option value="XML_IMPORTADO">XML Importado</option>
          <option value="MANUAL">Manual</option>
          <option value="DEMO_SIMULADA">Simulada (Demo)</option>
        </select>
      </div>

      {loading ? (
        <div className="h-40 bg-white rounded-2xl border border-slate-200 animate-pulse" />
      ) : filtered.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-slate-500 text-sm">
          Nenhuma nota fiscal encontrada para os filtros aplicados.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((inv) => {
            const isOpen = expandedId === inv.id
            return (
              <div key={inv.id} className="bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-xs">
                <div className="p-5 flex flex-wrap items-center justify-between gap-4">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <h2 className="font-bold text-slate-900">{inv.establishment.name}</h2>
                      <SourceBadge source={inv.data_source} />
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      {formatDateBR(inv.purchased_at)} · CNPJ: {inv.establishment.cnpj || 'Não informado'} ·{' '}
                      {inv.items_count} item(ns)
                    </p>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className="text-lg font-bold text-slate-900">{formatBRL(inv.total_amount)}</span>
                    <button
                      type="button"
                      onClick={() => setExpandedId(isOpen ? null : inv.id)}
                      className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1"
                    >
                      Itens {isOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDelete(inv.id)}
                      className="p-2 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                      aria-label="Excluir nota"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {isOpen && (
                  <div className="border-t border-slate-100 bg-slate-50/70 p-4 overflow-x-auto">
                    {inv.notes && <p className="text-xs text-slate-500 mb-3">{inv.notes}</p>}
                    <table className="w-full text-xs text-left">
                      <thead className="uppercase text-slate-500">
                        <tr>
                          <th className="py-1.5 px-2">Produto</th>
                          <th className="py-1.5 px-2">Qtd</th>
                          <th className="py-1.5 px-2">Vl. Unit.</th>
                          <th className="py-1.5 px-2">Total</th>
                          <th className="py-1.5 px-2">Financeiro</th>
                          <th className="py-1.5 px-2">Nutricional</th>
                          <th className="py-1.5 px-2">Confiança</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200">
                        {inv.items.map((item) => (
                          <tr key={item.id}>
                            <td className="py-2 px-2 font-medium text-slate-800">{item.raw_description}</td>
                            <td className="py-2 px-2">{item.quantity} {item.unit}</td>
                            <td className="py-2 px-2">{formatBRL(item.unit_price)}</td>
                            <td className="py-2 px-2 font-semibold">{formatBRL(item.total_price)}</td>
                            <td className="py-2 px-2">{item.financial_category}</td>
                            <td className="py-2 px-2">{item.nutritional_category}</td>
                            <td className="py-2 px-2">
                              <ConfidenceBadge confidence={item.classification_confidence} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
