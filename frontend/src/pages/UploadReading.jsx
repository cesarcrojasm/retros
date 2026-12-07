import { useEffect, useMemo, useState } from 'react'
import { api, jsonBody } from '../api.js'
import Notice from '../components/Notice.jsx'

const today = () => new Date().toLocaleDateString('en-CA')
const formatHours = (value) => {
  const number = Number(value)
  return Number.isFinite(number) ? String(Math.round(number)) : ''
}

export default function UploadReading({ token }) {
  const [machines, setMachines] = useState([])
  const [loadingMachines, setLoadingMachines] = useState(true)
  const [machineId, setMachineId] = useState('')
  const [readingDate, setReadingDate] = useState(today())
  const [file, setFile] = useState(null)
  const [imagePath, setImagePath] = useState('')
  const [detectedHours, setDetectedHours] = useState(null)
  const [hours, setHours] = useState('')
  const [note, setNote] = useState('')
  const [existing, setExisting] = useState(null)
  const [notice, setNotice] = useState('')
  const [warning, setWarning] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const preview = useMemo(() => file ? URL.createObjectURL(file) : '', [file])

  useEffect(() => {
    let active = true
    api('/machines', { token })
      .then((list) => {
        if (active) {
          setMachines(list)
          if (list[0]) setMachineId(String(list[0].id))
        }
      })
      .catch((err) => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoadingMachines(false) })
    return () => { active = false }
  }, [token])
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview) }, [preview])
  useEffect(() => {
    if (!machineId || !readingDate) { setExisting(null); return }
    api(`/readings?machine_id=${machineId}&from=${readingDate}&to=${readingDate}&page=1&page_size=1`, { token })
      .then((page) => setExisting(page.items[0] || null))
      .catch((err) => setError(err.message))
  }, [machineId, readingDate, token])

  function chooseFile(event) {
    setFile(event.target.files?.[0] || null)
    setImagePath(''); setDetectedHours(null); setHours(''); setNote(''); setWarning(''); setError('')
  }

  async function uploadAndExtract(event) {
    event.preventDefault()
    if (!file) { setError('Selecciona una foto del tablero.'); return }
    setBusy(true); setError(''); setWarning(''); setNote('')
    try {
      const signed = await api('/readings/upload-url', {
        token, method: 'POST', body: jsonBody({ machine_id: Number(machineId), content_type: file.type }),
      })
      const uploadBody = new FormData()
      uploadBody.append('cacheControl', '3600')
      uploadBody.append('', file)
      const uploaded = await fetch(signed.upload_url, { method: 'PUT', headers: { 'x-upsert': 'false' }, body: uploadBody })
      if (!uploaded.ok) throw new Error(`No se pudo subir la foto (${uploaded.status}). Revisa el bucket de Supabase y su acceso.`)
      const result = await api('/readings/extract', { token, method: 'POST', body: jsonBody({ machine_id: Number(machineId), image_path: signed.image_path }) })
      setImagePath(result.image_path); setDetectedHours(result.detected_hours)
      setHours(result.detected_hours == null ? '' : formatHours(result.detected_hours))
      setNote(result.confidence_note || '')
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  async function save(event) {
    event.preventDefault(); setBusy(true); setError(''); setWarning('')
    try {
      const result = await api('/readings', {
        token, method: 'POST', body: jsonBody({
          machine_id: Number(machineId), reading_date: readingDate, real_hours: Number(hours),
          image_path: imagePath, detected_hours: detectedHours,
        }),
      })
      setWarning(result.warning || '')
      setNotice(existing ? 'Lectura actualizada.' : 'Lectura guardada.')
      setExisting(null)
      setFile(null); setImagePath(''); setDetectedHours(null); setHours(''); setNote('')
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  const machineName = machines.find((machine) => String(machine.id) === machineId)?.name
  return (
    <section className="space-y-6">
      <header><p className="eyebrow">Nuevo registro</p><h1 className="page-title">Registrar horómetro</h1><p className="mt-2 text-slate-600">Sube una foto, confirma el valor y guarda la lectura del equipo.</p></header>
      {error && <Notice>{error}</Notice>}{notice && <Notice tone="success" onDismiss={() => setNotice('')}>{notice}</Notice>}{warning && <Notice tone="warning">{warning}</Notice>}
      {existing && <Notice tone="warning">{machineName} ya tiene una lectura el {readingDate}. Guardar reemplazará ese registro.</Notice>}
      <form onSubmit={imagePath ? save : uploadAndExtract} className="grid gap-6 lg:grid-cols-[1fr_0.85fr]">
        <div className="space-y-5 rounded-2xl border border-sand-200 bg-white p-5 shadow-soft sm:p-7">
          <div className="grid gap-4 sm:grid-cols-2">
            <div><label htmlFor="machine-select" className="form-label">Máquina</label><select id="machine-select" required disabled={loadingMachines} value={machineId} onChange={(event) => setMachineId(event.target.value)} className="form-control"><option value="" disabled>{loadingMachines ? 'Cargando máquinas…' : 'Elige una máquina'}</option>{machines.map((machine) => <option key={machine.id} value={machine.id}>{machine.name}</option>)}</select></div>
            <div><label htmlFor="reading-date" className="form-label">Fecha de lectura</label><input id="reading-date" type="date" required value={readingDate} onChange={(event) => setReadingDate(event.target.value)} className="form-control" /></div>
          </div>
          <div><label htmlFor="meter-photo" className="form-label">Foto del tablero</label><input id="meter-photo" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={chooseFile} required={!imagePath} className="form-control file:mr-4 file:rounded-lg file:border-0 file:bg-forest-50 file:px-3 file:py-2 file:font-semibold file:text-forest-800" /><p className="mt-2 text-xs text-slate-500">JPEG, PNG o WebP. La foto se envía directamente al almacenamiento privado.</p></div>
          {!imagePath && <button disabled={busy || !machineId || !machines.length} className="w-full rounded-xl bg-forest-800 px-5 py-3 font-semibold text-white hover:bg-forest-700 disabled:opacity-60">{busy ? 'Subiendo y leyendo…' : 'Subir foto y leer valor'}</button>}
          {imagePath && <div className="space-y-4 border-t border-sand-100 pt-5">
            <div><label htmlFor="meter-hours" className="form-label">Lectura confirmada (horas)</label><input id="meter-hours" type="number" min="0" max="999999999" step="1" required value={hours} onChange={(event) => setHours(event.target.value)} placeholder="Ej. 18089" className="form-control text-lg font-semibold" /></div>
            {note && <Notice tone="warning">{note}</Notice>}
            {detectedHours != null && <p className="text-xs text-slate-500">Sugerencia automática: {formatHours(detectedHours)}. Verifica y corrige antes de guardar.</p>}
            <button disabled={busy || hours === ''} className="w-full rounded-xl bg-forest-800 px-5 py-3 font-semibold text-white hover:bg-forest-700 disabled:opacity-60">{busy ? 'Guardando…' : 'Guardar lectura'}</button>
            <button type="button" disabled={busy} onClick={() => { setFile(null); setImagePath(''); setHours(''); setNote('') }} className="w-full rounded-xl border border-sand-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-sand-50">Elegir otra foto</button>
          </div>}
        </div>
        <aside className="rounded-2xl border border-sand-200 bg-white p-5 shadow-soft sm:p-7">
          <p className="text-sm font-semibold text-slate-800">Vista previa</p>
          {preview ? <img src={preview} alt="Vista previa de la foto del horómetro" className="mt-4 max-h-[28rem] w-full rounded-xl bg-sand-50 object-contain" /> : <div className="mt-4 grid min-h-64 place-items-center rounded-xl border-2 border-dashed border-sand-200 bg-sand-50 p-6 text-center text-sm text-slate-500">La foto del tablero aparecerá aquí.</div>}
          <p className="mt-4 text-xs leading-5 text-slate-500">La lectura detectada es solo una sugerencia. Comprueba el valor en la pantalla antes de guardarlo.</p>
        </aside>
      </form>
    </section>
  )
}
