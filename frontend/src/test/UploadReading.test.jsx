import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import UploadReading from '../pages/UploadReading.jsx'

vi.mock('../api.js', () => ({
  api: vi.fn(),
  jsonBody: (value) => JSON.stringify(value),
}))
import { api } from '../api.js'

describe('UploadReading', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    globalThis.fetch = vi.fn().mockResolvedValue({ ok: true, status: 200 })
    URL.createObjectURL = vi.fn(() => 'blob:photo')
    URL.revokeObjectURL = vi.fn()
  })

  it('allows manual confirmation when vision key is not configured', async () => {
    api.mockImplementation((path) => {
      if (path === '/machines') return Promise.resolve([{ id: 1, name: 'Máquina 1' }])
      if (path.startsWith('/readings?')) return Promise.resolve({ items: [], total: 0 })
      if (path === '/readings/upload-url') return Promise.resolve({ image_path: '1/00000000-0000-0000-0000-000000000001.jpg', upload_url: 'https://storage.example/upload', token: 'signed' })
      if (path === '/readings/extract') return Promise.resolve({ image_path: '1/00000000-0000-0000-0000-000000000001.jpg', detected_hours: null, confidence_note: 'ANTHROPIC_API_KEY is not configured. Enter the reading manually.' })
      if (path === '/readings') return Promise.resolve({ warning: null })
      return Promise.resolve({})
    })
    render(<UploadReading token="token" />)
    await waitFor(() => expect(screen.getByLabelText('Máquina')).toHaveValue('1'))
    const file = new File(['sample dashboard image'], 'dashboard.jpg', { type: 'image/jpeg' })
    fireEvent.change(screen.getByLabelText('Foto del tablero'), { target: { files: [file] } })
    fireEvent.submit(screen.getByRole('button', { name: 'Subir foto y leer valor' }).closest('form'))

    await waitFor(() => expect(api).toHaveBeenCalledWith('/readings/upload-url', expect.objectContaining({ method: 'POST' })))
    expect(await screen.findByText(/ANTHROPIC_API_KEY is not configured/)).toBeInTheDocument()
    const hours = screen.getByLabelText('Lectura confirmada (horas)')
    expect(hours).toHaveValue(null)
    fireEvent.change(hours, { target: { value: '18089' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar lectura' }))
    await waitFor(() => expect(api).toHaveBeenCalledWith('/readings', expect.objectContaining({ method: 'POST' })))
    expect(await screen.findByText('Lectura guardada.')).toBeInTheDocument()
  })
})
