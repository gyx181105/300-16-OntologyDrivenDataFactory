import { RouterProvider } from "react-router-dom"
import { AppProviders } from "@/app/providers"
import { ThemeProvider } from "@/app/theme-provider"
import { router } from "@/app/router"

export default function App() {
  return (
    <ThemeProvider>
      <AppProviders>
        <RouterProvider router={router} />
      </AppProviders>
    </ThemeProvider>
  )
}
