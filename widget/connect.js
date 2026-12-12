const form = document.getElementById('form')
const notice = document.getElementById('notice')
const loginPanel = document.getElementById('login-panel')
const passwordField = document.getElementById('password')
const identity = document.getElementById('identity')
async function checkSession() {
  const token = localStorage.getItem('progress.token')
  if (!token || location.origin !== 'http://127.0.0.1:8787') return
  try {
    const response = await fetch('/api/v1/auth/me', {
      headers: { Authorization: 'Bearer ' + token },
      cache: 'no-store',
      redirect: 'error',
    })
    if (!response.ok || (await response.json()).username !== 'manager') return
    loginPanel.hidden = true
    passwordField.disabled = true
    identity.textContent = 'Signed in as manager. Connect DeepSeek for this service session.'
    document.querySelector('h1').textContent = 'Connect DeepSeek'
  } catch {
    // The local sign-in form stays available if Progress has not started yet.
  }
}
checkSession()
async function post(route, payload, token) {
  const headers = { 'Content-Type': 'application/json' }
  if (token) headers.Authorization = 'Bearer ' + token
  const res = await fetch('/api/v1/' + route, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
    redirect: 'error',
  })
  if (!res.ok)
    throw new Error(
      route === 'auth/login'
        ? 'Check the existing manager password.'
        : route.endsWith('/model')
          ? 'Check your DeepSeek key format.'
          : 'Local setup failed · HTTP ' + res.status,
    )
  return res.json()
}
form.onsubmit = async (event) => {
  event.preventDefault()
  const button = form.querySelector('button')
  button.disabled = true
  try {
    if (location.origin !== 'http://127.0.0.1:8787') throw Error('Open http://127.0.0.1:8787/connect.')
    const password = passwordField.value
    const key = document.getElementById('key').value.trim()
    document.getElementById('key').value = ''
    if (!loginPanel.hidden) {
      await post('whatshipped/setup', { password })
      const login = await post('auth/login', { username: 'manager', password })
      localStorage.setItem('progress.token', login.access_token)
      localStorage.setItem('progress.refreshToken', login.refresh_token)
    }
    if (key) await post('whatshipped/model', { key }, localStorage.getItem('progress.token'))
    form.reset()
    location.replace('/reports')
  } catch (error) {
    notice.textContent = error.message
    button.disabled = false
  }
}
