import { useEffect, useState } from 'react'
import { Settings, Database, Cpu, CheckCircle2 } from 'lucide-react'
import { api } from '../api/client'
import type { UserSettings } from '../types/api'

export function SettingsPage() {
  const [settings, setSettings] = useState<UserSettings | null>(null)
  const [name, setName] = useState('')
  const [budget, setBudget] = useState('')
  const [threshold, setThreshold] = useState('')
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    void api.getSettings().then((s) => {
      setSettings(s)
      setName(s.user_name)
      setBudget(String(s.default_monthly_budget))
      setThreshold(String(s.alert_threshold_pct))
    })
  }, [])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaved(false)
    const updated = await api.updateSettings({
      user_name: name,
      default_monthly_budget: Number(budget),
      alert_threshold_pct: Number(threshold),
    })
    setSettings(updated)
    setSaved(true)
  }

  if (!settings) {
    return <div className="h-48 bg-white rounded-2xl border border-slate-200 animate-pulse" />
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Configurações</h1>
        <p className="text-sm text-slate-600 mt-1">
          Personalize seu orçamento padrão e consulte o status do banco de dados e motor de Inteligência Artificial.
        </p>
      </div>

      <form onSubmit={handleSave} className="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
        <div className="flex items-center gap-2 text-base font-bold text-slate-900">
          <Settings className="w-4 h-4 text-blue-600" />
          Preferências do Perfil e Orçamento
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Nome de Exibição</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
            required
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Orçamento Mensal Padrão (R$)</label>
            <input
              type="number"
              min="1"
              step="0.01"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Percentual de Alerta (%)</label>
            <input
              type="number"
              min="10"
              max="100"
              step="1"
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              required
            />
          </div>
        </div>

        <button
          type="submit"
          className="bg-blue-600 hover:bg-blue-700 text-white px-5 py-2.5 rounded-xl text-sm font-semibold"
        >
          Salvar Configurações
        </button>

        {saved && (
          <p className="inline-flex items-center gap-1.5 text-sm font-medium text-emerald-700 ml-4">
            <CheckCircle2 className="w-4 h-4" /> Alterações salvas no SQLite!
          </p>
        )}
      </form>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-2">
          <div className="flex items-center gap-2 font-bold text-sm text-slate-900">
            <Database className="w-4 h-4 text-blue-600" />
            Persistência de Dados
          </div>
          <p className="text-xs text-slate-600">
            Banco ativo: <strong>{settings.database_backend}</strong> (preparado para migração para PostgreSQL via variável <code>DATABASE_URL</code>).
          </p>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-2">
          <div className="flex items-center gap-2 font-bold text-sm text-slate-900">
            <Cpu className="w-4 h-4 text-blue-600" />
            Arquitetura de IA
          </div>
          <p className="text-xs text-slate-600">
            Provedor externo: <strong>{settings.ai_provider}</strong> ({settings.ai_configured ? 'Chave configurada no backend' : 'Operando com motor PLN local seguro'}).
          </p>
        </div>
      </div>
    </div>
  )
}
