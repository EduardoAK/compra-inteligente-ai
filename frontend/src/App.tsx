import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { Layout } from './components/Layout'
import { DashboardPage } from './pages/DashboardPage'
import { ScanInvoicePage } from './pages/ScanInvoicePage'
import { HistoryPage } from './pages/HistoryPage'
import { ProductsCategoriesPage } from './pages/ProductsCategoriesPage'
import { FinancePage } from './pages/FinancePage'
import { NutritionPage } from './pages/NutritionPage'
import { SmartAnalysisPage } from './pages/SmartAnalysisPage'
import { SettingsPage } from './pages/SettingsPage'

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/escanear" element={<ScanInvoicePage />} />
          <Route path="/historico" element={<HistoryPage />} />
          <Route path="/produtos" element={<ProductsCategoriesPage />} />
          <Route path="/financeiro" element={<FinancePage />} />
          <Route path="/nutricional" element={<NutritionPage />} />
          <Route path="/analise-ia" element={<SmartAnalysisPage />} />
          <Route path="/configuracoes" element={<SettingsPage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}
