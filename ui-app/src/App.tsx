import { Moon, Sun, Wifi } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { LteBand, MobileData, Reboot } from './Controls'
import { SimLine, useSim } from './lib/sim'
import Login from './Login'
import { Firewall, Wlan } from './Network'
import { NetworkPage, SystemPage } from './Panels'
import Settings from './Settings'
import SmsPage from './Sms'

const TABS = ['dashboard', 'wlan', 'network', 'firewall', 'sms', 'system', 'settings'] as const

type Stats = {
  rsrp: number; rsrq: string; sinr: string; band: string; cell: string
  operator: string; network: string; users: string
  dl: number; ul: number; totalGB: number
}

// Huawei CurrentNetworkType codes (HiLink). 19 is LTE on the B310; others per the community API docs.
const NETWORK_TYPES: Record<string, string> = {
  '0': 'No service', '1': '2G (GSM)', '2': '2G (GPRS)', '3': '2G (EDGE)', '4': '3G (WCDMA)', '5': '3G (HSDPA)',
  '6': '3G (HSUPA)', '7': '3G (HSPA)', '9': '3G (HSPA+)', '19': '4G (LTE)', '101': '4G (LTE)',
}

const ALLOWED = ['/api/device/signal', '/api/monitoring/traffic-statistics', '/api/monitoring/status', '/api/net/current-plmn']
const MAX = 60

const tag = (d: Document, t: string) => d.getElementsByTagName(t)[0]?.textContent ?? ''
const num = (s: string) => parseFloat(s.replace(/[^\d.-]/g, '')) || 0

async function get(path: string): Promise<Document> {
  if (!ALLOWED.includes(path)) throw new Error('blocked endpoint') // read-only allowlist
  const r = await fetch(path, { cache: 'no-store' })
  const text = await r.text()
  const doc = new DOMParser().parseFromString(text, 'text/xml')
  if (!r.ok || doc.getElementsByTagName('parsererror').length || doc.getElementsByTagName('error').length) {
    throw new Error('not a Huawei API response')
  }
  return doc
}

async function fetchStats(): Promise<Stats> {
  const [sig, tr, st, plmn] = await Promise.all(ALLOWED.map(get))
  return {
    rsrp: num(tag(sig, 'rsrp')), rsrq: tag(sig, 'rsrq'), sinr: tag(sig, 'sinr'), band: tag(sig, 'band'), cell: tag(sig, 'cell_id'),
    operator: tag(plmn, 'FullName'), network: NETWORK_TYPES[tag(st, 'CurrentNetworkType')] ?? (tag(st, 'CurrentNetworkType') || '–'), users: tag(st, 'CurrentWifiUser'),
    dl: (num(tag(tr, 'CurrentDownloadRate')) * 8) / 1e6, ul: (num(tag(tr, 'CurrentUploadRate')) * 8) / 1e6,
    totalGB: (num(tag(tr, 'CurrentDownload')) + num(tag(tr, 'CurrentUpload'))) / 1e9,
  }
}

let t = 0
function demoStats(): Stats {
  t += 1
  return {
    rsrp: -92 + Math.round(Math.sin(t / 8) * 6), rsrq: '-10dB', sinr: '14dB', band: 'B3', cell: '48211907',
    operator: 'Demo Mobile', network: 'LTE', users: '3',
    dl: 38 + Math.sin(t / 3) * 22 + Math.random() * 6, ul: 9 + Math.sin(t / 5) * 4 + Math.random() * 2, totalGB: 1.2 + t * 0.004,
  }
}

function Signal({ rsrp }: { rsrp: number }) {
  const n = Math.max(0, Math.min(5, Math.round((rsrp + 120) / 8)))
  return (
    <div className="mt-3 flex h-7 items-end gap-1" aria-label={`signal ${n} of 5`}>
      {[1, 2, 3, 4, 5].map(i => (
        <i key={i} style={{ height: i * 5 + 3 }} className={`w-2 rounded-sm ${i <= n ? 'bg-primary' : 'bg-border'}`} />
      ))}
    </div>
  )
}

