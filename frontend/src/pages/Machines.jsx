import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api.js'
import Notice from '../components/Notice.jsx'

export default function Machines({ token }) {
  const [machines, setMachines] = useState([])
  const [name, setName] = useState('')
  const [renaming, setRenaming] = useState(null)
  const [editName, setEditName] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)

  async function load() {
    setLoading(true)
    setError('')
    try {
      setMachines(await api('/machines', { token }))
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load().catch((err) => setError(err.message)) }, [token])

  async function addMachine(event) {
    event.preventDefault()
    setBusy(true); setError('')
    try {
      await api('/machines', { token, method: 'POST', body: jsonBody({ name }) })
      setName(''); await load()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  async function renameMachine(event) {
    event.preventDefault(); setBusy(true); setError('')
    try {
      await api(`/machines/${renaming}`, { token, method: 'PATCH', body: jsonBody({ name: editName }) })
      setRenaming(null); await load()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  async function removeMachine(machine) {
    setError('')
    try {
      const page = await api(`/readings?machine_id=${machine.id}&page=1&page_size=1`, { token })
      const count = page.total
      const history = count === 1 ? '1 lectura histórica' : `${count} lecturas históricas`
      if (!window.confirm(`¿Eliminar ${machine.name}? También se eliminarán ${history}. Esta acción no se puede deshacer.`)) return
      await api(`/machines/${machine.id}`, { token, method: 'DELETE' })
      await load()
    } catch (err) { setError(err.message) }
  }

  return (
    <section className="space-y-6">
      <header><p className="eyebrow">Tu flota</p><h1 className="page-title">Máquinas</h1><p className="mt-2 text-slate-600">Administra los equipos cuyo horómetro vas a registrar.</p></header>
      {error && <Notice>{error}</Notice>}
      <form onSubmit={addMachine} className="flex flex-col gap-3 rounded-2xl border border-sand-200 bg-white p-5 shadow-soft sm:flex-row">
        <label htmlFor="new-machine" className="sr-only">Nombre de la máquina</label>
        <input id="new-machine" value={name} onChange={(event) => setName(event.target.value)} placeholder="Ej. Máquina 1" required maxLength={120} className="min-w-0 flex-1 rounded-xl border-slate-300" />
        <button disabled={busy} className="rounded-xl bg-forest-800 px-5 py-2.5 font-semibold text-white hover:bg-forest-700 disabled:opacity-60">Agregar máquina</button>
      </form>
      <div className="overflow-hidden rounded-2xl border border-sand-200 bg-white shadow-soft">
        {loading ? <p role="status" className="p-8 text-center text-slate-500">Cargando máquinas…</p> : machines.length === 0 ? <p className="p-8 text-center text-slate-500">{error ? 'No se pudieron cargar las máquinas.' : 'Todavía no hay máquinas. Agrega la primera para comenzar.'}</p> : (
          <ul className="divide-y divide-sand-100">
            {machines.map((machine) => <li key={machine.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
              {renaming === machine.id ? <form onSubmit={renameMachine} className="flex flex-1 gap-2"><label htmlFor={`rename-${machine.id}`} className="sr-only">Nuevo nombre</label><input id={`rename-${machine.id}`} autoFocus value={editName} onChange={(event) => setEditName(event.target.value)} className="flex-1 rounded-lg border-slate-300" /><button className="text-sm font-semibold text-forest-700">Guardar</button><button type="button" onClick={() => setRenaming(null)} className="text-sm text-slate-500">Cancelar</button></form> : <div><p className="font-semibold text-slate-900">{machine.name}</p><p className="text-xs text-slate-500">Agregada {new Date(machine.created_at).toLocaleDateString('es-CO')}</p></div>}
              {renaming !== machine.id && <div className="flex gap-4"><button type="button" onClick={() => { setRenaming(machine.id); setEditName(machine.name) }} className="text-sm font-semibold text-forest-700">Renombrar</button><button type="button" onClick={() => removeMachine(machine)} className="text-sm font-semibold text-rose-700">Eliminar</button></div>}
            </li>)}
          </ul>
        )}
      </div>
    </section>
  )
}
