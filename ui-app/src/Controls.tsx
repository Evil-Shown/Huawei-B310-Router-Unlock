import { useEffect, useState, useSyncExternalStore } from 'react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Confirm, Result, useAction } from '@/components/ui/confirm'
import { apiGet, applyLteBand, getBandJob, reboot, setMobileData, subscribeBandJob } from '@/lib/huawei'

type Props = { loggedIn: boolean }
const tag = (d: Document | Element, t: string) => d.getElementsByTagName(t)[0]?.textContent ?? ''
const loginHint = <p className="text-xs text-muted-foreground">Log in to make changes.</p>

export function MobileData({ loggedIn }: Props) {
  const [on, setOn] = useState<boolean | null>(null) // null = not readable (demo)
  const action = useAction()
  const load = () => apiGet('/api/dialup/mobile-dataswitch').then(d => setOn(tag(d, 'dataswitch') === '1'), () => setOn(null))
  useEffect(() => { load() }, [])
  const set = (next: boolean) => action.run(async () => { await setMobileData(next); await load() }, `Mobile data ${next ? 'connect' : 'disconnect'} accepted.`)
  return (
    <Card>
      <CardHeader className="flex items-center justify-between"><CardTitle>Mobile data</CardTitle>{on === null && <Badge>demo data</Badge>}</CardHeader>
      <CardContent className="space-y-3">
        <div className="text-2xl font-semibold">{on === false ? 'Off' : 'On'}</div>
        <div className="flex gap-2">
          <Confirm label="Connect" title="Connect mobile data?" disabled={!loggedIn || action.busy} onConfirm={() => set(true)}>
            The router will turn mobile data on. This may use your data allowance.
          </Confirm>
          <Confirm label="Disconnect" variant="outline" title="Disconnect mobile data?" disabled={!loggedIn || action.busy} onConfirm={() => set(false)}>
            Everyone on this router loses internet until you connect again. This page stays reachable.
          </Confirm>
        </div>
        <Result {...action} />
        {!loggedIn && loginHint}
      </CardContent>
    </Card>
  )
}

type Band = { name: string; value: string }
const DEMO_BANDS: Band[] = [{ name: 'LTE B3', value: '4' }, { name: 'LTE B40', value: '8000000000' }]
const mask = (bands: string[]) => bands.reduce((m, v) => m | BigInt(`0x${v}`), BigInt(0)).toString(16).toUpperCase()

export function LteBand({ loggedIn }: Props) {
  const [data, setData] = useState<{ bands: Band[]; current: string } | null>(null)
  const [picked, setPicked] = useState<string[]>([])
  const job = useSyncExternalStore(subscribeBandJob, getBandJob)
  const action = useAction()
  useEffect(() => {
    if (job.running) return
    Promise.all([apiGet('/api/net/net-mode-list'), apiGet('/api/net/net-mode')]).then(([list, mode]) => {
      const bands = [...list.querySelectorAll('LTEBandList > LTEBand')]
        .map(b => ({ name: tag(b, 'Name'), value: tag(b, 'Value') }))
        .filter(b => /^[0-9a-f]+$/i.test(b.value))
      setData(bands.length ? { bands, current: tag(mode, 'LTEBand') } : null)
    }, () => setData(null))
  }, [job.running])
  const bands = data?.bands ?? DEMO_BANDS
  const chosen = bands.filter(b => picked.includes(b.value))
  return (
    <Card>
      <CardHeader className="flex items-center justify-between"><CardTitle>LTE band</CardTitle>{!data && <Badge>demo data</Badge>}</CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">Current mask: {data?.current ?? '800000004'}</p>
        {bands.map(b => (
          <label key={b.value} className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={picked.includes(b.value)}
              onChange={e => setPicked(p => e.target.checked ? [...p, b.value] : p.filter(v => v !== b.value))} />
            {b.name}
          </label>
        ))}
        <Confirm label="Apply band" title="Change LTE band?" disabled={!loggedIn || !data || !chosen.length || job.running || action.busy}
          onConfirm={() => action.run(() => applyLteBand(mask(chosen.map(b => b.value))))}>
          Lock to: {chosen.map(b => b.name).join(', ')}. If your tower does not offer it, you lose internet. The previous setting is restored
          automatically if not connected within 60 seconds. Keep this page open and stay connected to the router until it finishes.
        </Confirm>
        <Result message={job.message} failed={job.failed} />
        <Result {...action} />
        {!loggedIn && loginHint}
      </CardContent>
    </Card>
  )
}

export function Reboot({ loggedIn }: Props) {
  const action = useAction()
  return (
    <Card><CardHeader><CardTitle>Reboot</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        <Confirm label="Reboot router" title="Reboot the router?" disabled={!loggedIn || action.busy}
          onConfirm={() => action.run(reboot, 'Reboot accepted. The router will be back in a minute or two; log in again then.')}>
          Internet and Wi-Fi will be down for a minute or two.
        </Confirm>
        <Result {...action} />
        {!loggedIn && loginHint}
      </CardContent></Card>
  )
}
