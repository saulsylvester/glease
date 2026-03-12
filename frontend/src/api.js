const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

let token = localStorage.getItem('glean_api_token') || ''

export const setToken = (value) => {
  token = value
  localStorage.setItem('glean_api_token', value)
}

export async function apiGet(path) {
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(`${API_URL}${path}`, { headers })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body?.detail || `Request failed ${res.status}`)
  return body
}

export async function apiPost(path, payload) {
  const headers = { 'Content-Type': 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(`${API_URL}${path}`, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload || {}),
  })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body?.detail || `Request failed ${res.status}`)
  return body
}
