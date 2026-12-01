"use client";

import { useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, ChevronDown, ChevronRight, X } from "lucide-react";
import type { KgEdge, KgNode } from "./types";

export interface EntityPanelProps {
  node: KgNode;
  nodesById: Map<string, KgNode>;
  edges: KgEdge[];
  exiting?: boolean;
  onClose: () => void;
  onNavigate?: (entityId: string) => void;
  onFocusEdge?: (edgeId: string, otherId: string | null) => void;
}

type Dir = "out" | "in";

export function EntityPanel({
  node,
  nodesById,
  edges,
  exiting = false,
  onClose,
  onNavigate,
  onFocusEdge,
}: EntityPanelProps) {
  const [view, setView] = useState<"relations" | "history">("relations");
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});

  const facts = useMemo(() => {
    const out: Array<{ edge: KgEdge; dir: Dir; otherId: string }> = [];
    const inn: Array<{ edge: KgEdge; dir: Dir; otherId: string }> = [];
    for (const e of edges) {
      if (e.derived) continue;
      if (e.source === node.id) out.push({ edge: e, dir: "out", otherId: e.target });
      if (e.target === node.id) inn.push({ edge: e, dir: "in", otherId: e.source });
    }
    const sort = (
      a: { edge: KgEdge; otherId: string },
      b: { edge: KgEdge; otherId: string },
    ) =>
      (a.edge.label ?? a.edge.predicate ?? "").localeCompare(
        b.edge.label ?? b.edge.predicate ?? "",
      ) || a.otherId.localeCompare(b.otherId);
    out.sort(sort);
    inn.sort(sort);
    return { out, in: inn };
  }, [edges, node.id]);

  const names = node.names?.length
    ? node.names
    : [{ name: node.name, sources: 1 }];
  const showNames = names.length > 1;
  const factCount = facts.out.length + facts.in.length;

  const toggle = (key: string) =>
    setCollapsed((c) => ({ ...c, [key]: !c[key] }));

  return (
    <aside
      className={`kg-panel${exiting ? " is-out" : ""}`}
      aria-label="实体详情"
    >
      <div className="kg-panel-head">
        <div>
          <div className="kg-panel-title">
            <span
              className="kg-panel-dot"
              style={{
                background: node.color,
                boxShadow: `0 0 8px ${node.color}55`,
              }}
            />
            <span>{node.name}</span>
          </div>
          <div className="kg-panel-meta">
            {node.disambiguator &&
            node.disambiguator !== node.type_label
              ? `${node.disambiguator} · `
              : ""}
            {node.type_label ?? "未分型"} · {factCount} facts
          </div>
        </div>
        <button
          type="button"
          className="kg-panel-close"
          aria-label="关闭"
          onClick={onClose}
        >
          <X size={15} />
        </button>
      </div>

      <div className="kg-tabs">
        <button
          type="button"
          className={`kg-tab${view === "relations" ? " is-on" : ""}`}
          onClick={() => setView("relations")}
        >
          Relations
        </button>
        <button
          type="button"
          className={`kg-tab${view === "history" ? " is-on" : ""}`}
          onClick={() => setView("history")}
        >
          History
        </button>
      </div>

      <div className="kg-panel-body">
        {view === "history" ? (
          <p className="kg-empty">显示层预览不接历史时间线；接入业务 API 后可替换。</p>
        ) : (
          <>
            {showNames && (
              <section className="kg-section">
                <button
                  type="button"
                  className="kg-section-head"
                  style={{ width: "100%", border: 0, background: "transparent", cursor: "pointer" }}
                  onClick={() => toggle("names")}
                >
                  {collapsed.names ? (
                    <ChevronRight size={12} />
                  ) : (
                    <ChevronDown size={12} />
                  )}
                  Names
                  <span className="kg-section-count">{names.length}</span>
                </button>
                {!collapsed.names &&
                  names.map((n) => (
                    <div key={n.name} className="kg-name-row">
                      <span className="min-w-0 truncate">{n.name}</span>
                      {n.sources != null && (
                        <span className="kg-name-src">{n.sources} source{n.sources === 1 ? "" : "s"}</span>
                      )}
                    </div>
                  ))}
              </section>
            )}

            {(["out", "in"] as const).map((dir) => {
              const rows = facts[dir];
              if (rows.length === 0) return null;
              const key = dir;
              const title =
                dir === "out"
                  ? `From ${node.name}`
                  : `To ${node.name}`;
              return (
                <section key={key} className="kg-section">
                  <button
                    type="button"
                    className="kg-section-head"
                    style={{
                      width: "100%",
                      border: 0,
                      background: "transparent",
                      cursor: "pointer",
                    }}
                    onClick={() => toggle(key)}
                  >
                    {collapsed[key] ? (
                      <ChevronRight size={12} />
                    ) : (
                      <ChevronDown size={12} />
                    )}
                    {dir === "out" ? (
                      <ArrowRight size={10} />
                    ) : (
                      <ArrowLeft size={10} />
                    )}
                    <span className="min-w-0 truncate">{title}</span>
                    <span className="kg-section-count">{rows.length}</span>
                  </button>
                  {!collapsed[key] &&
                    rows.map(({ edge, otherId }) => {
                      const other = nodesById.get(otherId);
                      const pred = edge.label ?? edge.predicate ?? "—";
                      return (
                        <button
                          key={edge.id}
                          type="button"
                          className="kg-row"
                          onClick={() => {
                            onFocusEdge?.(edge.id, otherId);
                            onNavigate?.(otherId);
                          }}
                          onMouseEnter={() => onFocusEdge?.(edge.id, otherId)}
                        >
                          <span className="kg-row-arrow">
                            {dir === "out" ? (
                              <ArrowRight size={10} />
                            ) : (
                              <ArrowLeft size={10} />
                            )}
                          </span>
                          <span className="kg-row-main">
                            <span className="kg-row-pred">{pred} </span>
                            <span className="kg-row-obj">
                              {other?.name ?? otherId}
                            </span>
                            {edge.as_of && (
                              <div className="kg-row-meta">as of {edge.as_of}</div>
                            )}
                          </span>
                        </button>
                      );
                    })}
                </section>
              );
            })}

            {factCount === 0 && (
              <p className="kg-empty">这个实体还没有关系。</p>
            )}
          </>
        )}
      </div>
    </aside>
  );
}