function Chart({ dl, ul }: { dl: number[]; ul: number[] }) {
  const W = 900, H = 120, max = Math.max(1, ...dl, ...ul)
  const path = (a: number[]) => a.map((v, i) => `${i ? 'L' : 'M'}${(i / (MAX - 1)) * W},${H - 6 - (v / max) * (H - 14)}`).join('')
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 h-28 w-full" preserveAspectRatio="none" role="img" aria-label="throughput chart">
      <path d={path(dl)} fill="none" strokeWidth="2.5" className="stroke-primary" vectorEffect="non-scaling-stroke" />
      <path d={path(ul)} fill="none" strokeWidth="2.5" className="stroke-good" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

export default function App() {
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark')
  const [s, setS] = useState<Stats | null>(null)
  const [tab, setTab] = useState<(typeof TABS)[number]>('dashboard')
  const [demo, setDemo] = useState(false)
  const [hist, setHist] = useState<{ dl: number[]; ul: number[] }>({ dl: [], ul: [] })

  const [loggedIn, setLoggedIn] = useState(false)

  const sim = useSim(loggedIn)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    let live = true
    const tick = async () => {
      let next: Stats
      try { next = await fetchStats(); if (live) setDemo(false) } catch { next = demoStats(); if (live) setDemo(true) }
      if (!live) return
      setS(next)
      setHist(h => ({ dl: [...h.dl, next.dl].slice(-MAX), ul: [...h.ul, next.ul].slice(-MAX) }))
    }
    tick()
    const id = setInterval(tick, 2000)
    return () => { live = false; clearInterval(id) }
  }, [])

  const rows: [string, string][] = s ? [['Operator', s.operator], ['Network', s.network], ['Band', s.band], ['Cell ID', s.cell],
    ['RSRQ', s.rsrq], ['SINR', s.sinr], ['Connected devices', s.users]] : []

  return (
    <div className="mx-auto max-w-4xl p-6">
      <header className="mb-6 flex items-center justify-between">
        <h1 className="flex items-center gap-2 text-xl font-semibold"><Wifi className="h-5 w-5 text-primary" /> B310 Control</h1>
        <div className="flex items-center gap-3">
          <Badge variant={demo ? 'default' : 'good'}>{demo ? 'demo data' : 'online'}</Badge>
          <Login loggedIn={loggedIn} onChange={setLoggedIn} />
          <Button variant="outline" size="icon" onClick={() => setDark(d => !d)} aria-label="toggle theme">
            {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>
        </div>
      </header>

      <nav className="mb-5 flex flex-wrap gap-2">
        {TABS.map(t => (
          <Button key={t} variant={tab === t ? 'default' : 'outline'} onClick={() => setTab(t)} className="capitalize">{t}</Button>
        ))}
      </nav>

      {sim.changed && (
        <div role="alert" className="mb-4 flex items-center justify-between gap-3 rounded-lg border border-primary bg-card px-4 py-3 text-sm">
          <span><strong>SIM changed:</strong> {sim.changed}. Check the APN in Settings.</span>
          <Button variant="outline" onClick={sim.dismiss}>Dismiss</Button>
        </div>
      )}

      {/* remount on login/logout so the pages refetch with the new session */}
      <div key={String(loggedIn)}>
      {tab === 'settings' ? <Settings sim={sim} loggedIn={loggedIn} /> : tab === 'firewall' ? <Firewall /> : tab === 'wlan' ? <Wlan /> : tab === 'network' ? <div className="space-y-4"><div className="grid gap-4 md:grid-cols-2"><MobileData loggedIn={loggedIn} /><LteBand loggedIn={loggedIn} /></div><NetworkPage /></div>
        : tab === 'system' ? <div className="space-y-4"><SystemPage /><Reboot loggedIn={loggedIn} /></div> : tab === 'sms' ? <SmsPage loggedIn={loggedIn} /> : <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="sm:col-span-2 lg:col-span-4"><CardHeader><CardTitle>Carrier</CardTitle></CardHeader>
          <CardContent><SimLine sim={sim} /></CardContent></Card>

        <Card><CardHeader><CardTitle>Signal</CardTitle></CardHeader><CardContent>
          <div className="text-3xl font-semibold">{s?.rsrp ?? '–'}<span className="ml-1 text-sm font-normal text-muted-foreground">dBm</span></div>
          <Signal rsrp={s?.rsrp ?? -120} /></CardContent></Card>
        <Card><CardHeader><CardTitle>Download</CardTitle></CardHeader><CardContent>
          <div className="text-3xl font-semibold">{s ? s.dl.toFixed(1) : '–'}<span className="ml-1 text-sm font-normal text-muted-foreground">Mbps</span></div></CardContent></Card>
        <Card><CardHeader><CardTitle>Upload</CardTitle></CardHeader><CardContent>
          <div className="text-3xl font-semibold">{s ? s.ul.toFixed(1) : '–'}<span className="ml-1 text-sm font-normal text-muted-foreground">Mbps</span></div></CardContent></Card>
        <Card><CardHeader><CardTitle>Session data</CardTitle></CardHeader><CardContent>
          <div className="text-3xl font-semibold">{s ? s.totalGB.toFixed(2) : '–'}<span className="ml-1 text-sm font-normal text-muted-foreground">GB</span></div></CardContent></Card>

        <Card className="sm:col-span-2 lg:col-span-4"><CardHeader><CardTitle>Throughput · last 2 min</CardTitle></CardHeader>
          <CardContent><Chart dl={hist.dl} ul={hist.ul} /></CardContent></Card>

        <Card className="sm:col-span-2 lg:col-span-4"><CardHeader><CardTitle>Link details</CardTitle></CardHeader><CardContent>
          {rows.filter(r => r[1]).map(([k, v]) => (
            <div key={k} className="flex justify-between border-b border-border py-1.5 last:border-0">
              <span className="text-muted-foreground">{k}</span><span>{v}</span>
            </div>))}
        </CardContent></Card>
      </div>}
      </div>
    </div>
  )
}
