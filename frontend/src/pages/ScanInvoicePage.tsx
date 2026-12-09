import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Html5Qrcode } from 'html5-qrcode'
import {
  Camera,
  CameraOff,
  Link2,
  FileCode2,
  PenLine,
  FlaskConical,
  Plus,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Image as ImageIcon,
} from 'lucide-react'
import { api, formatBRL } from '../api/client'
import { SourceBadge } from '../components/SourceBadge'
import type { Invoice, QRCodeLookupResponse } from '../types/api'

interface ManualRow {
  raw_description: string
  quantity: number
  unit: string
  unit_price: number
}

export function ScanInvoicePage() {
  const [searchParams] = useSearchParams()
  const [activeTab, setActiveTab] = useState<'camera' | 'link' | 'xml' | 'manual' | 'demo'>('camera')
  const [cameraActive, setCameraActive] = useState(false)
  const [cameraError, setCameraError] = useState<string | null>(null)
  const scannerRef = useRef<Html5Qrcode | null>(null)

  const [qrInput, setQrInput] = useState('')
  const [scannedBanner, setScannedBanner] = useState<string | null>(null)
  const [lookupResult, setLookupResult] = useState<QRCodeLookupResponse | null>(null)
  const [importedInvoice, setImportedInvoice] = useState<Invoice | null>(null)
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  // Manual form state
  const [estName, setEstName] = useState('')
  const [cnpj, setCnpj] = useState('')
  const [stateUf, setStateUf] = useState('RS')
  const [rows, setRows] = useState<ManualRow[]>([
    { raw_description: '', quantity: 1, unit: 'UN', unit_price: 0 },
  ])

  const stopCamera = async () => {
    if (scannerRef.current) {
      try {
        if (scannerRef.current.isScanning) {
          await scannerRef.current.stop()
        }
        scannerRef.current.clear()
      } catch {
        // ignora erro de parada já concluída
      }
      scannerRef.current = null
    }
    setCameraActive(false)
  }

  const handleQrDecoded = async (decodedText: string, fromScanner = false) => {
    await stopCamera()
    setQrInput(decodedText)
    setScannedBanner(fromScanner ? decodedText : null)
    setLoading(true)
    setErrorMsg(null)
    setLookupResult(null)
    setImportedInvoice(null)
    try {
      const res = await api.inspectQrCode(decodedText)
      setLookupResult(res)
      if (res.invoice) {
        setImportedInvoice(res.invoice)
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Erro ao consultar QR Code.')
    } finally {
      setLoading(false)
    }
  }

  const startCamera = async () => {
    setCameraError(null)
    setErrorMsg(null)
    setScannedBanner(null)
    try {
      await stopCamera()
      const scanner = new Html5Qrcode('qr-reader-region')
      scannerRef.current = scanner
      setCameraActive(true)
      await scanner.start(
        { facingMode: 'environment' },
        { fps: 10, qrbox: { width: 240, height: 240 } },
        (decodedText) => {
          void handleQrDecoded(decodedText, true)
        },
        () => {
          // frame sem QR Code detectado ainda
        }
      )
    } catch (err) {
      setCameraActive(false)
      setCameraError(
        err instanceof Error
          ? `Não foi possível acessar a câmera (${err.message}). Você pode enviar uma imagem do QR Code, colar o link ou usar XML/Manual.`
          : 'Câmera indisponível neste dispositivo/navegador.'
      )
    }
  }

  useEffect(() => {
    if (searchParams.get('autoCamera') === '1') {
      void startCamera()
    }
    return () => {
      void stopCamera()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleQrImageUpload = async (file: File) => {
    setErrorMsg(null)
    setLoading(true)
    try {
      await stopCamera()
      const scanner = new Html5Qrcode('qr-file-temp')
      const decoded = await scanner.scanFile(file, true)
      scanner.clear()
      await handleQrDecoded(decoded, true)
    } catch {
      setErrorMsg('Não foi possível detectar um QR Code válido nesta imagem. Tente colar o link manualmente.')
      setLoading(false)
    }
  }

  const handleXmlUpload = async (file: File) => {
    setLoading(true)
    setErrorMsg(null)
    setLookupResult(null)
    try {
      const invoice = await api.uploadXml(file)
      setImportedInvoice(invoice)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Erro ao importar XML.')
    } finally {
      setLoading(false)
    }
  }

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setErrorMsg(null)
    setLookupResult(null)
    try {
      const validItems = rows.filter((r) => r.raw_description.trim().length >= 2 && r.unit_price > 0)
      if (!estName.trim() || validItems.length === 0) {
        throw new Error('Informe o estabelecimento e ao menos 1 produto com preço válido.')
      }
      const invoice = await api.createManualInvoice({
        establishment_name: estName.trim(),
        cnpj: cnpj.trim() || undefined,
        state_uf: stateUf.trim() || undefined,
        items: validItems,
      })
      setImportedInvoice(invoice)
      setEstName('')
      setCnpj('')
      setRows([{ raw_description: '', quantity: 1, unit: 'UN', unit_price: 0 }])
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Erro ao salvar nota manual.')
    } finally {
      setLoading(false)
    }
  }

  const handleDemo = async (scenario: 'equilibrada' | 'ultraprocessados' | 'completa_mensal') => {
    setLoading(true)
    setErrorMsg(null)
    setLookupResult(null)
    try {
      const invoice = await api.createDemoInvoice(scenario)
      setImportedInvoice(invoice)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Erro ao carregar nota demo.')
    } finally {
      setLoading(false)
    }
  }

  const tabs = [
    { id: 'camera' as const, label: 'Câmera QR Code', icon: Camera },
    { id: 'link' as const, label: 'Link Manual', icon: Link2 },
    { id: 'xml' as const, label: 'Importar XML', icon: FileCode2 },
    { id: 'manual' as const, label: 'Entrada Manual', icon: PenLine },
    { id: 'demo' as const, label: 'Nota Demonstração', icon: FlaskConical },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Escanear ou Importar Nota Fiscal (NFC-e)</h1>
        <p className="text-sm text-slate-600 mt-1">
          Leia o QR Code pela câmera ou escolha uma das alternativas seguras quando o portal estadual exigir CAPTCHA ou estiver indisponível.
        </p>
      </div>

      {/* Abas */}
      <div className="flex flex-wrap gap-2">
        {tabs.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => {
              if (id !== 'camera') void stopCamera()
              setActiveTab(id)
            }}
            className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold border transition-colors ${
              activeTab === id
                ? 'bg-blue-600 text-white border-blue-600'
                : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <Icon className="w-4 h-4" />
            {label}
          </button>
        ))}
      </div>

      {/* Painel Ativo */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
        {activeTab === 'camera' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              {!cameraActive ? (
                <button
                  type="button"
                  onClick={() => void startCamera()}
                  className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-5 py-2.5 rounded-xl text-sm font-semibold"
                >
                  <Camera className="w-4 h-4" />
                  Iniciar Câmera
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => void stopCamera()}
                  className="inline-flex items-center gap-2 bg-rose-600 hover:bg-rose-700 text-white px-5 py-2.5 rounded-xl text-sm font-semibold"
                >
                  <CameraOff className="w-4 h-4" />
                  Parar Câmera
                </button>
              )}

              <label className="inline-flex items-center gap-2 bg-slate-100 hover:bg-slate-200 text-slate-800 px-4 py-2.5 rounded-xl text-sm font-medium cursor-pointer">
                <ImageIcon className="w-4 h-4" />
                Ler QR Code de Imagem
                <input
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    if (f) void handleQrImageUpload(f)
                  }}
                />
              </label>
            </div>

            {cameraError && (
              <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm">
                {cameraError}
              </div>
            )}

            <div
              id="qr-reader-region"
              className="w-full max-w-md mx-auto rounded-xl overflow-hidden border border-slate-200 bg-slate-900 min-h-[260px]"
            />
            <div id="qr-file-temp" className="hidden" />
          </div>
        )}

        {activeTab === 'link' && (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              if (qrInput.trim()) void handleQrDecoded(qrInput.trim())
            }}
            className="space-y-4 max-w-2xl"
          >
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-1.5">
                URL do QR Code da SEFAZ ou Chave de Acesso (44 dígitos)
              </label>
              <input
                type="text"
                value={qrInput}
                onChange={(e) => setQrInput(e.target.value)}
                placeholder="https://www.sefaz.rs.gov.br/NFCE/NFCE-COM.aspx?p=..."
                className="w-full px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                required
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white px-5 py-2.5 rounded-xl text-sm font-semibold"
            >
              {loading ? 'Consultando SEFAZ...' : 'Consultar Nota Fiscal'}
            </button>
          </form>
        )}

        {activeTab === 'xml' && (
          <div className="space-y-4 max-w-xl">
            <p className="text-sm text-slate-600">
              Envie o arquivo <code>.xml</code> autorizado da NFC-e ou NF-e. O processamento usa parser protegido contra ataques XML (<code>defusedxml</code>).
            </p>
            <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 hover:border-blue-500 rounded-2xl p-8 cursor-pointer bg-slate-50 transition-colors">
              <FileCode2 className="w-10 h-10 text-blue-600 mb-2" />
              <span className="text-sm font-semibold text-slate-800">Clique para selecionar o arquivo .xml</span>
              <span className="text-xs text-slate-500 mt-1">Tamanho máximo: 2 MB</span>
              <input
                type="file"
                accept=".xml,application/xml,text/xml"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0]
                  if (f) void handleXmlUpload(f)
                }}
              />
            </label>
          </div>
        )}

        {activeTab === 'manual' && (
          <form onSubmit={handleManualSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Estabelecimento *</label>
                <input
                  type="text"
                  value={estName}
                  onChange={(e) => setEstName(e.target.value)}
                  placeholder="Ex.: Supermercado Modelo"
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">CNPJ (opcional)</label>
                <input
                  type="text"
                  value={cnpj}
                  onChange={(e) => setCnpj(e.target.value)}
                  placeholder="00.000.000/0001-91"
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">UF</label>
                <input
                  type="text"
                  maxLength={2}
                  value={stateUf}
                  onChange={(e) => setStateUf(e.target.value.toUpperCase())}
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
                />
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-slate-800">Produtos da Compra</span>
                <button
                  type="button"
                  onClick={() =>
                    setRows([...rows, { raw_description: '', quantity: 1, unit: 'UN', unit_price: 0 }])
                  }
                  className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
                >
                  <Plus className="w-4 h-4" /> Adicionar item
                </button>
              </div>

              {rows.map((row, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                  <input
                    type="text"
                    placeholder="Descrição (ex.: BANANA PRATA KG)"
                    value={row.raw_description}
                    onChange={(e) => {
                      const copy = [...rows]
                      copy[idx].raw_description = e.target.value
                      setRows(copy)
                    }}
                    className="col-span-12 sm:col-span-5 px-3 py-2 rounded-xl border border-slate-300 text-sm"
                    required
                  />
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    placeholder="Qtd"
                    value={row.quantity}
                    onChange={(e) => {
                      const copy = [...rows]
                      copy[idx].quantity = Number(e.target.value)
                      setRows(copy)
                    }}
                    className="col-span-4 sm:col-span-2 px-3 py-2 rounded-xl border border-slate-300 text-sm"
                    required
                  />
                  <input
                    type="text"
                    placeholder="UN"
                    value={row.unit}
                    onChange={(e) => {
                      const copy = [...rows]
                      copy[idx].unit = e.target.value.toUpperCase()
                      setRows(copy)
                    }}
                    className="col-span-3 sm:col-span-2 px-3 py-2 rounded-xl border border-slate-300 text-sm"
                  />
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    placeholder="Vl. Unit (R$)"
                    value={row.unit_price || ''}
                    onChange={(e) => {
                      const copy = [...rows]
                      copy[idx].unit_price = Number(e.target.value)
                      setRows(copy)
                    }}
                    className="col-span-4 sm:col-span-2 px-3 py-2 rounded-xl border border-slate-300 text-sm"
                    required
                  />
                  <button
                    type="button"
                    onClick={() => rows.length > 1 && setRows(rows.filter((_, i) => i !== idx))}
                    className="col-span-1 p-2 text-slate-400 hover:text-rose-600"
                    aria-label="Remover item"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>

            <button
              type="submit"
              disabled={loading}
              className="bg-blue-600 hover:bg-blue-700 text-white px-5 py-2.5 rounded-xl text-sm font-semibold"
            >
              {loading ? 'Salvando...' : 'Salvar Nota Fiscal Manual'}
            </button>
          </form>
        )}

        {activeTab === 'demo' && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">
              Utilize uma das notas fiscais simuladas abaixo para testar categorização por IA, finanças, nutrição e comparação de preços. Todas ficam claramente identificadas como <strong>Simulada (Demo)</strong>.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <button
                type="button"
                disabled={loading}
                onClick={() => void handleDemo('equilibrada')}
                className="text-left p-4 rounded-xl border border-slate-200 hover:border-blue-500 hover:bg-blue-50/40 transition-colors"
              >
                <p className="font-bold text-slate-900 text-sm">Compra Equilibrada</p>
                <p className="text-xs text-slate-600 mt-1">
                  Frutas, verduras, peito de frango, ovos, arroz, iogurte natural e detergente.
                </p>
              </button>
              <button
                type="button"
                disabled={loading}
                onClick={() => void handleDemo('ultraprocessados')}
                className="text-left p-4 rounded-xl border border-slate-200 hover:border-blue-500 hover:bg-blue-50/40 transition-colors"
              >
                <p className="font-bold text-slate-900 text-sm">Excesso de Ultraprocessados</p>
                <p className="text-xs text-slate-600 mt-1">
                  Refrigerantes, salgadinhos, biscoitos recheados, lasanha congelada e salsicha.
                </p>
              </button>
              <button
                type="button"
                disabled={loading}
                onClick={() => void handleDemo('completa_mensal')}
                className="text-left p-4 rounded-xl border border-slate-200 hover:border-blue-500 hover:bg-blue-50/40 transition-colors"
              >
                <p className="font-bold text-slate-900 text-sm">Compra Mês Anterior</p>
                <p className="text-xs text-slate-600 mt-1">
                  Simula compra de 32 dias atrás para testar comparação mensal e variação de preços.
                </p>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Confirmação imediata de leitura do QR Code */}
      {scannedBanner && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-2xl p-4 flex items-start gap-3">
          <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
          <div className="min-w-0 text-sm">
            <p className="font-bold text-emerald-950">QR Code escaneado com sucesso!</p>
            <p className="text-xs text-emerald-800 mt-1 break-all">{scannedBanner}</p>
            {loading && (
              <p className="text-xs font-medium text-emerald-700 mt-1">
                Consultando dados da nota na SEFAZ...
              </p>
            )}
          </div>
        </div>
      )}

      {/* Erro */}
      {errorMsg && (
        <div className="bg-rose-50 border border-rose-200 text-rose-900 rounded-2xl p-4 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <p className="text-sm">{errorMsg}</p>
        </div>
      )}

      {/* Retorno da consulta QR Code quando bloqueado/indisponível */}
      {lookupResult && lookupResult.status !== 'success' && (
        <div className="bg-amber-50 border border-amber-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold text-amber-950 text-sm">Consulta automática não concluída</p>
              <p className="text-sm text-amber-900 mt-1">{lookupResult.message}</p>
            </div>
          </div>
          {lookupResult.metadata.access_key && (
            <div className="bg-white/80 rounded-xl p-3 text-xs text-slate-700 space-y-1">
              <p><strong>Chave de Acesso extraída:</strong> {lookupResult.metadata.access_key}</p>
              <p><strong>UF:</strong> {lookupResult.metadata.state_uf || 'N/D'} · <strong>CNPJ da chave:</strong> {lookupResult.metadata.cnpj_from_key || 'N/D'}</p>
            </div>
          )}
          <ul className="list-disc list-inside text-xs text-amber-900 space-y-1">
            {lookupResult.fallback_suggestions.map((tip) => (
              <li key={tip}>{tip}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Nota Importada / Salva com Sucesso */}
      {importedInvoice && (
        <div className="bg-white rounded-2xl border border-emerald-200 p-6 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="w-5 h-5 text-emerald-600" />
              <div>
                <h2 className="text-base font-bold text-slate-900">{importedInvoice.establishment.name}</h2>
                <p className="text-xs text-slate-500">
                  CNPJ: {importedInvoice.establishment.cnpj || 'Não informado'} · Total:{' '}
                  <strong>{formatBRL(importedInvoice.total_amount)}</strong>
                </p>
              </div>
            </div>
            <SourceBadge source={importedInvoice.data_source} />
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-500 bg-slate-50">
                <tr>
                  <th className="px-3 py-2">Produto</th>
                  <th className="px-3 py-2">Qtd</th>
                  <th className="px-3 py-2">Vl. Unit.</th>
                  <th className="px-3 py-2">Total</th>
                  <th className="px-3 py-2">Cat. Financeira</th>
                  <th className="px-3 py-2">Cat. Nutricional</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {importedInvoice.items.map((item) => (
                  <tr key={item.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{item.raw_description}</td>
                    <td className="px-3 py-2 text-slate-600">
                      {item.quantity} {item.unit}
                    </td>
                    <td className="px-3 py-2 text-slate-600">{formatBRL(item.unit_price)}</td>
                    <td className="px-3 py-2 font-semibold text-slate-900">{formatBRL(item.total_price)}</td>
                    <td className="px-3 py-2">
                      <span className="px-2 py-0.5 rounded-full text-xs bg-blue-50 text-blue-700">
                        {item.financial_category}
                      </span>
                    </td>
                    <td className="px-3 py-2">
                      <span className="px-2 py-0.5 rounded-full text-xs bg-emerald-50 text-emerald-700">
                        {item.nutritional_category}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
