import { Shield, Wifi } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

// Read-only views. Only GETs to this allowlist are ever sent (no writes anywhere in this file).
const ALLOWED = ['/api/security/firewall-switch', '/api/security/dmz', '/api/security/virtual-servers',
  '/api/wlan/basic-settings', '/api/wlan/host-list']

async function get(path: string): Promise<Document> {
  if (!ALLOWED.includes(path)) throw new Error('blocked endpoint')
  const r = await fetch(path, { cache: 'no-store' })
  const doc = new DOMParser().parseFromString(await r.text(), 'text/xml')
  if (!r.ok || doc.getElementsByTagName('parsererror').length || doc.getElementsByTagName('error').length) throw new Error('bad response')
  return doc
}
const tag = (d: Document | Element, t: string) => d.getElementsByTagName(t)[0]?.textContent ?? ''

function useApi<T>(load: () => Promise<T>, demo: T) {
  const [data, setData] = useState<T>(demo)
  const [isDemo, setIsDemo] = useState(true)
  useEffect(() => {
    let live = true
    load().then(d => { if (live) { setData(d); setIsDemo(false) } }).catch(() => {})
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return { data, isDemo }
}

const Row = ({ k, v }: { k: string; v: string }) => (
  <div className="flex justify-between border-b border-border py-1.5 last:border-0">
    <span className="text-muted-foreground">{k}</span><span>{v}</span>
  </div>
)

type Rule = { name: string; proto: string; ext: string; int: string; ip: string }
type Fw = { on: boolean; dmz: string; rules: Rule[] }

export function Firewall() {
  const { data, isDemo } = useApi<Fw>(async () => {
    const [sw, dmz, vs] = await Promise.all([get('/api/security/firewall-switch'), get('/api/security/dmz'), get('/api/security/virtual-servers')])
    const rules = [...vs.getElementsByTagName('Server')].map(s => ({
      name: tag(s, 'VirtualServerName'), proto: tag(s, 'VirtualServerProtocol'),
      ext: tag(s, 'VirtualServerRemotePort'), int: tag(s, 'VirtualServerLanPort'), ip: tag(s, 'VirtualServerIPAddress'),
    }))
    return { on: tag(sw, 'FirewallMainSwitch') === '1', dmz: tag(dmz, 'DmzStatus') === '1' ? tag(dmz, 'DmzIPAddress') : 'Off', rules }
  }, {
    on: true, dmz: 'Off',
    rules: [{ name: 'Web server', proto: 'TCP', ext: '8080', int: '80', ip: '192.168.8.50' }, { name: 'Game console', proto: 'UDP', ext: '3074', int: '3074', ip: '192.168.8.61' }],
  })
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card><CardHeader><CardTitle>Firewall</CardTitle></CardHeader><CardContent>
        <div className="flex items-center gap-2 text-2xl font-semibold"><Shield className="h-5 w-5 text-primary" />{data.on ? 'On' : 'Off'}</div>
        <Row k="DMZ host" v={data.dmz} />
        {isDemo && <Badge className="mt-3">demo data</Badge>}
      </CardContent></Card>
      <Card className="lg:col-span-2"><CardHeader><CardTitle>Port forwarding (virtual servers)</CardTitle></CardHeader><CardContent>
        {data.rules.length === 0 && <p className="text-sm text-muted-foreground">No rules.</p>}
        {data.rules.map(r => (
          <div key={r.name} className="grid grid-cols-5 gap-2 border-b border-border py-1.5 text-sm last:border-0">
            <span className="font-medium">{r.name}</span><span className="text-muted-foreground">{r.proto}</span>
            <span>{r.ext} → {r.int}</span><span className="col-span-2 text-right">{r.ip}</span>
          </div>))}
      </CardContent></Card>
    </div>
  )
}

type Host = { name: string; ip: string; mac: string }
type Wl = { ssid: string; channel: string; auth: string; hosts: Host[] }

export function Wlan() {
  const { data, isDemo } = useApi<Wl>(async () => {
    const [b, h] = await Promise.all([get('/api/wlan/basic-settings'), get('/api/wlan/host-list')])
    return {
      ssid: tag(b, 'WifiSsid'), channel: tag(b, 'WifiChannel') || 'Auto', auth: tag(b, 'WifiAuthmode'),
      hosts: [...h.getElementsByTagName('Host')].map(x => ({ name: tag(x, 'HostName') || 'Unknown', ip: tag(x, 'IpAddress'), mac: tag(x, 'MacAddress') })),
    }
  }, {
    ssid: 'HUAWEI-B310-demo', channel: 'Auto', auth: 'WPA2-PSK',
    hosts: [{ name: 'Laptop', ip: '192.168.8.101', mac: 'AA:BB:CC:00:11:22' }, { name: 'Phone', ip: '192.168.8.102', mac: 'AA:BB:CC:00:11:33' }],
  })
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card><CardHeader><CardTitle>Wi-Fi</CardTitle></CardHeader><CardContent>
        <div className="flex items-center gap-2 text-2xl font-semibold"><Wifi className="h-5 w-5 text-primary" />{data.ssid}</div>
        <Row k="Channel" v={data.channel} /><Row k="Security" v={data.auth} />
        {isDemo && <Badge className="mt-3">demo data</Badge>}
      </CardContent></Card>
      <Card className="lg:col-span-2"><CardHeader><CardTitle>Connected devices</CardTitle></CardHeader><CardContent>
        {data.hosts.map(h => (
          <div key={h.mac} className="grid grid-cols-3 gap-2 border-b border-border py-1.5 text-sm last:border-0">
            <span className="font-medium">{h.name}</span><span>{h.ip}</span><span className="text-right text-muted-foreground">{h.mac}</span>
          </div>))}
      </CardContent></Card>
    </div>
  )
}
