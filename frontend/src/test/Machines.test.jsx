import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Machines from '../pages/Machines.jsx'

vi.mock('../api.js', () => ({
  api: vi.fn(),
  jsonBody: (value) => JSON.stringify(value),
}))
import { api } from '../api.js'

describe('Machines', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    api.mockImplementation((path) => {
      if (path === '/machines') return Promise.resolve([{ id: 4, name: 'Komatsu', created_at: '2026-12-05T00:00:00Z' }])
      if (path.startsWith('/readings?')) return Promise.resolve({ total: 3 })
      return Promise.resolve(null)
    })
  })

  it('shows historical reading count and honors delete cancellation', async () => {
    render(<Machines token="token" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Eliminar' }))
    await waitFor(() => expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining('3 lecturas históricas')))
    expect(api).not.toHaveBeenCalledWith('/machines/4', expect.objectContaining({ method: 'DELETE' }))
  })
})
