const form = document.getElementById('form')
const notice = document.getElementById('notice')
async function post(route, payload, token) {
  const headers = {'Content-Type':'application/json'}
  if (token) headers.Authorization = 'Bearer '+token
  const res = await fetch('/api/v1/'+route, {method:'POST',headers,body:JSON.stringify(payload),redirect:'error'})
  if (!res.ok) throw new Error(route==='auth/login'?'Check the existing manager password.':
    route.endsWith('/model')?'Check your DeepSeek key format.':'Local setup failed · HTTP '+res.status)
  return res.json()
}
form.onsubmit = async event => {
  event.preventDefault()
  const button = form.querySelector('button')
  button.disabled=true
  try {
    if (location.origin !== 'http://127.0.0.1:8787') throw Error('Open http://127.0.0.1:8787/connect.')
    const password = document.getElementById('password').value
    const key = document.getElementById('key').value.trim()
    document.getElementById('key').value=''
    await post('whatshipped/setup',{password})
    const login = await post('auth/login',{username:'manager',password})
    if (key) await post('whatshipped/model',{key},login.access_token)
    localStorage.setItem('progress.token',login.access_token)
    localStorage.setItem('progress.refreshToken',login.refresh_token)
    form.reset()
    location.replace('/reports')
  } catch(error) {
    notice.textContent=error.message
    button.disabled=false
  }
}
