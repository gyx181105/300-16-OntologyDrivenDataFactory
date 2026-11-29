
import { useState, type ReactNode } from "react"

import {
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query"

import { Toaster } from "sonner"
import { useTheme } from "@/app/theme-provider"

// ==================================================
// Application Provider Types
// ==================================================

interface AppProvidersProps {
  children: ReactNode
}

// ==================================================
// Query Client Configuration
// ==================================================

function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Data remains fresh for 30 seconds.
        staleTime: 30 * 1000,

        // Inactive queries remain cached for 5 minutes.
        gcTime: 5 * 60 * 1000,

        // Retry failed queries once.
        retry: 1,

        retryDelay: (attemptIndex) =>
          Math.min(
            1000 * 2 ** attemptIndex,
            10_000
          ),

        // Avoid unexpected requests when switching tabs.
        refetchOnWindowFocus: false,

        // Refresh stale data after reconnecting.
        refetchOnReconnect: true,

        // Refresh stale data when components mount.
        refetchOnMount: true,

        networkMode: "online",
      },

      mutations: {
        // Never automatically retry write operations.
        retry: false,

        networkMode: "online",
      },
    },
  })
}

// ==================================================
// Application Providers
// ==================================================

export function AppProviders({
  children,
}: AppProvidersProps) {
  const [queryClient] = useState(createQueryClient)
  const { resolvedTheme } = useTheme()

  return (
    <QueryClientProvider client={queryClient}>
      {children}

      <Toaster
        position="bottom-right"
        duration={4000}
        visibleToasts={4}
        closeButton
        richColors={false}
        expand={false}
        theme={resolvedTheme}
        toastOptions={{
          style: {
            background: "var(--popover)",
            color: "var(--popover-foreground)",
            border: "1px solid var(--border)",
            borderRadius: "var(--radius)",
            boxShadow: "var(--shadow-floating)",
          },
        }}
      />
    </QueryClientProvider>
  )
}
