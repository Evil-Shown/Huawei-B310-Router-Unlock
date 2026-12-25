import { useRef, useState, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

/** A button that sends nothing until the dialog is confirmed. */
export function Confirm({ label, title, children, onConfirm, disabled, variant }: {
  label: string; title: string; children: ReactNode; onConfirm: () => void; disabled?: boolean; variant?: 'default' | 'outline'
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  return (
    <>
      <Button variant={variant} disabled={disabled} onClick={() => dialog.current?.showModal()}>{label}</Button>
      <dialog ref={dialog} aria-label={title} className="m-auto w-96 max-w-[90vw] bg-transparent backdrop:bg-black/50">
        <Card><CardHeader><CardTitle>{title}</CardTitle></CardHeader><CardContent className="space-y-3">
          <div className="text-sm">{children}</div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" autoFocus onClick={() => dialog.current?.close()}>Cancel</Button>
            <Button onClick={() => { dialog.current?.close(); onConfirm() }}>Confirm</Button>
          </div>
        </CardContent></Card>
      </dialog>
    </>
  )
}

/** Runs one action and keeps its outcome for display. Never retries. */
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [failed, setFailed] = useState(false)
  const run = async (job: () => Promise<unknown>, done = '') => {
    setBusy(true); setMessage(''); setFailed(false)
    try {
      await job()
      setMessage(done)
    } catch (e) {
      setFailed(true); setMessage(e instanceof Error ? e.message : 'The request failed.')
    } finally {
      setBusy(false)
    }
  }
  return { busy, message, failed, run }
}

export const Result = ({ message, failed }: { message: string; failed: boolean }) =>
  message ? <p role={failed ? 'alert' : 'status'} className={`text-sm ${failed ? 'text-bad' : 'text-good'}`}>{message}</p> : null
