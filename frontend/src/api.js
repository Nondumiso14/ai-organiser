// api.js: every call from the Vue page to the FastAPI backend lives here.
const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'
 
async function request(path, options = {}) {
  const res = await fetch(API + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`)
  return data
}
 
export const addNote = (title, text) =>
  request('/notes', { method: 'POST', body: JSON.stringify({ title, text }) })
export const getTasks = () => request('/tasks')
export const updateTask = (id, changes) =>
  request(`/tasks/${id}`, { method: 'PATCH', body: JSON.stringify(changes) })
export const deleteTask = (id) => request(`/tasks/${id}`, { method: 'DELETE' })
export const planDay = (hours, focus) =>
  request('/plan-day', { method: 'POST', body: JSON.stringify({ hours, focus }) })
 