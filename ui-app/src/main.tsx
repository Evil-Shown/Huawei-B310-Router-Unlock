import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import './index.css'
import { startSession } from './lib/huawei'

// Get a session cookie first (read-only GET) so the status reads aren't rejected; render either way.
startSession().catch(() => false).finally(() => {
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
})
