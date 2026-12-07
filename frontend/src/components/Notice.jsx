export default function Notice({ children, tone = 'error', onDismiss }) {
  if (!children) return null
  const styles = tone === 'warning'
    ? 'border-amber-200 bg-amber-50 text-amber-900'
    : tone === 'success'
      ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
      : 'border-rose-200 bg-rose-50 text-rose-900'
  return (
    <div role={tone === 'warning' ? 'status' : 'alert'} className={`flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm ${styles}`}>
      <span>{children}</span>
      {onDismiss && <button type="button" onClick={onDismiss} aria-label="Cerrar aviso" className="font-semibold">×</button>}
    </div>
  )
}
