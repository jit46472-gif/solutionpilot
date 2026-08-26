import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { CompanyDocuments } from './components/CompanyDocuments'
import { CustomerWorkspace } from './components/CustomerWorkspace'
import { Dashboard } from './components/Dashboard'

export default function App() {
  return (
    <BrowserRouter>
      <AppShell>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/documents" element={<CompanyDocuments />} />
          <Route path="/customers/:customerId" element={<CustomerWorkspace />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  )
}
