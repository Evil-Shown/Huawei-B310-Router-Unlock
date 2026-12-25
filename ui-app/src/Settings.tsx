import { Check, Copy } from 'lucide-react'
import { useState } from 'react'
import { Confirm, Result, useAction } from '@/components/ui/confirm'
import { applyApn } from '@/lib/huawei'
import { SimLine, type Sim } from '@/lib/sim'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { PRESETS, type Preset } from '@/presets'

const field = 'h-9 w-full rounded-lg border border-border bg-background px-3 text-sm outline-none focus-visible:border-primary'

export default function Settings({ sim, loggedIn }: { sim: Sim; loggedIn: boolean }) {
  // First preset of the detected carrier. Demo detection never preselects.
  const match = sim.demo ? undefined : PRESETS.find(p => p.mccmnc === sim.code)
  const [sel, setSel] = useState<Preset>(match ?? PRESETS[0])
  const [form, setForm] = useState<Preset>(match ?? PRESETS[0])
  const [seen, setSeen] = useState(match?.mccmnc)
  if (match && match.mccmnc !== seen) { setSeen(match.mccmnc); setSel(match); setForm(match) }
  const action = useAction()
  const [copied, setCopied] = useState(false)

  const pick = (p: Preset) => { setSel(p); setForm(p) }
  const copy = async () => {
    await navigator.clipboard.writeText(`Profile: ${form.profile}\nAPN: ${form.apn}\nAuth: ${form.auth}`)
    setCopied(true); setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className="grid gap-4 lg:grid-cols-5">
      <Card className="lg:col-span-5"><CardHeader><CardTitle>Carrier</CardTitle></CardHeader>
        <CardContent><SimLine sim={sim} />
          {match && <p className="mt-1 text-xs text-muted-foreground">The matching preset is preselected. Dialog has separate postpaid and prepaid presets; pick the one for your plan.</p>}
        </CardContent></Card>
      <Card className="lg:col-span-2"><CardHeader><CardTitle>Provider presets</CardTitle></CardHeader>
        <CardContent className="space-y-2">
          {PRESETS.map(p => (
            <button key={p.id} onClick={() => pick(p)}
              className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left text-sm transition-colors ${sel.id === p.id ? 'border-primary bg-background' : 'border-border hover:bg-background'}`}>
              <span>{p.name}</span>
              <Badge variant={p.source === 'official' ? 'good' : 'default'}>{p.source}</Badge>
            </button>
          ))}
        </CardContent></Card>

      <Card className="lg:col-span-3"><CardHeader><CardTitle>APN profile</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <label className="block text-sm"><span className="text-muted-foreground">Profile name</span>
            <input className={field} value={form.profile} onChange={e => setForm({ ...form, profile: e.target.value })} /></label>
          <label className="block text-sm"><span className="text-muted-foreground">APN</span>
            <input className={field} value={form.apn} onChange={e => setForm({ ...form, apn: e.target.value })} /></label>
          <label className="block text-sm"><span className="text-muted-foreground">Authentication</span>
            <select className={field} value={form.auth} onChange={e => setForm({ ...form, auth: e.target.value as Preset['auth'] })}>
              <option value="none">None</option><option value="pap">PAP</option><option value="chap">CHAP</option></select></label>
          <div className="text-sm text-muted-foreground">MCC-MNC: {sel.mccmnc}</div>
          {sel.note && <p className="rounded-lg border border-border p-3 text-sm text-muted-foreground">{sel.note}</p>}
          <div className="flex gap-2 pt-1">
            <Button variant="outline" onClick={copy}>{copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}{copied ? 'Copied' : 'Copy values'}</Button>
            <Confirm label="Apply to router" title="Apply APN profile?" disabled={!loggedIn || action.busy || !form.apn.trim() || !form.profile.trim()}
              onConfirm={() => action.run(() => applyApn(form), 'Profile saved and set as default.')}>
              Profile “{form.profile}” with APN “{form.apn}” (auth: {form.auth}) will be added, or updated if it exists, and set as default. The internet connection may drop for a moment.
            </Confirm>
          </div>
          <Result {...action} />
          {!loggedIn && <p className="text-xs text-muted-foreground">Log in to apply. Not yet tested on a real B310: you can also copy the values into Dial-up &gt; Profile Management.</p>}
        </CardContent></Card>
    </div>
  )
}
