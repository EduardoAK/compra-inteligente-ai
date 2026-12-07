import { useState, type ReactNode } from 'react'
import { NavLink, Link } from 'react-router-dom'
import {
  LayoutDashboard,
  QrCode,
  ReceiptText,
  Tags,
  Wallet,
  Apple,
  Sparkles,
  Settings,
  Menu,
  X,
  ShoppingBag,
} from 'lucide-react'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/escanear', label: 'Escanear Nota', icon: QrCode },
  { to: '/historico', label: 'Histórico de Compras', icon: ReceiptText },
  { to: '/produtos', label: 'Produtos e Categorias', icon: Tags },
  { to: '/financeiro', label: 'Controle Financeiro', icon: Wallet },
  { to: '/nutricional', label: 'Análise Nutricional', icon: Apple },
  { to: '/analise-ia', label: 'Análise Inteligente AI', icon: Sparkles },
  { to: '/configuracoes', label: 'Configurações', icon: Settings },
]

export function Layout({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col lg:flex-row">
      {/* Sidebar Desktop */}
      <aside className="hidden lg:flex lg:flex-col lg:w-68 bg-white border-r border-slate-200 px-4 py-6 shrink-0">
        <Link to="/" className="flex items-center gap-3 px-2 mb-8">
          <div className="w-10 h-10 rounded-xl bg-blue-600 text-white flex items-center justify-center shadow-sm">
            <ShoppingBag className="w-5 h-5" />
          </div>
          <div>
            <p className="font-bold text-slate-900 leading-tight">Compra Inteligente</p>
            <p className="text-xs font-semibold text-blue-600">AI · Finanças & Nutrição</p>
          </div>
        </Link>

        <nav className="space-y-1 flex-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="mt-6 p-3.5 rounded-xl bg-blue-50 border border-blue-100">
          <p className="text-xs font-semibold text-blue-900">Leitura Rápida NFC-e</p>
          <p className="text-xs text-blue-700 mt-1">
            Escaneie o QR Code ou importe o XML oficial da nota.
          </p>
          <Link
            to="/escanear"
            className="mt-3 w-full inline-flex items-center justify-center gap-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold py-2 px-3 rounded-lg transition-colors"
          >
            <QrCode className="w-3.5 h-3.5" />
            ESCANEAR NOTA FISCAL
          </Link>
        </div>
      </aside>

      {/* Mobile Header */}
      <header className="lg:hidden bg-white border-b border-slate-200 px-4 py-3 flex items-center justify-between sticky top-0 z-30">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-blue-600 text-white flex items-center justify-center">
            <ShoppingBag className="w-4 h-4" />
          </div>
          <span className="font-bold text-slate-900 text-sm">Compra Inteligente AI</span>
        </Link>
        <div className="flex items-center gap-2">
          <Link
            to="/escanear"
            className="inline-flex items-center gap-1.5 bg-blue-600 text-white text-xs font-semibold px-3 py-1.5 rounded-lg"
          >
            <QrCode className="w-3.5 h-3.5" />
            Escanear
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(!mobileOpen)}
            className="p-2 rounded-lg text-slate-600 hover:bg-slate-100"
            aria-label="Abrir menu"
          >
            {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="lg:hidden bg-white border-b border-slate-200 px-4 py-3 space-y-1 z-20">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium ${
                  isActive ? 'bg-blue-50 text-blue-700' : 'text-slate-600'
                }`
              }
            >
              <Icon className="w-4 h-4" />
              <span>{label}</span>
            </NavLink>
          ))}
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">{children}</main>
    </div>
  )
}
