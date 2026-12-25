import { LogIn, LogOut } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { login, loginState, logout } from '@/lib/huawei'

const field = 'h-9 w-full rounded-lg border border-border bg-background px-3 text-sm outline-none focus-visible:border-primary'

export default function Login({ loggedIn, onChange }: { loggedIn: boolean; onChange: (v: boolean) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [username, setUsername] = useState('admin')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // Pick up a session that survived a page reload (GET only).
  useEffect(() => { loginState().then(s => { if (s?.loggedIn) onChange(true) }) }, [onChange])

  const open = () => { setError(''); setPassword(''); dialog.current?.showModal() }
  const close = () => dialog.current?.close()

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      await login(username, password)
      onChange(true); close()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed.')
    } finally {
      setPassword(''); setBusy(false)
    }
  }

  const signOut = async () => {
    setBusy(true)
    try {
      await logout()
      onChange(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Logout failed.')
      dialog.current?.showModal()
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="outline" onClick={loggedIn ? signOut : open} disabled={busy}>
        {loggedIn ? <LogOut className="h-4 w-4" /> : <LogIn className="h-4 w-4" />}{loggedIn ? 'Log out' : 'Log in'}
      </Button>
      <dialog ref={dialog} onClose={() => setPassword('')} aria-label="router login" className="m-auto w-80 bg-transparent backdrop:bg-black/50">
        <Card><CardHeader><CardTitle>Router login</CardTitle></CardHeader><CardContent>
          {loggedIn ? (
            <div className="space-y-3">
              <p role="alert" className="text-sm text-bad">{error}</p>
              <Button variant="outline" onClick={close}>Close</Button>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-3">
              <label className="block text-sm"><span className="text-muted-foreground">Username</span>
                <input className={field} value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" required /></label>
              <label className="block text-sm"><span className="text-muted-foreground">Password</span>
                <input className={field} type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="off" autoFocus required /></label>
              {error && <p role="alert" className="text-sm text-bad">{error}</p>}
              <div className="flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={close}>Cancel</Button>
                <Button type="submit" disabled={busy}>{busy ? 'Checking…' : 'Log in'}</Button>
              </div>
            </form>
          )}
        </CardContent></Card>
      </dialog>
    </>
  )
}
