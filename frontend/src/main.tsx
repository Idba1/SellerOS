import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './app/App'
import './styles/index.css'
import { ToastProvider } from './components/Toast'

const root = document.getElementById('root')
if (!root) throw new Error('SellerOS root element is missing')

createRoot(root).render(<StrictMode><ToastProvider><App /></ToastProvider></StrictMode>)

