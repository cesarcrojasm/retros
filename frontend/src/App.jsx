import { useState } from 'react'
import Login from './pages/Login.jsx'
import Machines from './pages/Machines.jsx'
import UploadReading from './pages/UploadReading.jsx'
import History from './pages/History.jsx'

const NAV = [
  { id: 'upload', label: 'Registrar lectura' },
  { id: 'history', label: 'Historial' },
  { id: 'machines', label: 'Máquinas' },
]

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem('retros_token') || '')
  const [page, setPage] = useState('upload')
  if (!token) return <Login onLogin={(value) => { localStorage.setItem('retros_token', value); setToken(value) }} />

  function logout() { localStorage.removeItem('retros_token'); setToken('') }
  return (
    <div className="min-h-screen bg-sand-50">
      <header className="border-b border-sand-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <button onClick={() => setPage('upload')} className="flex items-center gap-3 text-left"><span className="grid h-10 w-10 place-items-center rounded-xl bg-forest-800 font-bold text-white">R</span><span><span className="block text-sm font-bold tracking-wide text-forest-900">RETROS</span><span className="block text-xs text-slate-500">Control de horómetros</span></span></button>
          <nav className="order-3 flex w-full gap-1 overflow-x-auto sm:order-none sm:w-auto">{NAV.map((item) => <button key={item.id} onClick={() => setPage(item.id)} className={`whitespace-nowrap rounded-lg px-3 py-2 text-sm font-semibold ${page === item.id ? 'bg-forest-50 text-forest-800' : 'text-slate-600 hover:bg-sand-50'}`}>{item.label}</button>)}</nav>
          <button onClick={logout} className="rounded-lg px-3 py-2 text-sm font-semibold text-slate-600 hover:bg-sand-50">Salir</button>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-10">
        {page === 'machines' && <Machines token={token} />}
        {page === 'upload' && <UploadReading token={token} />}
        {page === 'history' && <History token={token} />}
      </main>
      <footer className="mx-auto max-w-6xl px-4 pb-8 text-xs text-slate-400 sm:px-6">Cada lectura queda vinculada a una máquina, una fecha y su fotografía original.</footer>
    </div>
  )
}
