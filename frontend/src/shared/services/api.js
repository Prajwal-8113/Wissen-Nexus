export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

let csrfToken = ''

const getCsrfToken = async () => {
  if (csrfToken) return csrfToken
  const response = await fetch(`${API_BASE_URL}/api/csrf`, { credentials: 'include' })
  const data = await readApiResponse(response)
  if (!response.ok || !data.csrfToken) throw new Error('Unable to establish a secure API session.')
  csrfToken = data.csrfToken
  return csrfToken
}

export const apiFetch = async (url, options = {}) => {
  const method = (options.method || 'GET').toUpperCase()
  const headers = new Headers(options.headers || {})
  if (!['GET', 'HEAD', 'OPTIONS', 'TRACE'].includes(method)) {
    headers.set('X-CSRFToken', await getCsrfToken())
  }
  return fetch(url, { ...options, method, headers, credentials: 'include' })
}

export const readApiResponse = async (response) => {
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) return response.json()
  const message = await response.text()
  return {
    message: contentType.includes('text/html')
      ? 'The backend endpoint was not found. Restart the Python backend and try again.'
      : message,
  }
}
