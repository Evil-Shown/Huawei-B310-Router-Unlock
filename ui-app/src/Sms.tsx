import { useCallback, useEffect, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Confirm, Result, useAction } from '@/components/ui/confirm'
import { deleteSms, listSms, markSmsRead, type Sms } from '@/lib/huawei'

const DEMO: Sms[] = [
  { index: 'demo1', unread: true, phone: 'DemoTel', content: 'Demo message: your data package is active.', date: '2026-01-02 09:30:00' },
  { index: 'demo2', unread: false, phone: '+94000000000', content: 'Demo message: hello.', date: '2026-01-01 18:00:00' },
]

export default function SmsPage({ loggedIn }: { loggedIn: boolean }) {
  const [list, setList] = useState<Sms[] | null>(null) // null = demo
  const action = useAction()
  const { run } = action
  const load = useCallback(async () => setList(await listSms()), [])
  useEffect(() => { if (loggedIn) run(load) }, [loggedIn]) // eslint-disable-line react-hooks/exhaustive-deps

  const shown = list ?? DEMO
  const change = (job: () => Promise<void>, done: string) => run(async () => { await job(); await load() }, done)
  return (
    <Card>
      <CardHeader className="flex items-center justify-between">
        <CardTitle>SMS inbox · newest 20</CardTitle>
        {list ? <Button variant="outline" disabled={action.busy} onClick={() => run(load)}>Refresh</Button> : <Badge>demo data</Badge>}
      </CardHeader>
      <CardContent>
        <Result {...action} />
        {!loggedIn && <p className="text-xs text-muted-foreground">Log in to read your messages.</p>}
        {list?.length === 0 && <p className="text-sm text-muted-foreground">No messages.</p>}
        {shown.map(m => (
          <div key={m.index} className="border-b border-border py-3 text-sm last:border-0">
            <div className="flex items-center gap-2">
              <span className="font-medium">{m.phone}</span>{m.unread && <Badge variant="good">unread</Badge>}
              <span className="ml-auto text-muted-foreground">{m.date}</span>
            </div>
            <p className="my-2 whitespace-pre-wrap break-words">{m.content}</p>
            <div className="flex gap-2">
              {m.unread && (
                <Confirm label="Mark read" variant="outline" title="Mark as read?" disabled={!list || action.busy}
                  onConfirm={() => change(() => markSmsRead(m.index), 'Marked as read.')}>Message from {m.phone}.</Confirm>
              )}
              <Confirm label="Delete" variant="outline" title="Delete message?" disabled={!list || action.busy}
                onConfirm={() => change(() => deleteSms(m.index), 'Message deleted.')}>
                The message from {m.phone} ({m.date}) will be <strong>permanently deleted</strong>. This cannot be undone.
              </Confirm>
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
