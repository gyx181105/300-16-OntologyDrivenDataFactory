const prefix = (import.meta.env.VITE_API_PREFIX || "/api/v1").replace(/\/+$/, "")
if (!/^\/(?!\/)[a-zA-Z0-9/_-]+$/.test(prefix)) throw new Error("Invalid API prefix")
export const env = Object.freeze({ apiPrefix: prefix, requestTimeout: 30_000, uploadTimeout: 1_800_000 })
