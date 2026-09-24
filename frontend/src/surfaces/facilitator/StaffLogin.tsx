import { useState } from 'react'
import { ApiError } from '../../shared/api/http'
import { staffApi } from './staffApi'
import './console.css'

/** Temporary stand-in for the Keycloak login: a shared staff token from STAFF_TOKEN. */
export function StaffLogin({ onSignIn }: { onSignIn: (token: string) => void }) {
  const [token, setToken] = useState('')
  const [error, setError] = useState<string | null>(null)

  const submit = async () => {
    try {
      await staffApi(token).config()
      onSignIn(token)
    } catch (e) {
      setError(e instanceof ApiError && e.status === 401 ? 'That token was not accepted.' : 'Could not reach the server.')
    }
  }

  return (
    <main className="login">
      <h1>Staff sign in</h1>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <label htmlFor="token">Staff token</label>
        <input id="token" type="password" value={token} onChange={(e) => setToken(e.target.value)} autoFocus />
        {error && <p className="error">{error}</p>}
        <button className="primary" type="submit" disabled={!token}>
          Sign in
        </button>
      </form>
    </main>
  )
}
