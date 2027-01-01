const sdk = window.GsHubPlugin
const node = id => document.getElementById(id)
const output = document.querySelector('output')
const buttons = document.querySelectorAll('button')
let ticket = location.hash.slice(1)
history.replaceState(null, '', location.pathname)
let timer
function controls(busy, running = false) {
  for (const b of buttons) b.disabled = busy || (running && b.id !== 'logout')
}
async function post(action, extra = {}) {
  const res = await sdk.fetch('/api/l4d2uid/l4d2play/' + action, {
    method:'POST', cache:'no-store', headers:{'X-L4-Admin':'1', ...extra}
  })
  if (res.status === 401) {
    node('hub').hidden = false
    throw Error(sdk.t('login'))
  }
  const data = await res.json()
  if (!res.ok) throw Error(data.detail || sdk.t('failed'))
  return data
}
async function run(action) {
  clearTimeout(timer)
  controls(true)
  output.textContent = sdk.t('working')
  try {
    if (action === 'settings') {
      const {desktop} = await post('settings')
      if (desktop) {
        node('desktop').href = desktop
        node('desktop').hidden = false
      }
      action = 'progress'
    }
    const headers = {}
    if (action === 'start') {
      headers['X-L4-Ticket'] = ticket || (await post('ticket')).ticket
      ticket = ''
    }
    if (action === 'logout') ticket = ''
    const data = await post(action, headers)
    output.textContent = data.message || sdk.t('failed')
    controls(false, data.running)
    if (data.running) timer = setTimeout(() => run('progress'), 2000)
  } catch (err) {
    output.textContent = err.message || sdk.t('failed')
    controls(!node('hub').hidden)
  }
}
if (!sdk) output.textContent = 'WebConsole SDK 加载失败，请检查 Core 前端版本'
else sdk.ready.then(() => {
  for (const id of ['title','help','start','status','logout','desktop','hub']) node(id).textContent = sdk.t(id)
  for (const b of buttons) b.onclick = () => {
    if (b.id !== 'logout' || confirm(sdk.t('confirm'))) run(b.id)
  }
  run('settings')
})
