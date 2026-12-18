import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import './styles/shell.css'
import './styles/auth.css'
import './styles/chat.css'
import './styles/admin.css'
import './styles/account.css'
import './styles/documents.css'
import './styles/memory.css'
import './styles/responsive.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
