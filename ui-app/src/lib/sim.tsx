import { useEffect, useRef, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { apiGet } from '@/lib/huawei'
import { CARRIERS } from '@/presets'

// network = the network the router is registered on (current-plmn).
// simCode = the SIM's own home network, the first 5 digits of the IMSI (needs login).
// They differ when the SIM is roaming or its operator rides another operator's network.
// code = what the app uses to preselect an APN preset: the SIM's own code when known.
export type Sim = { code: string; network: string; simCode: string; demo: boolean; changed: string; dismiss: () => void }

const tag = (d: Document, t: string) => d.getElementsByTagName(t)[0]?.textContent ?? ''
export const carrier = (code: string) => CARRIERS[code] ?? 'Unknown carrier'

async function readCodes(loggedIn: boolean) {
  const numeric = await apiGet('/api/net/current-plmn').then(d => tag(d, 'Numeric'), () => '')
  const network = /^\d{5,6}$/.test(numeric) ? numeric : ''
  const simCode = loggedIn ? await apiGet('/api/device/information').then(d => tag(d, 'Imsi').slice(0, 5), () => '') : ''
  return { network, simCode: /^\d{5}$/.test(simCode) ? simCode : '' }
}

export function useSim(loggedIn: boolean): Sim {
  const [codes, setCodes] = useState({ network: '', simCode: '' })
  const [changed, setChanged] = useState('')
  const last = useRef('')
  useEffect(() => {
    let live = true
    const poll = async () => {
      const next = await readCodes(loggedIn)
      if (!live) return
      setCodes(next)
      const key = next.simCode || next.network
      if (!key) return // keep the last real code across gaps, e.g. while the SIM is swapped
      if (last.current && last.current !== key) setChanged(`${carrier(last.current)} (${last.current}) → ${carrier(key)} (${key})`)
      last.current = key
    }
    poll()
    const id = setInterval(poll, 5000)
    return () => { live = false; clearInterval(id) }
  }, [loggedIn])
  const code = codes.simCode || codes.network
  return { code: code || '41301', network: codes.network, simCode: codes.simCode, demo: !code, changed, dismiss: () => setChanged('') }
}

export const SimLine = ({ sim }: { sim: Sim }) => {
  const differs = sim.simCode && sim.network && sim.simCode !== sim.network
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-sm text-muted-foreground">Connected network</span>
        <span className="text-2xl font-semibold">{sim.demo ? carrier(sim.code) : sim.network ? carrier(sim.network) : '–'}</span>
        <span className="text-sm text-muted-foreground">{sim.network && `MCC-MNC ${sim.network}`}</span>
        {sim.demo && <Badge>demo data</Badge>}
      </div>
      {!sim.demo && (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <span className="text-muted-foreground">SIM card</span>
          {sim.simCode
            ? <span className="font-medium">{carrier(sim.simCode)} <span className="font-normal text-muted-foreground">(IMSI {sim.simCode}…)</span></span>
            : <span className="text-muted-foreground">Log in to read the SIM's own carrier</span>}
        </div>
      )}
      {differs && <p className="text-xs text-muted-foreground">This SIM is on {carrier(sim.network)}'s network rather than its own, which happens when roaming or when an operator uses another operator's network.</p>}
    </div>
  )
}
