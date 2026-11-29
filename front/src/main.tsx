
import { StrictMode } from "react"
import { createRoot } from "react-dom/client"

import App from "@/app"

import "@/global.css"

// --------------------------------------------------
// Application Root
// --------------------------------------------------

const rootElement = document.getElementById("root")

if (!rootElement) {
  throw new Error(
    "[ODGE] Application root element was not found."
  )
}

// --------------------------------------------------
// Application Bootstrap
// --------------------------------------------------

const root = createRoot(rootElement)

root.render(
  <StrictMode>
    <App />
  </StrictMode>
)
