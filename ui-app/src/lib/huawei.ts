// Huawei HiLink login/logout (legacy password_type 4, as in Salamek/huawei-lte-api).
// Every POST in the app lives in this file. The password is never stored or logged.
// Router writes go through send(), which verifies a Huawei router and a logged-in session first.

// Own SHA-256 because crypto.subtle is missing on plain http from a non-localhost origin
// (e.g. a build served by the router itself).
const primes: number[] = []
for (let n = 2; primes.length < 64; n++) if (primes.every(p => n % p)) primes.push(n)
const frac = (x: number) => ((x % 1) * 2 ** 32) | 0
const K = primes.map(p => frac(Math.cbrt(p)))

export function sha256Hex(text: string): string {
  const msg = new TextEncoder().encode(text)
  const words = new Int32Array((((msg.length + 8) >> 6) + 1) * 16)
  msg.forEach((b, i) => { words[i >> 2] |= b << (24 - (i % 4) * 8) })
  words[msg.length >> 2] |= 0x80 << (24 - (msg.length % 4) * 8)
  words[words.length - 1] = msg.length * 8
  const H = primes.slice(0, 8).map(p => frac(Math.sqrt(p)))
  const rot = (x: number, n: number) => (x >>> n) | (x << (32 - n))
  const w = new Int32Array(64)
  for (let off = 0; off < words.length; off += 16) {
    let [a, b, c, d, e, f, g, h] = H
    for (let i = 0; i < 64; i++) {
      w[i] = i < 16 ? words[off + i] : (w[i - 16] + (rot(w[i - 15], 7) ^ rot(w[i - 15], 18) ^ (w[i - 15] >>> 3))
        + w[i - 7] + (rot(w[i - 2], 17) ^ rot(w[i - 2], 19) ^ (w[i - 2] >>> 10))) | 0
      const t1 = (h + (rot(e, 6) ^ rot(e, 11) ^ rot(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0
      const t2 = ((rot(a, 2) ^ rot(a, 13) ^ rot(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0
      h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0
    }
    ;[a, b, c, d, e, f, g, h].forEach((v, i) => { H[i] = (H[i] + v) | 0 })
  }
  return H.map(v => (v >>> 0).toString(16).padStart(8, '0')).join('')
}

export function passwordField(username: string, password: string, token: string): string {
  return btoa(sha256Hex(username + btoa(sha256Hex(password)) + token))
}

const NOT_HUAWEI = 'This device doesn’t look like a Huawei router. Nothing was sent to it.'
const ERRORS: Record<string, string> = {
  '108001': 'Wrong username.',
  '108002': 'Wrong password.',
  '108006': 'Wrong username or password.',
  '108007': 'Too many attempts. Wait a few minutes before trying again.',
  '125002': 'The router rejected the session. Try again.',
  '125003': 'The router rejected the session token. Try again.',
}

const tag = (d: Document, t: string) => d.getElementsByTagName(t)[0]?.textContent ?? ''

function parse(text: string): Document | null {
  try {
    const d = new DOMParser().parseFromString(text, 'text/xml')
    return d.getElementsByTagName('parsererror').length ? null : d
  } catch { return null }
}

/** GET that returns the document only for a successful Huawei <response>. */
async function get(path: string): Promise<Document | null> {
  try {
    const r = await fetch(path, { cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(8000) })
    const d = parse(await r.text())
    return r.ok && d?.documentElement?.nodeName === 'response' ? d : null
  } catch { return null }
}

async function sesTokInfo() {
  const d = await get('/api/webserver/SesTokInfo')
  const session = d ? tag(d, 'SesInfo') : ''
  const token = d ? tag(d, 'TokInfo') : ''
  return token ? { session, token } : null
}

/** SesInfo is returned in the body, so the browser has to set the session cookie itself. */
function setSessionCookie(sesInfo: string) {
  const id = sesInfo.replace(/^SessionID=/, '')
  if (/^[\w+/=-]+$/.test(id)) document.cookie = `SessionID=${id}; path=/; SameSite=Strict`
}

/**
 * Read-only: asks the router for a session cookie so plain GETs (status, signal...) are accepted.
 * Without it the B310 answers 125002. Sends nothing to a device that doesn't answer like a Huawei.
 */
export async function startSession(): Promise<boolean> {
  const info = await sesTokInfo()
  if (!info) return false
  setSessionCookie(info.session)
  return true
}

/** null when the other end does not answer like a Huawei router. */
export async function loginState(): Promise<{ loggedIn: boolean; passwordType: string } | null> {
  const d = await get('/api/user/state-login')
  const state = d ? tag(d, 'State') : ''
  return d && state ? { loggedIn: state === '0', passwordType: tag(d, 'password_type') } : null
}

/** Confirms we are talking to a Huawei API before anything is POSTed. */
async function verify() {
  const info = await sesTokInfo()
  if (!info) throw new Error(NOT_HUAWEI)
  return info
}

// Token handed out by the last POST; in memory only.
let nextToken = ''

/** An <error> reply from the router: the request was refused. */
export class RouterError extends Error {
  code: string
  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

function routerError(d: Document) {
  const code = tag(d, 'code')
  const hint = ERRORS[code] ?? (code === '100003' ? 'No rights: log in again.' : code === '100002' ? 'Not supported by this router.' : '')
  return new RouterError(code, `Router error ${code}${tag(d, 'message') ? `: ${tag(d, 'message')}` : ''}.${hint ? ` ${hint}` : ''}`)
}

/** Raw POST. Only login, logout and send() may call this. */
async function post(path: string, token: string, body: string): Promise<Document> {
  const r = await fetch(path, {
    method: 'POST', redirect: 'error', cache: 'no-store', signal: AbortSignal.timeout(20000),
    headers: { '__RequestVerificationToken': token, 'Content-Type': 'application/xml' },
    body: `<?xml version="1.0" encoding="UTF-8"?><request>${body}</request>`,
  })
  const d = parse(await r.text())
  if (d && tag(d, 'code')) throw routerError(d)
  if (!r.ok || d?.documentElement?.nodeName !== 'response') throw new Error('Unexpected reply from the router.')
  const h = r.headers.get('__RequestVerificationTokenone') ?? r.headers.get('__RequestVerificationToken') ?? ''
  nextToken = h.split('#')[0]
  return d
}

function expectOk(d: Document) {
  if (d.documentElement.textContent?.trim() !== 'OK') throw new Error('Unexpected reply from the router.')
}

const escapeXml = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

export async function login(username: string, password: string): Promise<void> {
  const first = await verify()
  setSessionCookie(first.session)
  const state = await loginState()
  if (!state) throw new Error(NOT_HUAWEI)
  if (state.loggedIn) return
  if (state.passwordType !== '4') {
    throw new Error(`Unsupported login type (${state.passwordType || 'not reported'}). This dashboard only supports password type 4.`)
  }
  // Fresh token right before the POST: tokens are single-use on some firmware.
  const info = await verify()
  setSessionCookie(info.session)
  expectOk(await post('/api/user/login', info.token,
    `<Username>${escapeXml(username)}</Username><Password>${passwordField(username, password, info.token)}</Password><password_type>4</password_type>`))
}

export async function logout(): Promise<void> {
  if (busy) throw new Error('A change is still in progress. Wait for it to finish before logging out.')
  if (!(await loginState())) throw new Error(NOT_HUAWEI)
  // Don't touch the cookie here: it belongs to the logged-in session.
  const token = nextToken || (await verify()).token
  nextToken = ''
  expectOk(await post('/api/user/logout', token, '<Logout>1</Logout>'))
}

// ---------------------------------------------------------------------------
// Router writes. send() is the single guarded path; it is not exported, so the
// app can only send the specific requests below (no reset, power off, etc.).

type WritePath = '/api/dialup/profiles' | '/api/dialup/mobile-dataswitch' | '/api/net/net-mode'
  | '/api/sms/sms-list' | '/api/sms/set-read' | '/api/sms/delete-sms' | '/api/device/control'

async function send(path: WritePath, body: string): Promise<Document> {
  const state = await loginState() // null unless the other end answers like a Huawei router
  if (!state) throw new Error(NOT_HUAWEI)
  if (!state.loggedIn) throw new Error('Log in first. Nothing was sent.')
  const info = await verify()
  const token = nextToken || info.token
  nextToken = '' // tokens are single-use on some firmware
  return post(path, token, body)
}

const write = async (path: WritePath, body: string) => expectOk(await send(path, body))

// One change at a time: tokens are single-use and a band change must not be disturbed.
let busy = false
async function exclusive<T>(job: () => Promise<T>): Promise<T> {
  if (busy) throw new Error('Another change is still in progress.')
  busy = true
  try { return await job() } finally { busy = false }
}

/** GET that throws the router's own error. */
export async function apiGet(path: string): Promise<Document> {
  const r = await fetch(path, { cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(8000) })
  const d = parse(await r.text())
  if (d?.documentElement?.nodeName === 'error') throw routerError(d)
  if (!r.ok || d?.documentElement?.nodeName !== 'response') throw new Error('No Huawei router is answering.')
  return d
}

const xml = (name: string, value: string) => `<${name}>${escapeXml(value)}</${name}>`
const AUTH_MODE = { none: '0', pap: '1', chap: '2' } as const // 0 = auto

const readProfiles = async () => {
  const d = await apiGet('/api/dialup/profiles')
  return { current: tag(d, 'CurrentProfile'), list: [...d.getElementsByTagName('Profile')] }
}
const child = (e: Element, t: string) => e.getElementsByTagName(t)[0]?.textContent ?? ''

/** Adds or updates the profile named `profile` and makes it the default. */
export function applyApn({ profile, apn, auth }: { profile: string; apn: string; auth: keyof typeof AUTH_MODE }) {
  return exclusive(async () => {
    const before = await readProfiles()
    const existing = before.list.find(p => child(p, 'Name') === profile && child(p, 'ReadOnly') !== '1')
    const template = existing ?? before.list.find(p => child(p, 'Index') === before.current) ?? before.list[0]
    if (!template || !template.getElementsByTagName('ApnName').length) {
      throw new Error('The router returned no profile to copy the structure from. Nothing was sent.')
    }
    const set: Record<string, string> = { Name: profile, ApnName: apn, ApnIsStatic: '1', AuthMode: AUTH_MODE[auth], IsValid: '1' }
    // A new profile must not inherit the template's credentials or static addresses.
    if (!existing) Object.assign(set, { Index: '', ReadOnly: '0', Username: '', Password: '', IpIsStatic: '0', IpAddress: '', DnsIsStatic: '0', PrimaryDns: '', SecondaryDns: '' })
    else if (auth === 'none') Object.assign(set, { Username: '', Password: '' })
    const fields = [...template.children].map(c => xml(c.nodeName, set[c.nodeName] ?? c.textContent ?? '')).join('')
    const setDefault = existing ? child(existing, 'Index') : before.current || '0'
    await write('/api/dialup/profiles',
      `<Delete>0</Delete>${xml('SetDefault', setDefault)}<Modify>${existing ? 2 : 1}</Modify><Profile>${fields}</Profile>`)
    if (existing) return
    // A new profile only gets its index from the router, so set the default in a second step.
    try {
      const known = new Set(before.list.map(p => child(p, 'Index')))
      const added = (await readProfiles()).list.find(p => !known.has(child(p, 'Index')) && child(p, 'Name') === profile)
      if (!added) throw new Error('The new profile is not in the list.')
      await write('/api/dialup/profiles', `<Delete>0</Delete>${xml('SetDefault', child(added, 'Index'))}<Modify>0</Modify>`)
    } catch (e) {
      throw new Error(`The profile was sent, but it was not set as default. ${e instanceof Error ? e.message : ''}`)
    }
  })
}

export const setMobileData = (on: boolean) =>
  exclusive(() => write('/api/dialup/mobile-dataswitch', `<dataswitch>${on ? 1 : 0}</dataswitch>`))

export const reboot = () => exclusive(() => write('/api/device/control', '<Control>1</Control>'))

export type Sms = { index: string; unread: boolean; phone: string; content: string; date: string }

/** Inbox, page 1. A POST, but it only reads. */
let pendingList: Promise<Sms[]> | null = null // share one request between concurrent callers
export function listSms(): Promise<Sms[]> {
  return pendingList ??= exclusive(async () => {
    const d = await send('/api/sms/sms-list',
      '<PageIndex>1</PageIndex><ReadCount>20</ReadCount><BoxType>1</BoxType><SortType>0</SortType><Ascending>0</Ascending><UnreadPreferred>0</UnreadPreferred>')
    return [...d.getElementsByTagName('Message')].map(m => ({
      index: child(m, 'Index'), unread: child(m, 'Smstat') === '0', phone: child(m, 'Phone'), content: child(m, 'Content'), date: child(m, 'Date'),
    }))
  }).finally(() => { pendingList = null })
}
export const markSmsRead = (index: string) => exclusive(() => write('/api/sms/set-read', xml('Index', index)))
export const deleteSms = (index: string) => exclusive(() => write('/api/sms/delete-sms', xml('Index', index)))

// --- LTE band with automatic restore ----------------------------------------
// Module-level so the watchdog and its status survive switching tabs.

export type BandJob = { running: boolean; message: string; failed: boolean }
let bandJob: BandJob = { running: false, message: '', failed: false }
const listeners = new Set<() => void>()
const report = (running: boolean, message: string, failed = false) => {
  bandJob = { running, message, failed }
  listeners.forEach(f => f())
}
export const getBandJob = () => bandJob
export const subscribeBandJob = (f: () => void) => { listeners.add(f); return () => { listeners.delete(f) } }

const sleep = (ms: number) => new Promise(r => setTimeout(r, ms))
const netModeBody = (mode: string, band: string, lte: string) => xml('NetworkMode', mode) + xml('NetworkBand', band) + xml('LTEBand', lte)

export function applyLteBand(mask: string, { timeoutMs = 60000, intervalMs = 3000, settleMs = 10000 } = {}) {
  return exclusive(async () => {
    const warn = (e: Event) => e.preventDefault() // closing the page would cancel the restore
    try {
      report(true, 'Reading current settings…')
      const d = await apiGet('/api/net/net-mode')
      const old = { mode: tag(d, 'NetworkMode'), band: tag(d, 'NetworkBand'), lte: tag(d, 'LTEBand') }
      if (!old.mode || !old.band || !old.lte) throw new Error('Could not read the current band settings. Nothing was sent.')
      const previous = `Previous values: mode ${old.mode}, band ${old.band}, LTE band ${old.lte}.`
      window.addEventListener('beforeunload', warn)
      try {
        await write('/api/net/net-mode', netModeBody(old.mode, old.band, mask))
      } catch (e) {
        if (e instanceof RouterError || (e instanceof Error && e.message.endsWith('Nothing was sent.'))) throw e
        // Lost reply: the change may have been applied, so keep watching.
      }
      const start = Date.now()
      let good = 0
      while (Date.now() - start < timeoutMs) {
        report(true, `Waiting for a connection… ${Math.ceil((timeoutMs - (Date.now() - start)) / 1000)} s until automatic restore.`)
        await sleep(intervalMs)
        const up = await apiGet('/api/monitoring/status').then(s => tag(s, 'ConnectionStatus') === '901', () => false)
        // Ignore the first seconds: the old connection can still be reported.
        good = up && Date.now() - start >= settleMs ? good + 1 : 0
        if (good >= 2) return report(false, `Connected with the new band setting. ${previous}`)
      }
      report(true, 'Not connected. Restoring the previous band settings…')
      const restore = () => write('/api/net/net-mode', netModeBody(old.mode, old.band, old.lte))
      try {
        await restore().catch(async () => { await sleep(intervalMs); await restore() }) // no password involved
      } catch (e) {
        throw new Error(`RESTORE FAILED. Set the band back in the router's own page. ${previous} ${e instanceof Error ? e.message : ''}`)
      }
      report(false, 'No connection within the time limit, so the previous band settings were restored.', true)
    } catch (e) {
      report(false, e instanceof Error ? e.message : 'Band change failed.', true)
    } finally {
      window.removeEventListener('beforeunload', warn)
    }
  })
}
