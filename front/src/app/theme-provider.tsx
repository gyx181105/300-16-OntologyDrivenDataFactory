
import {
      createContext,
      useContext,
      useEffect,
      useLayoutEffect,
      useState,
      type ReactNode,
    } from "react"
    
    // ==================================================
    // Theme Types
    // ==================================================
    
    export type Theme = "light" | "dark" | "system"
    
    export type ResolvedTheme = "light" | "dark"
    
    interface ThemeProviderProps {
      children: ReactNode
      defaultTheme?: Theme
      storageKey?: string
    }
    
    interface ThemeProviderState {
      theme: Theme
      resolvedTheme: ResolvedTheme
      setTheme: (theme: Theme) => void
    }
    
    // ==================================================
    // Constants
    // ==================================================
    
    const DEFAULT_STORAGE_KEY = "odge-ui-theme"
    
    const SYSTEM_THEME_QUERY = "(prefers-color-scheme: dark)"
    
    const ThemeContext =
      createContext<ThemeProviderState | undefined>(undefined)
    
    // ==================================================
    // Theme Utilities
    // ==================================================
    
    function isValidTheme(value: unknown): value is Theme {
      return (
        value === "light" ||
        value === "dark" ||
        value === "system"
      )
    }
    
    function getSystemTheme(): ResolvedTheme {
      if (typeof window === "undefined") {
        return "light"
      }
    
      return window.matchMedia(SYSTEM_THEME_QUERY).matches
        ? "dark"
        : "light"
    }
    
    function getStoredTheme(
      storageKey: string,
      defaultTheme: Theme
    ): Theme {
      if (typeof window === "undefined") {
        return defaultTheme
      }
    
      try {
        const storedTheme =
          window.localStorage.getItem(storageKey)
    
        return isValidTheme(storedTheme)
          ? storedTheme
          : defaultTheme
      } catch {
        return defaultTheme
      }
    }
    
    function persistTheme(
      storageKey: string,
      theme: Theme
    ): void {
      try {
        window.localStorage.setItem(storageKey, theme)
      } catch {
        // Theme remains available in memory when
        // browser storage is unavailable.
      }
    }
    
    // ==================================================
    // Theme Provider
    // ==================================================
    
    export function ThemeProvider({
      children,
      defaultTheme = "system",
      storageKey = DEFAULT_STORAGE_KEY,
    }: ThemeProviderProps) {
      const [theme, setThemeState] = useState<Theme>(() =>
        getStoredTheme(storageKey, defaultTheme)
      )
    
      const [systemTheme, setSystemTheme] =
        useState<ResolvedTheme>(getSystemTheme)
    
      const resolvedTheme: ResolvedTheme =
        theme === "system" ? systemTheme : theme
    
      // ------------------------------------------------
      // Apply Theme to Document
      // ------------------------------------------------
    
      useLayoutEffect(() => {
        const root = document.documentElement
    
        root.classList.remove("light", "dark")
        root.classList.add(resolvedTheme)
    
        root.style.colorScheme = resolvedTheme
    
        const themeColor = document.querySelector(
          'meta[name="theme-color"]'
        )
    
        themeColor?.setAttribute(
          "content",
          resolvedTheme === "dark"
            ? "#141416"
            : "#ffffff"
        )
      }, [resolvedTheme])
    
      // ------------------------------------------------
      // Listen for System Theme Changes
      // ------------------------------------------------
    
      useEffect(() => {
        const mediaQuery =
          window.matchMedia(SYSTEM_THEME_QUERY)
    
        function handleSystemThemeChange(
          event: MediaQueryListEvent
        ) {
          setSystemTheme(event.matches ? "dark" : "light")
        }
    
        mediaQuery.addEventListener(
          "change",
          handleSystemThemeChange
        )
    
        setSystemTheme(
          mediaQuery.matches ? "dark" : "light"
        )
    
        return () => {
          mediaQuery.removeEventListener(
            "change",
            handleSystemThemeChange
          )
        }
      }, [])
    
      // ------------------------------------------------
      // Synchronize Theme Across Browser Tabs
      // ------------------------------------------------
    
      useEffect(() => {
        function handleStorageChange(event: StorageEvent) {
          if (event.key !== storageKey && event.key !== null) {
            return
          }
    
          setThemeState(
            isValidTheme(event.newValue)
              ? event.newValue
              : defaultTheme
          )
        }
    
        window.addEventListener(
          "storage",
          handleStorageChange
        )
    
        return () => {
          window.removeEventListener(
            "storage",
            handleStorageChange
          )
        }
      }, [storageKey, defaultTheme])
    
      // ------------------------------------------------
      // Public Theme API
      // ------------------------------------------------
    
      function setTheme(nextTheme: Theme): void {
        if (!isValidTheme(nextTheme)) {
          return
        }
    
        setThemeState(nextTheme)
        persistTheme(storageKey, nextTheme)
      }
    
      const value: ThemeProviderState = {
        theme,
        resolvedTheme,
        setTheme,
      }
    
      return (
        <ThemeContext.Provider value={value}>
          {children}
        </ThemeContext.Provider>
      )
    }
    
    // ==================================================
    // Theme Hook
    // ==================================================
    
    export function useTheme(): ThemeProviderState {
      const context = useContext(ThemeContext)
    
      if (context === undefined) {
        throw new Error(
          "[ODGE] useTheme must be used within a ThemeProvider."
        )
      }
    
      return context
    }
    