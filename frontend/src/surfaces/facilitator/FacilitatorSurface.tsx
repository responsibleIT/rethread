import { useMemo, useState } from 'react'
import { NavLink, Route, Routes } from 'react-router-dom'
import { load, save } from '../../shared/storage'
import { AboutButton } from './AboutButton'
import { DebugBanner } from './DebugBanner'
import { HistoryDetailPage } from './HistoryDetailPage'
import { HistoryPage } from './HistoryPage'
import { SessionPage } from './SessionPage'
import { SessionsPage } from './SessionsPage'
import { StaffLogin } from './StaffLogin'
import { staffApi, StaffContext } from './staffApi'
import { TopicsPage } from './TopicsPage'
import './console.css'

const TOKEN_KEY = 'rethread.staff'

/** The facilitator console. Desktop. Staff only. */
export default function FacilitatorSurface() {
  const [token, setToken] = useState(() => load(TOKEN_KEY))
  const api = useMemo(() => (token ? staffApi(token) : null), [token])

  const signIn = (t: string | null) => {
    save(TOKEN_KEY, t)
    setToken(t)
  }

  if (!api) return <StaffLogin onSignIn={signIn} />

  return (
    <StaffContext.Provider value={api}>
      <div className="console">
        <DebugBanner />
        <header className="console-header">
          <strong>Rethread console</strong>
          <nav>
            <NavLink to="/console" end>
              Sessions
            </NavLink>
            <NavLink to="/console/history">History</NavLink>
            <NavLink to="/console/topics">Topic library</NavLink>
          </nav>
          <AboutButton />
          <button className="link" onClick={() => signIn(null)}>
            Sign out
          </button>
        </header>
        <main className="console-main">
          <Routes>
            <Route index element={<SessionsPage />} />
            <Route path="topics" element={<TopicsPage />} />
            <Route path="sessions/:id" element={<SessionPage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="history/:id" element={<HistoryDetailPage />} />
          </Routes>
        </main>
      </div>
    </StaffContext.Provider>
  )
}
