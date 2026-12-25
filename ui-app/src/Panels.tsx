import { useEffect, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

// Data-driven, read-only panels: each is one GET endpoint plus the XML tags to show.
type Field = { label: string; tag: string; demo: string; bytes?: boolean }
type Panel = { title: string; path: string; fields: Field[] }

const NETWORK: Panel[] = [
  { title: 'Mobile connection', path: '/api/dialup/connection', fields: [
    { label: 'Connect mode (0 auto, 1 manual)', tag: 'ConnectMode', demo: '0' },
    { label: 'Roaming auto-connect', tag: 'RoamAutoConnectEnable', demo: '0' },
    { label: 'Idle timeout (s)', tag: 'MaxIdelTime', demo: '0' }] },
  { title: 'Radio mode', path: '/api/net/net-mode', fields: [
    { label: 'Network mode', tag: 'NetworkMode', demo: '00' },
    { label: 'Network band (mask)', tag: 'NetworkBand', demo: '3FFFFFFF' },
    { label: 'LTE band (mask)', tag: 'LTEBand', demo: '800D5' }] },
  { title: 'LAN and DHCP', path: '/api/dhcp/settings', fields: [
    { label: 'Router IP', tag: 'DhcpIPAddress', demo: '192.168.8.1' },
    { label: 'Range start', tag: 'DhcpStartIPAddress', demo: '192.168.8.100' },
    { label: 'Range end', tag: 'DhcpEndIPAddress', demo: '192.168.8.200' },
    { label: 'Lease time (s)', tag: 'DhcpLeaseTime', demo: '86400' },
    { label: 'Primary DNS', tag: 'PrimaryDns', demo: '192.168.8.1' }] },
  { title: 'UPnP', path: '/api/security/upnp', fields: [{ label: 'Enabled (1 = yes)', tag: 'UpnpStatus', demo: '1' }] },
]

const SYSTEM: Panel[] = [
  { title: 'Device', path: '/api/device/information', fields: [
    { label: 'Model', tag: 'DeviceName', demo: 'B310s-927' },
    { label: 'Hardware', tag: 'HardwareVersion', demo: 'WL1B310TM' },
    { label: 'Software', tag: 'SoftwareVersion', demo: '21.333.01.00.393' },
    { label: 'Web UI', tag: 'WebUIVersion', demo: '17.100.09.00.03' },
    { label: 'WAN IP', tag: 'WanIPAddress', demo: '10.0.0.2' }] },
  { title: 'This month', path: '/api/monitoring/month_statistics', fields: [
    { label: 'Downloaded', tag: 'CurrentMonthDownload', demo: '12884901888', bytes: true },
    { label: 'Uploaded', tag: 'CurrentMonthUpload', demo: '2147483648', bytes: true }] },
  { title: 'Data limit', path: '/api/monitoring/start_date', fields: [
    { label: 'Cycle start day', tag: 'StartDay', demo: '1' },
    { label: 'Limit', tag: 'DataLimit', demo: '100GB' },
    { label: 'Warn at (%)', tag: 'MonthThreshold', demo: '90' }] },
  { title: 'SMS', path: '/api/sms/sms-count', fields: [
    { label: 'Unread', tag: 'LocalUnread', demo: '2' },
    { label: 'Inbox', tag: 'LocalInbox', demo: '14' },
    { label: 'Sent', tag: 'LocalOutbox', demo: '3' }] },
]

const ALLOWED = new Set([...NETWORK, ...SYSTEM].map(p => p.path))
const gb = (v: string) => `${(Number(v) / 1024 ** 3).toFixed(2)} GB`

function PanelCard({ p }: { p: Panel }) {
  const [vals, setVals] = useState<Record<string, string> | null>(null)
  useEffect(() => {
    let live = true
    if (!ALLOWED.has(p.path)) return
    fetch(p.path, { cache: 'no-store' }).then(r => r.text()).then(t => {
      const d = new DOMParser().parseFromString(t, 'text/xml')
      if (d.getElementsByTagName('parsererror').length || !d.getElementsByTagName('response').length) return
      if (live) setVals(Object.fromEntries(p.fields.map(f => [f.tag, d.getElementsByTagName(f.tag)[0]?.textContent ?? '–'])))
    }).catch(() => {})
    return () => { live = false }
  }, [p])
  return (
    <Card>
      <CardHeader className="flex items-center justify-between"><CardTitle>{p.title}</CardTitle>{!vals && <Badge>demo data</Badge>}</CardHeader>
      <CardContent>
        {p.fields.map(f => {
          const v = vals ? vals[f.tag] : f.demo
          return (
            <div key={f.tag} className="flex justify-between gap-4 border-b border-border py-1.5 text-sm last:border-0">
              <span className="text-muted-foreground">{f.label}</span><span>{f.bytes && v !== '–' ? gb(v) : v}</span>
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}

const Grid = ({ panels }: { panels: Panel[] }) => (
  <div className="grid gap-4 md:grid-cols-2">{panels.map(p => <PanelCard key={p.path} p={p} />)}</div>
)

export const NetworkPage = () => <Grid panels={NETWORK} />
export const SystemPage = () => <Grid panels={SYSTEM} />
