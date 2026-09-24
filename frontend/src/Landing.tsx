import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

export function Landing() {
  const [code, setCode] = useState('')
  const navigate = useNavigate()
  return (
    <main style={{ maxWidth: 420, margin: '15vh auto', padding: '0 16px' }}>
      <h1>Rethread</h1>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (code.trim()) navigate(`/join/${code.trim().toUpperCase()}`)
        }}
      >
        <label htmlFor="code">Session code</label>
        <div style={{ display: 'flex', gap: 8, marginTop: 6 }}>
          <input id="code" value={code} onChange={(e) => setCode(e.target.value)} autoCapitalize="characters" autoComplete="off" />
          <button className="primary" type="submit">Join</button>
        </div>
      </form>
      <p className="muted" style={{ marginTop: '3rem' }}>
        Running a session? <Link to="/console">Open the console</Link>
      </p>
    </main>
  )
}
