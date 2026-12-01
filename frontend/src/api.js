const API_URL = import.meta.env.VITE_API_URL || ''

export async function analyzeImage(file) {
  const form = new FormData()
  form.append('file', file)

  let res
  try {
    res = await fetch(`${API_URL}/api/analyze`, { method: 'POST', body: form })
  } catch {
    throw new Error('Cannot reach the backend. Is the FastAPI server running on port 8000?')
  }

  let data = {}
  try {
    data = await res.json()
  } catch {
    // non-JSON response
  }

  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`)
  }
  return data
}
