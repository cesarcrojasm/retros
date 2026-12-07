import { useState } from 'react'
import { api, jsonBody } from '../api.js'
import Notice from '../components/Notice.jsx'

export default function Login({ onLogin }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      const result = await api('/auth/login', { method: 'POST', body: jsonBody({ password }) })
      onLogin(result.access_token)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-sand-50 px-4 py-10">
      <section className="w-full max-w-md rounded-3xl border border-sand-200 bg-white p-8 shadow-soft sm:p-10">
        <div className="mb-8 flex items-center gap-3">
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-forest-800 text-white" aria-hidden="true">R</span>
          <div><p className="text-xs font-bold uppercase tracking-[.2em] text-forest-700">Retros</p><p className="text-sm text-slate-500">Control de horómetros</p></div>
        </div>
        <h1 className="text-2xl font-bold text-slate-900">Bienvenido</h1>
        <p className="mt-2 text-sm text-slate-600">Ingresa la contraseña de acceso para continuar.</p>
        <form onSubmit={submit} className="mt-7 space-y-5">
          {error && <Notice>{error}</Notice>}
          <div>
            <label htmlFor="app-password" className="mb-2 block text-sm font-semibold text-slate-700">Contraseña</label>
            <input id="app-password" type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} className="w-full rounded-xl border-slate-300 px-4 py-3 focus:border-forest-700 focus:ring-forest-700" />
          </div>
          <button disabled={busy} className="w-full rounded-xl bg-forest-800 px-4 py-3 font-semibold text-white transition hover:bg-forest-700 disabled:opacity-60">
            {busy ? 'Ingresando…' : 'Ingresar'}
          </button>
        </form>
      </section>
    </main>
  )
}
