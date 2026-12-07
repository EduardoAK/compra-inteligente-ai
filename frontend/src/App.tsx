import { ShoppingCart, CheckCircle2 } from 'lucide-react'

export default function App() {
  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="max-w-lg w-full bg-white rounded-2xl shadow-sm border border-slate-200 p-8 text-center">
        <div className="mx-auto w-12 h-12 rounded-xl bg-blue-600 text-white flex items-center justify-center mb-4">
          <ShoppingCart className="w-6 h-6" />
        </div>
        <h1 className="text-2xl font-bold text-slate-900">Compra Inteligente AI</h1>
        <p className="text-slate-600 mt-2">
          Estrutura base React + TypeScript + Tailwind CSS configurada com sucesso.
        </p>
        <div className="mt-6 inline-flex items-center gap-2 text-sm font-medium text-emerald-700 bg-emerald-50 px-4 py-2 rounded-full">
          <CheckCircle2 className="w-4 h-4" />
          Etapa 2 pronta para integração com FastAPI
        </div>
      </div>
    </div>
  )
}
