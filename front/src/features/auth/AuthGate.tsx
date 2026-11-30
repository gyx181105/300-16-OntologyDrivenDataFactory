import { ApiError } from "@/api/errors"
import { useEffect, useState, createContext, useContext, type ReactNode, type FormEvent } from "react"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { useQueryClient } from "@tanstack/react-query"

type User = { id: string; username: string; role: string }

const AuthContext = createContext<User | null>(null)
export const useAuth = () => useContext(AuthContext)

export function AuthGate({ children }: { children: ReactNode }) {
  const [registering, setRegistering] = useState(false)
  const [manage, setManage] = useState(false)
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const cache = useQueryClient()

  useEffect(() => {
    let active = true
    void apiClient
      .get<User>("/auth/me")
      .then((r) => {
        if (active) setUser(r.data)
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function login(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError("")
    try {
      if (registering) {
        await apiClient.post("/auth/register", { username, password })
        setRegistering(false)
        setError("注册成功，请登录。")
        return
      }
      const r = await apiClient.post<User>("/auth/login", { username, password })
      cache.clear()
      setUser(r.data)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? `${err.status ? `HTTP ${err.status} · ` : ""}${err.status === 401 ? "用户名或密码错误" : err.message}${err.requestId ? ` · 请求编号 ${err.requestId}` : ""}`
          : "请求处理失败，请检查浏览器 Network"
      )
    } finally {
      setBusy(false)
      setPassword("")
    }
  }

  async function logout() {
    setBusy(true)
    try {
      await apiClient.post("/auth/logout")
      cache.clear()
      setUser(null)
      setManage(false)
    } catch {
      setError("退出失败，请重试。")
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="p-8">正在检查登录状态…</div>

  if (!user) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-background p-6">
        <form onSubmit={login} className="w-full max-w-sm space-y-4 rounded-lg border p-8">
          <h1 className="text-2xl font-semibold">ODGE</h1>
          <p className="text-sm text-muted-foreground">
            {registering ? "注册账户" : "登录治理工作空间"}
          </p>
          <label className="block text-sm">
            用户名
            <input
              required
              autoComplete="username"
              className="mt-1 w-full rounded border bg-background p-2"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </label>
          <label className="block text-sm">
            密码
            <input
              required
              type="password"
              autoComplete={registering ? "new-password" : "current-password"}
              className="mt-1 w-full rounded border bg-background p-2"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <Button className="w-full" type="submit" disabled={busy}>
            {registering ? "注册" : "登录"}
          </Button>
          <Button
            type="button"
            variant="outline"
            className="w-full"
            onClick={() => {
              setRegistering(!registering)
              setError("")
            }}
          >
            {registering ? "返回登录" : "注册新账户"}
          </Button>
        </form>
      </main>
    )
  }

  return (
    <AuthContext.Provider value={user}>
      <AuthActionsContext.Provider
        value={{
          busy,
          error,
          manage,
          setManage,
          logout,
        }}
      >
        {user.role === "pending" ? (
          <main className="p-8">账户已注册，等待管理员分配权限。分配后请重新登录。</main>
        ) : manage && user.role === "admin" ? (
          <UserManagement actor={user.id} onBack={() => setManage(false)} />
        ) : (
          children
        )}
      </AuthActionsContext.Provider>
    </AuthContext.Provider>
  )
}

type AuthActions = {
  busy: boolean
  error: string
  manage: boolean
  setManage: (value: boolean) => void
  logout: () => Promise<void>
}

const AuthActionsContext = createContext<AuthActions | null>(null)
export const useAuthActions = () => useContext(AuthActionsContext)

function UserManagement({ actor, onBack }: { actor: string; onBack: () => void }) {
  const [users, setUsers] = useState<User[]>([])
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function refresh() {
    try {
      setUsers((await apiClient.get<User[]>("/auth/users")).data)
    } catch {
      setError("无法读取用户列表")
    }
  }

  useEffect(() => {
    void refresh()
  }, [])

  async function assign(id: string, role: string) {
    setBusy(true)
    setError("")
    try {
      await apiClient.patch("/auth/users/" + encodeURIComponent(id) + "/role", { role })
      await refresh()
    } catch {
      setError("权限更新失败")
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="mx-auto max-w-3xl space-y-4 p-8">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-xl font-semibold">用户与权限管理</h1>
        <Button variant="outline" onClick={onBack}>
          返回工作区
        </Button>
      </div>
      <Button variant="outline" onClick={() => void refresh()}>
        刷新
      </Button>
      {error && <p role="alert">{error}</p>}
      <table className="w-full text-sm">
        <thead>
          <tr>
            <th className="text-left">用户名</th>
            <th className="text-left">角色</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id} className="border-b">
              <td className="p-3">{u.username}</td>
              <td>
                <select
                  className="rounded border bg-background p-2"
                  value={u.role}
                  disabled={busy || u.id === actor}
                  onChange={(e) => void assign(u.id, e.target.value)}
                >
                  <option value="pending">待授权</option>
                  <option value="operator">操作员</option>
                  <option value="reviewer">审核员</option>
                  <option value="admin">管理员</option>
                </select>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  )
}
