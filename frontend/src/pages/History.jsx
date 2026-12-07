import { useEffect, useRef, useState } from 'react'
import { api, apiBlob, jsonBody } from '../api.js'
import Notice from '../components/Notice.jsx'

const PAGE_SIZE = 20
const XLSX_FILENAME = 'retros-historial.xlsx'

function displayDate(value) {
  const date = new Date(`${value}T12:00:00`)
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat('es-CO', { weekday: 'long', day: 'numeric', month: 'short' })
      .formatToParts(date)
      .map(({ type, value: part }) => [type, part]),
  )
  const month = parts.month.replace(/\.$/, '')
  return `${parts.weekday} ${parts.day} ${month.charAt(0).toUpperCase()}${month.slice(1)}`
}

function formatHours(value) {
  const number = Number(value)
  return Number.isFinite(number)
    ? new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0, useGrouping: false }).format(number)
    : String(value ?? '')
}

export default function History({ token }) {
  const [machines, setMachines] = useState([])
  const [machineId, setMachineId] = useState('')
  const [page, setPage] = useState(1)
  const [refreshKey, setRefreshKey] = useState(0)
  const [data, setData] = useState({ items: [], total: 0, page_size: PAGE_SIZE })
  const [loadingReadings, setLoadingReadings] = useState(true)
  const [error, setError] = useState('')
  const [photo, setPhoto] = useState(null)
  const [busyId, setBusyId] = useState(null)
  const [savingIds, setSavingIds] = useState(() => new Set())
  const [deletingIds, setDeletingIds] = useState(() => new Set())
  const [rowNotices, setRowNotices] = useState({})
  const [hoursDrafts, setHoursDrafts] = useState({})
  const [exporting, setExporting] = useState(false)
  const savingLocks = useRef(new Set())
  const pageCount = Math.max(1, Math.ceil(data.total / data.page_size))

  useEffect(() => {
    api('/machines', { token }).then(setMachines).catch((err) => setError(err.message))
  }, [token])

  useEffect(() => {
    let active = true
    const filter = machineId ? `&machine_id=${machineId}` : ''
    setLoadingReadings(true)
    setError('')
    api(`/readings?page=${page}&page_size=${PAGE_SIZE}${filter}`, { token })
      .then((result) => { if (active) setData(result) })
      .catch((err) => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoadingReadings(false) })
    return () => { active = false }
  }, [token, machineId, page, refreshKey])

  useEffect(() => {
    setHoursDrafts((current) => {
      const next = { ...current }
      for (const reading of data.items) {
        if (next[reading.id] === undefined) next[reading.id] = formatHours(reading.real_hours)
      }
      return next
    })
  }, [data.items])

  async function viewPhoto(reading) {
    setBusyId(reading.id); setError('')
    try {
      const result = await api(`/readings/${reading.id}/image-url`, { token })
      setPhoto({ ...result, reading })
    } catch (err) { setError(err.message) } finally { setBusyId(null) }
  }

  async function updateReading(reading, changes) {
    if (savingLocks.current.has(reading.id)) return
    savingLocks.current.add(reading.id)
    setSavingIds((current) => new Set(current).add(reading.id))
    setRowNotices((current) => ({ ...current, [reading.id]: null }))
    try {
      const updated = await api(`/readings/${reading.id}`, {
        token,
        method: 'PATCH',
        body: jsonBody({
          machine_id: changes.machine_id ?? reading.machine_id,
          reading_date: changes.reading_date ?? reading.reading_date,
          real_hours: changes.real_hours ?? reading.real_hours,
        }),
      })
      setData((current) => ({
        ...current,
        items: current.items.map((item) => item.id === updated.id ? updated : item),
      }))
      setHoursDrafts((current) => ({ ...current, [updated.id]: formatHours(updated.real_hours) }))
      setRowNotices((current) => ({
        ...current,
        [reading.id]: updated.warning ? { tone: 'warning', text: updated.warning } : null,
      }))
      setRefreshKey((current) => current + 1)
    } catch (err) {
      setHoursDrafts((current) => ({ ...current, [reading.id]: formatHours(reading.real_hours) }))
      setRowNotices((current) => ({ ...current, [reading.id]: { tone: 'error', text: err.message } }))
    } finally {
      savingLocks.current.delete(reading.id)
      setSavingIds((current) => {
        const next = new Set(current)
        next.delete(reading.id)
        return next
      })
    }
  }

  function editHours(reading) {
    const raw = hoursDrafts[reading.id] ?? String(reading.real_hours)
    const value = Number(raw)
    if (raw.trim() === '' || !Number.isInteger(value) || value < 0 || value > 999999999) {
      setHoursDrafts((current) => ({ ...current, [reading.id]: formatHours(reading.real_hours) }))
      setRowNotices((current) => ({ ...current, [reading.id]: { tone: 'error', text: 'Ingresa un valor de horas válido.' } }))
      return
    }
    if (value !== Number(reading.real_hours)) updateReading(reading, { real_hours: value })
  }

  async function removeReading(reading) {
    const date = displayDate(reading.reading_date)
    if (!window.confirm(`¿Eliminar la lectura de ${reading.machine_name} del ${date}? Esto también eliminará su foto. Esta acción no se puede deshacer.`)) return
    setError('')
    setDeletingIds((current) => new Set(current).add(reading.id))
    try {
      await api(`/readings/${reading.id}`, { token, method: 'DELETE' })
      setData((current) => ({
        ...current,
        items: current.items.filter((item) => item.id !== reading.id),
        total: Math.max(0, current.total - 1),
      }))
      setHoursDrafts((current) => {
        const next = { ...current }
        delete next[reading.id]
        return next
      })
      setRowNotices((current) => {
        const next = { ...current }
        delete next[reading.id]
        return next
      })
      if (photo?.reading.id === reading.id) setPhoto(null)
      if (data.items.length === 1 && page > 1) setPage((current) => current - 1)
    } catch (err) {
      setError(err.message)
    } finally {
      setDeletingIds((current) => {
        const next = new Set(current)
        next.delete(reading.id)
        return next
      })
    }
  }

  async function downloadHistory() {
    setExporting(true); setError('')
    try {
      const blob = await apiBlob('/readings/export', { token })
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = XLSX_FILENAME
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 0)
    } catch (err) {
      setError(err.message)
    } finally {
      setExporting(false)
    }
  }

  return (
    <section className="space-y-6">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Seguimiento</p>
          <h1 className="page-title">Historial</h1>
          <p className="mt-2 text-slate-600">Lecturas confirmadas y valores facturables por fecha.</p>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div>
            <label htmlFor="history-machine" className="form-label">Filtrar por máquina</label>
            <select id="history-machine" value={machineId} onChange={(event) => { setPage(1); setMachineId(event.target.value) }} className="form-control min-w-56">
              <option value="">Todas las máquinas</option>
              {machines.map((machine) => <option key={machine.id} value={machine.id}>{machine.name}</option>)}
            </select>
          </div>
          <button type="button" onClick={downloadHistory} disabled={exporting} aria-label={exporting ? 'Preparando descarga' : 'Descargar historial (.xlsx)'} title="Descargar historial (.xlsx)" aria-busy={exporting} className="grid h-11 w-11 place-items-center rounded-xl border border-forest-700 text-forest-800 hover:bg-forest-50 disabled:opacity-60">
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5">
              <path d="M12 3v12m0 0 4-4m-4 4-4-4" />
              <path d="M5 15v4a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-4" />
            </svg>
          </button>
        </div>
      </header>
      {error && <Notice>{error}</Notice>}
      <div className="overflow-x-auto rounded-2xl border border-sand-200 bg-white shadow-soft">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-sand-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-4">Fecha</th>
              <th className="px-4 py-4">Máquina</th>
              <th className="px-4 py-4">Horas reales</th>
              <th className="px-4 py-4">Horas facturables</th>
              <th className="px-4 py-4">Foto</th>
              <th className="px-4 py-4">Acciones</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-sand-100">
            {data.items.map((reading) => {
              const rowBusy = savingIds.has(reading.id) || deletingIds.has(reading.id)
              const notice = rowNotices[reading.id]
              return (
                <FragmentRow key={reading.id} colSpan={6} notice={notice} onDismiss={() => setRowNotices((current) => ({ ...current, [reading.id]: null }))}>
                  <tr className="text-slate-700">
                    <td className="whitespace-nowrap px-3 py-3">
                      <label className="sr-only" htmlFor={`reading-date-${reading.id}`}>Fecha de {reading.machine_name}</label>
                      <div className="flex flex-col gap-1">
                        <span className="font-medium text-slate-700">{displayDate(reading.reading_date)}</span>
                        <input id={`reading-date-${reading.id}`} type="date" value={reading.reading_date} disabled={rowBusy} onChange={(event) => {
                          if (event.target.value && event.target.value !== reading.reading_date) updateReading(reading, { reading_date: event.target.value })
                        }} className="w-36 rounded-lg border-slate-300 px-2 py-2 text-sm disabled:opacity-60" />
                      </div>
                    </td>
                    <td className="px-3 py-3">
                      <label className="sr-only" htmlFor={`reading-machine-${reading.id}`}>Máquina de la lectura del {displayDate(reading.reading_date)}</label>
                      <select id={`reading-machine-${reading.id}`} value={reading.machine_id} disabled={rowBusy} onChange={(event) => {
                        const selected = Number(event.target.value)
                        if (selected !== reading.machine_id) updateReading(reading, { machine_id: selected })
                      }} className="min-w-36 rounded-lg border-slate-300 px-2 py-2 text-sm font-medium text-slate-900 disabled:opacity-60">
                        {machines.map((machine) => <option key={machine.id} value={machine.id}>{machine.name}</option>)}
                      </select>
                    </td>
                    <td className="whitespace-nowrap px-3 py-3">
                      <label className="sr-only" htmlFor={`reading-hours-${reading.id}`}>Horas reales de {reading.machine_name}</label>
                      <input id={`reading-hours-${reading.id}`} type="number" min="0" max="999999999" step="1" value={hoursDrafts[reading.id] ?? formatHours(reading.real_hours)} disabled={rowBusy} onChange={(event) => setHoursDrafts((current) => ({ ...current, [reading.id]: event.target.value }))} onBlur={() => editHours(reading)} className="w-32 rounded-lg border-slate-300 px-2 py-2 text-sm font-semibold disabled:opacity-60" />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">{formatHours(reading.billed_hours)}</td>
                    <td className="whitespace-nowrap px-3 py-3">
                      <button onClick={() => viewPhoto(reading)} disabled={busyId === reading.id || rowBusy} className="font-semibold text-forest-700 hover:underline disabled:opacity-60">{busyId === reading.id ? 'Cargando…' : 'Ver foto'}</button>
                    </td>
                    <td className="whitespace-nowrap px-3 py-3">
                      <button type="button" onClick={() => removeReading(reading)} disabled={rowBusy} className="text-sm font-semibold text-rose-700 hover:underline disabled:opacity-60">Eliminar</button>
                    </td>
                  </tr>
                </FragmentRow>
              )
            })}
            {!data.items.length && <tr><td colSpan="6" role={loadingReadings ? 'status' : undefined} className="px-5 py-12 text-center text-slate-500">{loadingReadings ? 'Cargando historial…' : error ? 'No se pudo cargar el historial.' : 'No hay lecturas para mostrar.'}</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between text-sm text-slate-600">
        <span>{data.total} {data.total === 1 ? 'lectura' : 'lecturas'}</span>
        <div className="flex items-center gap-3">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="rounded-lg border border-sand-200 px-3 py-2 disabled:opacity-40">Anterior</button>
          <span>Página {page} de {pageCount}</span>
          <button disabled={page >= pageCount} onClick={() => setPage(page + 1)} className="rounded-lg border border-sand-200 px-3 py-2 disabled:opacity-40">Siguiente</button>
        </div>
      </div>
      {photo && <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/70 p-4" role="dialog" aria-modal="true" aria-label="Foto de la lectura" onClick={(event) => { if (event.target === event.currentTarget) setPhoto(null) }}><div className="max-h-[90vh] w-full max-w-3xl overflow-auto rounded-2xl bg-white p-4 shadow-2xl"><div className="mb-3 flex items-center justify-between"><p className="font-semibold">{photo.reading.machine_name} · {photo.reading.reading_date}</p><button onClick={() => setPhoto(null)} aria-label="Cerrar foto" className="rounded-lg px-3 py-1 text-xl text-slate-500">×</button></div><img src={photo.url} alt={`Foto del horómetro de ${photo.reading.machine_name}`} className="mx-auto max-h-[75vh] rounded-xl object-contain" /><p className="mt-3 text-xs text-slate-500">El enlace temporal vence a la hora de generarse.</p></div></div>}
    </section>
  )
}

function FragmentRow({ children, colSpan, notice, onDismiss }) {
  return <>
    {children}
    {notice && <tr><td colSpan={colSpan} className="px-4 pb-3"><Notice tone={notice.tone} onDismiss={onDismiss}>{notice.text}</Notice></td></tr>}
  </>
}
