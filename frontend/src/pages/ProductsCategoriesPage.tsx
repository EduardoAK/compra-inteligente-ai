import { useEffect, useState } from 'react'
import { Search, Sparkles, RefreshCw, Check, Pencil } from 'lucide-react'
import { api, formatBRL } from '../api/client'
import { ConfidenceBadge } from '../components/SourceBadge'
import type { CategoriesResponse, ClassifyPreview, ProductItem } from '../types/api'

export function ProductsCategoriesPage() {
  const [products, setProducts] = useState<ProductItem[]>([])
  const [categories, setCategories] = useState<CategoriesResponse | null>(null)
  const [search, setSearch] = useState('')
  const [finFilter, setFinFilter] = useState('')
  const [nutFilter, setNutFilter] = useState('')

  const [editingId, setEditingId] = useState<number | null>(null)
  const [editFin, setEditFin] = useState('')
  const [editNut, setEditNut] = useState('')

  const [testInput, setTestInput] = useState('')
  const [preview, setPreview] = useState<ClassifyPreview | null>(null)
  const [statusMsg, setStatusMsg] = useState<string | null>(null)

  const load = async () => {
    const [prods, cats] = await Promise.all([
      api.listProducts({
        q: search || undefined,
        financial_category: finFilter || undefined,
        nutritional_category: nutFilter || undefined,
      }),
      api.getCategories(),
    ])
    setProducts(prods)
    setCategories(cats)
  }

  useEffect(() => {
    void load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [finFilter, nutFilter])

  const handleSaveClassification = async (productId: number) => {
    const updated = await api.updateProductClassification(productId, {
      financial_category: editFin,
      nutritional_category: editNut,
    })
    setProducts((prev) => prev.map((p) => (p.id === productId ? updated : p)))
    setEditingId(null)
    setStatusMsg(`Classificação de "${updated.display_name}" salva e aprendida para próximas notas!`)
  }

  const handleReclassifyAll = async () => {
    const res = await api.reclassifyAll()
    await load()
    setStatusMsg(`${res.reclassified_products} produto(s) reavaliado(s) pelo motor de PLN.`)
  }

  const handleTestNlp = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!testInput.trim()) return
    setPreview(await api.previewClassification(testInput.trim()))
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Produtos e Categorias</h1>
          <p className="text-sm text-slate-600 mt-1">
            Revise a classificação gerada pela IA. Correções manuais são memorizadas automaticamente para futuras compras.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleReclassifyAll()}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-sm font-semibold text-slate-700"
        >
          <RefreshCw className="w-4 h-4" />
          Reclassificar Automáticos
        </button>
      </div>

      {statusMsg && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl p-3 text-sm font-medium">
          {statusMsg}
        </div>
      )}

      {/* Testador PLN ao vivo */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-3">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <Sparkles className="w-4 h-4 text-blue-600" />
          Testar Classificação Inteligente (PLN)
        </div>
        <form onSubmit={handleTestNlp} className="flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            value={testInput}
            onChange={(e) => setTestInput(e.target.value)}
            placeholder="Digite um nome abreviado de cupom (ex.: QJO MUSS FATIADO 200G)"
            className="flex-1 px-4 py-2 rounded-xl border border-slate-300 text-sm"
          />
          <button
            type="submit"
            className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
          >
            Analisar Nome
          </button>
        </form>
        {preview && (
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1.5">
            <p>
              <strong>Texto normalizado:</strong> {preview.expanded_text || '(sem tokens relevantes)'}
            </p>
            <p>
              <strong>Financeiro:</strong> {preview.financial_category} ·{' '}
              <strong>Nutricional:</strong> {preview.nutritional_category} ·{' '}
              <ConfidenceBadge confidence={preview.classification_confidence} />
            </p>
            <p className="text-slate-600">{preview.explanation}</p>
          </div>
        )}
      </div>

      {/* Filtros */}
      <div className="bg-white rounded-2xl border border-slate-200 p-4 grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="relative md:col-span-2 flex gap-2">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && void load()}
              placeholder="Buscar produto..."
              className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-300 text-sm"
            />
          </div>
          <button
            type="button"
            onClick={() => void load()}
            className="px-4 py-2 rounded-xl bg-slate-900 text-white text-sm font-medium"
          >
            Filtrar
          </button>
        </div>

        <select
          value={finFilter}
          onChange={(e) => setFinFilter(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-300 text-sm bg-white"
        >
          <option value="">Todas cat. financeiras</option>
          {categories?.financial.map((c) => (
            <option key={c.id} value={c.name}>{c.name}</option>
          ))}
        </select>

        <select
          value={nutFilter}
          onChange={(e) => setNutFilter(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-300 text-sm bg-white"
        >
          <option value="">Todas cat. nutricionais</option>
          {categories?.nutritional.map((c) => (
            <option key={c.id} value={c.name}>{c.name}</option>
          ))}
        </select>
      </div>

      {/* Tabela de Produtos */}
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-500 bg-slate-50 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Produto</th>
                <th className="px-4 py-3">Cat. Financeira</th>
                <th className="px-4 py-3">Cat. Nutricional</th>
                <th className="px-4 py-3">Confiança</th>
                <th className="px-4 py-3">Últ. Preço</th>
                <th className="px-4 py-3">Compras</th>
                <th className="px-4 py-3 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {products.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    Nenhum produto encontrado.
                  </td>
                </tr>
              ) : (
                products.map((prod) => {
                  const isEditing = editingId === prod.id
                  return (
                    <tr key={prod.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3 font-medium text-slate-900">
                        {prod.display_name}
                        {prod.user_corrected && (
                          <span className="ml-2 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-slate-200 text-slate-700">
                            Corrigido
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {isEditing ? (
                          <select
                            value={editFin}
                            onChange={(e) => setEditFin(e.target.value)}
                            className="px-2 py-1 rounded-lg border border-slate-300 text-xs bg-white"
                          >
                            {categories?.financial.map((c) => (
                              <option key={c.id} value={c.name}>{c.name}</option>
                            ))}
                          </select>
                        ) : (
                          prod.financial_category
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {isEditing ? (
                          <select
                            value={editNut}
                            onChange={(e) => setEditNut(e.target.value)}
                            className="px-2 py-1 rounded-lg border border-slate-300 text-xs bg-white"
                          >
                            {categories?.nutritional.map((c) => (
                              <option key={c.id} value={c.name}>{c.name}</option>
                            ))}
                          </select>
                        ) : (
                          prod.nutritional_category
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <ConfidenceBadge confidence={prod.classification_confidence} />
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        {prod.last_unit_price ? formatBRL(prod.last_unit_price) : '-'}
                      </td>
                      <td className="px-4 py-3 text-slate-600">{prod.occurrences}x</td>
                      <td className="px-4 py-3 text-right">
                        {isEditing ? (
                          <button
                            type="button"
                            onClick={() => void handleSaveClassification(prod.id)}
                            className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-emerald-600 text-white text-xs font-semibold"
                          >
                            <Check className="w-3.5 h-3.5" /> Salvar
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => {
                              setEditingId(prod.id)
                              setEditFin(prod.financial_category)
                              setEditNut(prod.nutritional_category)
                            }}
                            className="inline-flex items-center gap-1 px-3 py-1 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-100"
                          >
                            <Pencil className="w-3 h-3" /> Corrigir
                          </button>
                        )}
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
