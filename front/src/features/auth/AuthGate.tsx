import { useEffect, useState, createContext, useContext, type ReactNode, type FormEvent } from "react"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { useQueryClient } from "@tanstack/react-query"
type User = {id:string;username:string;role:string}
const AuthContext = createContext<User|null>(null)
export const useAuth = () => useContext(AuthContext)
export function AuthGate({children}:{children:ReactNode}){
 const [user,setUser]=useState<User|null>(null)
 const [loading,setLoading]=useState(true)
 const [username,setUsername]=useState("")
 const [password,setPassword]=useState("")
 const [error,setError]=useState("")
 const [busy,setBusy]=useState(false)
 const cache=useQueryClient()
 useEffect(()=>{let active=true;void apiClient.get<User>("/auth/me").then(r=>{if(active)setUser(r.data)}).catch(()=>{}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[])
 async function login(e:FormEvent){e.preventDefault();setBusy(true);setError("");try{const r=await apiClient.post<User>("/auth/login",{username,password});cache.clear();setUser(r.data)}catch{setError("登录失败，请检查账户、密码或后端连接。")}finally{setBusy(false);setPassword("")}}
 async function logout(){setBusy(true);try{await apiClient.post("/auth/logout");cache.clear();setUser(null)}catch{setError("退出失败，请重试。")}finally{setBusy(false)}}
 if(loading)return <div className="p-8">正在检查登录状态…</div>
 if(!user)return <main className="flex min-h-screen items-center justify-center bg-background p-6"><form onSubmit={login} className="w-full max-w-sm space-y-4 rounded-lg border p-8"><h1 className="text-2xl font-semibold">ODGE</h1><p className="text-sm text-muted-foreground">登录治理工作空间</p><label className="block text-sm">用户名<input required autoComplete="username" className="mt-1 w-full rounded border bg-background p-2" value={username} onChange={e=>setUsername(e.target.value)}/></label><label className="block text-sm">密码<input required type="password" autoComplete="current-password" className="mt-1 w-full rounded border bg-background p-2" value={password} onChange={e=>setPassword(e.target.value)}/></label>{error&&<p role="alert">{error}</p>}<Button className="w-full" type="submit" disabled={busy}>登录</Button></form></main>
 return <AuthContext.Provider value={user}><div className="fixed bottom-8 right-4 z-50 flex items-center gap-2 rounded border bg-background p-2 text-xs">{user.username} · {user.role}<Button size="sm" disabled={busy} onClick={()=>void logout()}>退出</Button>{error&&<span role="alert">{error}</span>}</div>{children}</AuthContext.Provider>
}
