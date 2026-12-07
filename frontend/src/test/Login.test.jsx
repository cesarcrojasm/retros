import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Login from '../pages/Login.jsx'

vi.mock('../api.js', () => ({
  api: vi.fn(),
  jsonBody: (value) => JSON.stringify(value),
}))
import { api } from '../api.js'

describe('Login', () => {
  beforeEach(() => vi.clearAllMocks())

  it('sends password and passes returned token to the app', async () => {
    api.mockResolvedValue({ access_token: 'signed-token' })
    const onLogin = vi.fn()
    render(<Login onLogin={onLogin} />)
    fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'secret' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
    await waitFor(() => expect(onLogin).toHaveBeenCalledWith('signed-token'))
    expect(api).toHaveBeenCalledWith('/auth/login', expect.objectContaining({ method: 'POST' }))
  })

  it('shows login errors and keeps the form available', async () => {
    api.mockRejectedValue(new Error('Incorrect password'))
    render(<Login onLogin={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'bad' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Incorrect password')
    expect(screen.getByLabelText('Contraseña')).toBeInTheDocument()
  })
})
