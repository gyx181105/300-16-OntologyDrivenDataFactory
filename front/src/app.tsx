
import { Database, ArrowRight } from "lucide-react"

export default function App() {
  return (
    <main className="min-h-screen bg-background text-foreground">
      <div className="flex min-h-screen items-center justify-center px-6">
        <section className="w-full max-w-md">

          {/* Application Identity */}
          <div className="mb-10 flex items-center gap-3">
            <div className="flex size-10 items-center justify-center rounded-lg bg-foreground text-background">
              <Database size={20} strokeWidth={1.5} />
            </div>

            <div>
              <div className="text-lg font-semibold tracking-tight">
                ODGE
              </div>

              <div className="text-xs text-muted-foreground">
                Data Factory
              </div>
            </div>
          </div>

          {/* Application Introduction */}
          <div className="space-y-4">
            <div className="text-xs font-medium uppercase tracking-widest text-muted-foreground">
              Ontology-Driven Governance Engine
            </div>

            <h1 className="text-3xl font-semibold tracking-tight">
              Intelligent Data Workspace
            </h1>

            <p className="text-sm leading-relaxed text-muted-foreground">
              本体驱动的智能数据治理与高质量数据集生产平台。
            </p>
          </div>

          {/* Engine Pipeline */}
          <div className="mt-8 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <span>Data</span>
            <ArrowRight size={12} aria-hidden="true" />
            <span>Semantics</span>
            <ArrowRight size={12} aria-hidden="true" />
            <span>Ontology</span>
            <ArrowRight size={12} aria-hidden="true" />
            <span>Governance</span>
          </div>

          {/* Application Status */}
          <div className="mt-10 border-t border-border pt-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="size-2 rounded-full bg-emerald-500" />
                <span className="text-xs text-muted-foreground">
                  Frontend initialized
                </span>
              </div>

              <span className="font-mono text-xs text-muted-foreground">
                v0.1.0
              </span>
            </div>
          </div>

        </section>
      </div>
    </main>
  )
}
