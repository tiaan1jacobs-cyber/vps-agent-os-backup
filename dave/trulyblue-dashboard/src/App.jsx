import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { ContentProvider } from './store/ContentContext'
import { ToastProvider } from './store/ToastContext'
import AppLayout from './components/layout/AppLayout'
import Dashboard from './pages/Dashboard'
import Approvals from './pages/Approvals'
import Queue from './pages/Queue'
import History from './pages/History'
import ClientReview from './pages/ClientReview'
import SystemStatus from './pages/SystemStatus'
import AgentFlow from './pages/AgentFlow'
import TalkToDave from './pages/TalkToDave'

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <ContentProvider>
          <Routes>
            {/* Client review is a standalone, chrome-free experience */}
            <Route path="/client" element={<ClientReview />} />

            <Route element={<AppLayout />}>
              <Route path="/" element={<Dashboard />} />
              <Route path="/approvals" element={<Approvals />} />
              <Route path="/queue" element={<Queue />} />
              <Route path="/history" element={<History />} />
              <Route path="/system" element={<SystemStatus />} />
              <Route path="/agents" element={<AgentFlow />} />
              <Route path="/talk" element={<TalkToDave />} />
            </Route>
          </Routes>
        </ContentProvider>
      </ToastProvider>
    </BrowserRouter>
  )
}
