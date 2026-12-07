import { useEffect, useState } from 'react'
import { api } from '../api.js'
import Notice from '../components/Notice.jsx'

export default function History({ token }) {
  const [machines, setMachines] = useState([])
  const [machineId, setMachineId] = useState('')
  const [page, setPage] = useState(1)
  const [data, setData] = useState({ items: [], total: 0, page_size: 20 })
  const [error, setError] = useState('')
  const [photo, setPhoto] = useState(null)
  const [busyId, setBusyId] = useState(null)
  const pageCount = Math.max(1, Math.ceil(data.total / data.page_size))

  useEffect(() => { api('/machines', { token }).then(setMachines).catch((err) => setError(err.message)) }, [token])
  useEffect(() => {
    const filter = machineId ? `&machine_id=${machineId}` : ''
    api(`/readings?page=${page}&page_size=${data.page_size}${filter}`, { token })
      .then(setData).catch((err) => setError(err.message))
  }, [token, machineId, page])

  async function viewPhoto(reading) {
    setBusyId(reading.id); setError('')
    try {
      const result = await api(`/readings/${reading.id}/image-url`, { token })
      setPhoto({ ...result, reading })
    } catch (err) { setError(err.message) } finally { setBusyId(null) }
  }

  return (
    <section className="space-y-6">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"><div><p className="eyebrow">Seguimiento</p><h1 className="page-title">Historial</h1><p className="mt-2 text-slate-600">Lecturas confirmadas y valores facturables por fecha.</p></div><div><label htmlFor="history-machine" className="form-label">Filtrar por máquina</label><select id="history-machine" value={machineId} onChange={(event) => { setPage(1); setMachineId(event.target.value) }} className="form-control min-w-56"><option value="">Todas las máquinas</option>{machines.map((machine) => <option key={machine.id} value={machine.id}>{machine.name}</option>)}</select></div></header>
      {error && <Notice>{error}</Notice>}
      <div className="overflow-x-auto rounded-2xl border border-sand-200 bg-white shadow-soft">
        <table className="min-w-full text-left text-sm"><thead className="bg-sand-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-4">Fecha</th><th className="px-5 py-4">Máquina</th><th className="px-5 py-4">Horas reales</th><th className="px-5 py-4">Horas facturables</th><th className="px-5 py-4">Foto</th></tr></thead>
          <tbody className="divide-y divide-sand-100">{data.items.map((reading) => <tr key={reading.id} className="text-slate-700"><td className="whitespace-nowrap px-5 py-4">{new Date(`${reading.reading_date}T12:00:00`).toLocaleDateString('es-CO')}</td><td className="px-5 py-4 font-medium text-slate-900">{reading.machine_name}</td><td className="px-5 py-4 font-semibold">{reading.real_hours} h</td><td className="px-5 py-4">{reading.billed_hours} h</td><td className="px-5 py-4"><button onClick={() => viewPhoto(reading)} disabled={busyId === reading.id} className="font-semibold text-forest-700 hover:underline">{busyId === reading.id ? 'Cargando…' : 'Ver foto'}</button></td></tr>)}
            {!data.items.length && <tr><td colSpan="5" className="px-5 py-12 text-center text-slate-500">No hay lecturas para mostrar.</td></tr>}</tbody>
        </table>
      </div>
      <div className="flex items-center justify-between text-sm text-slate-600"><span>{data.total} {data.total === 1 ? 'lectura' : 'lecturas'}</span><div className="flex items-center gap-3"><button disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded-lg border border-sand-200 px-3 py-2 disabled:opacity-40">Anterior</button><span>Página {page} de {pageCount}</span><button disabled={page >= pageCount} onClick={() => setPage(page + 1)} className="rounded-lg border border-sand-200 px-3 py-2 disabled:opacity-40">Siguiente</button></div></div>
      {photo && <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/70 p-4" role="dialog" aria-modal="true" aria-label="Foto de la lectura" onClick={(event) => { if (event.target === event.currentTarget) setPhoto(null) }}><div className="max-h-[90vh] w-full max-w-3xl overflow-auto rounded-2xl bg-white p-4 shadow-2xl"><div className="mb-3 flex items-center justify-between"><p className="font-semibold">{photo.reading.machine_name} · {photo.reading.reading_date}</p><button onClick={() => setPhoto(null)} aria-label="Cerrar foto" className="rounded-lg px-3 py-1 text-xl text-slate-500">×</button></div><img src={photo.url} alt={`Foto del horómetro de ${photo.reading.machine_name}`} className="mx-auto max-h-[75vh] rounded-xl object-contain" /><p className="mt-3 text-xs text-slate-500">El enlace temporal vence a la hora de generarse.</p></div></div>}
    </section>
  )
}
