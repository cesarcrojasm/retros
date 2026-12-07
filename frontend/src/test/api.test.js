import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api.js'

describe('api GET deduplication', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shares concurrent identical GET requests for the same session', async () => {
    const response = { ok: true, status: 200, json: vi.fn().mockResolvedValue([{ id: 1 }]) }
    const fetchMock = vi.fn(() => new Promise((resolve) => setTimeout(() => resolve(response), 0)))
    vi.stubGlobal('fetch', fetchMock)

    const [first, second] = await Promise.all([
      api('/machines', { token: 'same-session' }),
      api('/machines', { token: 'same-session' }),
    ])

    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(first).toEqual([{ id: 1 }])
    expect(second).toEqual([{ id: 1 }])
  })

  it('does not share concurrent GET requests across different sessions', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => [] })
    vi.stubGlobal('fetch', fetchMock)

    await Promise.all([
      api('/machines', { token: 'session-one' }),
      api('/machines', { token: 'session-two' }),
    ])

    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})
