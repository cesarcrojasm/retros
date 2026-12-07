const API_BASE = import.meta.env.VITE_API_URL || '/api'
const inFlightGetRequests = new Map()

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

export async function api(path, { token, ...options } = {}) {
  const headers = new Headers(options.headers || {})
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')

  const url = `${API_BASE}${path}`
  const performRequest = async () => {
    const response = await fetch(url, { ...options, headers })
    if (!response.ok) {
      let message = `Request failed (${response.status})`
      try {
        const body = await response.json()
        message = body.detail || message
      } catch {
        // Keep the HTTP status message when the server doesn't return JSON.
      }
      throw new ApiError(message, response.status)
    }
    if (response.status === 204) return null
    return response.json()
  }

  if ((options.method || 'GET').toUpperCase() !== 'GET' || options.body) {
    return performRequest()
  }

  const requestHeaders = [...headers.entries()].sort(([left], [right]) => left.localeCompare(right))
  const requestKey = JSON.stringify([url, requestHeaders])
  const existingRequest = inFlightGetRequests.get(requestKey)
  if (existingRequest) return existingRequest

  const request = performRequest().finally(() => {
    if (inFlightGetRequests.get(requestKey) === request) inFlightGetRequests.delete(requestKey)
  })
  inFlightGetRequests.set(requestKey, request)
  return request
}

export async function apiBlob(path, { token, ...options } = {}) {
  const headers = new Headers(options.headers || {})
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const body = await response.json()
      message = body.detail || message
    } catch {
      // Keep the HTTP status message when the server doesn't return JSON.
    }
    throw new ApiError(message, response.status)
  }
  return response.blob()
}

export const jsonBody = (value) => JSON.stringify(value)
