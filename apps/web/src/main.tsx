import '@fontsource-variable/mulish/wght.css'
import '@fontsource-variable/radio-canada-big/wght.css'
import '@fontsource-variable/spline-sans-mono/wght.css'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './app/App'
import './ui/styles.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
