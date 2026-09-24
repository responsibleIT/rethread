import { lazy, Suspense } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Landing } from './Landing'

// Three surfaces, three route trees. Each is loaded on its own, so a phone never downloads
// the console and the console never ships the phone's card logic.
const ParticipantSurface = lazy(() => import('./surfaces/participant/ParticipantSurface'))
const FacilitatorSurface = lazy(() => import('./surfaces/facilitator/FacilitatorSurface'))
const ScreenSurface = lazy(() => import('./surfaces/screen/ScreenSurface'))

export function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={null}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/join/:code" element={<ParticipantSurface />} />
          <Route path="/console/*" element={<FacilitatorSurface />} />
          <Route path="/screen/:code" element={<ScreenSurface />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
