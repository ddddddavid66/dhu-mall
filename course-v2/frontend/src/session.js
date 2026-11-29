import { reactive } from 'vue'
export const session = reactive({ token: '', user: null })
export async function api(path, options = {}) {
  const headers = { ...options.headers }
  if (session.token) headers.Authorization = `Bearer ${session.token}`
  if (options.body && !(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(options.body)
  }
  const response = await fetch(`/api/v1${path}`, { ...options, headers })
  const result = await response.json()
  if (!response.ok) throw new Error(result.message ?? result.detail ?? `请求失败（${response.status}）`)
  return result
}
function accept(result) {
  session.token = result.accessToken
  session.user = { username: result.username, role: result.role, shopId: result.shopId }
  sessionStorage.setItem('course.csrf', result.csrfToken)
}
export async function login(username, password) { accept(await api('/auth/login', { method: 'POST', body: { username, password } })) }
export async function restore() {
  const csrf = sessionStorage.getItem('course.csrf')
  if (!csrf) return
  try { accept(await api('/auth/refresh', { method: 'POST', headers: { 'X-CSRF-Token': csrf } })) }
  catch { sessionStorage.removeItem('course.csrf'); session.token = ''; session.user = null }
}
export async function logout() {
  await api('/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': sessionStorage.getItem('course.csrf') } })
  session.token = ''; session.user = null; sessionStorage.removeItem('course.csrf')
}
