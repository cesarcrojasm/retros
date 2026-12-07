import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import History from '../pages/History.jsx'

vi.mock('../api.js', () => ({
  api: vi.fn(),
  apiBlob: vi.fn(),
  jsonBody: (value) => JSON.stringify(value),
}))
import { api, apiBlob } from '../api.js'

const originalReading = {
  id: 5,
  machine_id: 2,
  machine_name: 'Excavadora',
  reading_date: '2026-12-05',
  real_hours: 18089,
  billed_hours: 18089,
  detected_hours: '18068.0',
  extraction_source: 'vision_model',
}

function editedReading(patch = {}) {
  return { ...originalReading, ...patch }
}

describe('History', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    URL.createObjectURL = vi.fn(() => 'blob:history-export')
    URL.revokeObjectURL = vi.fn()
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    apiBlob.mockResolvedValue(new Blob(['xlsx']))
    api.mockImplementation((path) => {
      if (path === '/machines') return Promise.resolve([{ id: 2, name: 'Excavadora' }, { id: 3, name: 'Tractor' }])
      if (path.startsWith('/readings?')) return Promise.resolve({ items: [originalReading], total: 1, page: 1, page_size: 20 })
      return Promise.resolve({})
    })
  })

  it('autosaves real hours and displays backend billed value and warning', async () => {
    let savedReading = originalReading
    api.mockImplementation((path, options) => {
      if (path === '/machines') return Promise.resolve([{ id: 2, name: 'Excavadora' }])
      if (path.startsWith('/readings?')) return Promise.resolve({ items: [savedReading], total: 1, page: 1, page_size: 20 })
      if (path === '/readings/5' && options.method === 'PATCH') {
        savedReading = editedReading({ real_hours: 18080, billed_hours: 18080, warning: 'Decrease warning' })
        return Promise.resolve(savedReading)
      }
      return Promise.resolve({})
    })
    render(<History token="jwt" />)
    const hours = await screen.findByLabelText('Horas reales de Excavadora')
    expect(screen.getByText('sábado 5 Dic')).toBeInTheDocument()
    fireEvent.change(hours, { target: { value: '18080' } })
    fireEvent.blur(hours)

    await waitFor(() => expect(api).toHaveBeenCalledWith('/readings/5', expect.objectContaining({ method: 'PATCH' })) )
    expect(await screen.findByRole('status')).toHaveTextContent('Decrease warning')
    expect(screen.getByText('18080')).toBeInTheDocument()
  })

  it('reverts a rejected edit and shows the row-scoped error', async () => {
    api.mockImplementation((path, options) => {
      if (path === '/machines') return Promise.resolve([{ id: 2, name: 'Excavadora' }])
      if (path.startsWith('/readings?')) return Promise.resolve({ items: [originalReading], total: 1, page: 1, page_size: 20 })
      if (path === '/readings/5' && options.method === 'PATCH') return Promise.reject(new Error('A reading already exists'))
      return Promise.resolve({})
    })
    render(<History token="jwt" />)
    const hours = await screen.findByLabelText('Horas reales de Excavadora')
    fireEvent.change(hours, { target: { value: '17000' } })
    fireEvent.blur(hours)
    expect(await screen.findByRole('alert')).toHaveTextContent('A reading already exists')
    expect(hours).toHaveValue(18089)
  })

  it('autosaves machine and date changes with the full row values', async () => {
    let savedReading = originalReading
    api.mockImplementation((path, options) => {
      if (path === '/machines') return Promise.resolve([{ id: 2, name: 'Excavadora' }, { id: 3, name: 'Tractor' }])
      if (path.startsWith('/readings?')) return Promise.resolve({ items: [savedReading], total: 1, page: 1, page_size: 20 })
      if (path === '/readings/5' && options.method === 'PATCH') {
        const changes = JSON.parse(options.body)
        savedReading = editedReading({
          ...changes,
          machine_name: changes.machine_id === 3 ? 'Tractor' : 'Excavadora',
          billed_hours: changes.real_hours,
          warning: null,
        })
        return Promise.resolve(savedReading)
      }
      return Promise.resolve({})
    })
    render(<History token="jwt" />)
    const machine = await screen.findByLabelText(/Máquina de la lectura/)
    fireEvent.change(machine, { target: { value: '3' } })
    await waitFor(() => expect(machine).toHaveValue('3'))
    await waitFor(() => expect(api).toHaveBeenCalledWith('/readings/5', expect.objectContaining({
      method: 'PATCH',
      body: JSON.stringify({ machine_id: 3, reading_date: '2026-12-05', real_hours: 18089 }),
    })))

    const readingDate = screen.getByLabelText(/Fecha de Tractor/)
    fireEvent.change(readingDate, { target: { value: '2026-12-06' } })
    await waitFor(() => expect(api).toHaveBeenCalledWith('/readings/5', expect.objectContaining({
      method: 'PATCH',
      body: JSON.stringify({ machine_id: 3, reading_date: '2026-12-06', real_hours: 18089 }),
    })))
  })

  it('confirms deletion, then removes the reading from the current page', async () => {
    render(<History token="jwt" />)
    const row = await screen.findByRole('row', { name: /Excavadora/ })
    fireEvent.click(within(row).getByRole('button', { name: 'Eliminar' }))

    await waitFor(() => expect(api).toHaveBeenCalledWith('/readings/5', expect.objectContaining({ method: 'DELETE' })))
    expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining('también eliminará su foto'))
    expect(await screen.findByText('No hay lecturas para mostrar.')).toBeInTheDocument()
  })

  it('downloads the full history as an authenticated XLSX blob', async () => {
    render(<History token="jwt" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Descargar historial (.xlsx)' }))
    await waitFor(() => expect(apiBlob).toHaveBeenCalledWith('/readings/export', { token: 'jwt' }))
  })
})
