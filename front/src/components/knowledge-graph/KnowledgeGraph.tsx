"use client";

/**
 * 知识图谱显示组件（对齐 KEE /graph 画布）。
 * - 有：左下布局塔 + 缩放塔（可选推导边开关）
 * - 无：底部时间轴 / 播放岛
 */
import { useEffect, useMemo, useRef, useState } from "react";
import Graphology from "graphology";
import { circular, circlepack } from "graphology-layout";
import forceAtlas2 from "graphology-layout-forceatlas2";
import FA2Layout from "graphology-layout-forceatlas2/worker";
import Sigma from "sigma";
import EdgeCurveProgram from "@sigma/edge-curve";
import { EdgeRectangleProgram } from "sigma/rendering";
import {
  CircleDashed,
  Grape,
  Maximize2,
  Orbit,
  Waypoints,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import {
  attachDrag,
  deferToHoverLayer,
  drawLast,
  hoveredNode,
  mutedNode,
  neighborNode,
  NODE_TYPE_SHELL,
  NODE_TYPE_SQUARE,
  selectedNode,
  sigmaOptions,
  softMutedNode,
  withTopLayer,
} from "./graphCanvas";
import {
  CANVAS_TEXT,
  CANVAS_TEXT_2,
  drawWorldGrid,
  EDGE,
  EDGE_CONTEST,
  EDGE_DERIVED,
  EDGE_DIM,
  EDGE_FOCUS,
  EDGE_FOCUS_CONTEST,
  EDGE_FOCUS_DERIVED,
  EDGE_INFERRED,
  HOVER_MUTE,
  lerpColor,
  mix,
  NODE_BORDER_BASE,
  NODE_CORE_BASE,
  NODE_CORE_MIX,
  NODE_SHELL_BASE,
  NODE_TINT_MIX,
  refreshPalette,
  TRANSPARENT,
} from "./graphVisuals";
import { onThemeChange } from "./theme";
import { EntityPanel } from "./EntityPanel";
import { labels } from "./labels";
import type { KgEdge, KgNode, LayoutMode } from "./types";
import "./knowledge-graph.css";

const EDGE_CURVATURE_STEP = 0.18;

export interface KnowledgeGraphProps {
  nodes: KgNode[];
  edges: KgEdge[];
  /** 受控选中节点 id；不传则组件内自管 */
  selectedId?: string | null;
  onSelect?: (id: string | null) => void;
  loading?: boolean;
  /** 初始布局，默认 force（与 KEE 一致：先圆环再力导向稳定） */
  defaultLayout?: LayoutMode;
  className?: string;
}

function layOutParallelEdges(edges: KgEdge[]): Array<{
  edge: KgEdge;
  curvature: number;
}> {
  const pairKey = (a: string, b: string) => (a < b ? `${a} ${b}` : `${b} ${a}`);
  const groups = new Map<string, KgEdge[]>();
  for (const e of edges) {
    const k = pairKey(e.source, e.target);
    const list = groups.get(k);
    if (list) list.push(e);
    else groups.set(k, [e]);
  }
  const placed: Array<{ edge: KgEdge; curvature: number }> = [];
  for (const group of groups.values()) {
    const n = group.length;
    group.forEach((e, i) => {
      const offset = n === 1 ? 0 : i - (n - 1) / 2;
      const sign = e.source < e.target ? 1 : -1;
      placed.push({
        edge: e,
        curvature: offset === 0 ? 0 : sign * offset * EDGE_CURVATURE_STEP,
      });
    });
  }
  return placed;
}

export function KnowledgeGraph({
  nodes,
  edges,
  selectedId,
  onSelect,
  loading = false,
  defaultLayout = "force",
  className,
}: KnowledgeGraphProps) {
  const [layoutMode, setLayoutMode] = useState<LayoutMode>(defaultLayout);
  const [showDerived, setShowDerived] = useState(true);
  const [themeTick, setThemeTick] = useState(0);
  const [internalSelected, setInternalSelected] = useState<string | null>(null);
  const [panelId, setPanelId] = useState<string | null>(null);
  const [panelExiting, setPanelExiting] = useState(false);

  const selected =
    selectedId !== undefined ? selectedId : internalSelected;
  const setSelected = (id: string | null) => {
    if (selectedId === undefined) setInternalSelected(id);
    onSelect?.(id);
    if (id) {
      setPanelExiting(false);
      setPanelId(id);
    } else if (panelId) {
      setPanelExiting(true);
      window.setTimeout(() => {
        setPanelId(null);
        setPanelExiting(false);
      }, 170);
    }
  };

  const nodesById = useMemo(
    () => new Map(nodes.map((n) => [n.id, n])),
    [nodes],
  );
  const panelNode = panelId ? nodesById.get(panelId) : undefined;

  const derivedCount = useMemo(
    () => edges.filter((e) => e.derived).length,
    [edges],
  );

  const containerRef = useRef<HTMLDivElement>(null);
  const gridRef = useRef<HTMLCanvasElement>(null);
  const sigmaRef = useRef<Sigma | null>(null);
  const graphRef = useRef<Graphology | null>(null);
  const selectedRef = useRef<string | null>(null);
  const hoverRef = useRef<string | null>(null);
  const hoverEdgeRef = useRef<string | null>(null);
  const showDerivedRef = useRef(showDerived);
  const layoutModeRef = useRef<LayoutMode>(layoutMode);
  const layoutCtlRef = useRef<{ apply: (m: LayoutMode) => void } | null>(null);
  const fa2Ref = useRef<InstanceType<typeof FA2Layout> | null>(null);

  selectedRef.current = selected;
  showDerivedRef.current = showDerived;
  layoutModeRef.current = layoutMode;

  // 构图 + Sigma（数据变化时重建）
  useEffect(() => {
    if (!containerRef.current) return;
    refreshPalette();

    const g = new Graphology({ multi: true });
    for (const n of nodes) {
      g.addNode(n.id, {
        label: n.name,
        color: mix(NODE_CORE_BASE, n.color, NODE_CORE_MIX),
        shellColor: mix(NODE_SHELL_BASE, n.color, NODE_TINT_MIX),
        borderColor: mix(NODE_BORDER_BASE, n.color, 0.3),
        ringColor: TRANSPARENT,
        typeColor: n.color,
        typeLabel: n.type_label ?? labels.untyped,
        typeKey: n.type_key ?? "",
        type: n.shape === "square" ? NODE_TYPE_SQUARE : NODE_TYPE_SHELL,
        size: 5 + Math.min(8, Math.sqrt(Number(n.degree ?? 1)) * 1.6),
      });
    }

    const placed = layOutParallelEdges(
      edges.filter((e) => g.hasNode(e.source) && g.hasNode(e.target)),
    );
    for (const { edge: e, curvature } of placed) {
      g.addEdgeWithKey(e.id, e.source, e.target, {
        label: (e.contested ? "⚠ " : "") + (e.label ?? e.predicate ?? ""),
        size: e.blocked ? 0.7 : 1,
        color: e.blocked
          ? lerpColor(EDGE_FOCUS_CONTEST, EDGE_DIM, 0.55)
          : e.contested
            ? EDGE_CONTEST
            : e.derived
              ? EDGE_DERIVED
              : e.inferred
                ? EDGE_INFERRED
                : EDGE,
        contested: !!e.contested,
        blocked: !!e.blocked,
        derived: !!e.derived,
        type: curvature === 0 ? "line" : "curved",
        curvature,
      });
    }

    let fa2: InstanceType<typeof FA2Layout> | null = null;
    let stabilizeTimer: ReturnType<typeof setTimeout> | null = null;
    let fa2Settings: ReturnType<typeof forceAtlas2.inferSettings> | null = null;

    const rescaleWorld = (target = 300) => {
      let minX = Infinity,
        maxX = -Infinity,
        minY = Infinity,
        maxY = -Infinity;
      g.forEachNode((_n, a) => {
        minX = Math.min(minX, a.x as number);
        maxX = Math.max(maxX, a.x as number);
        minY = Math.min(minY, a.y as number);
        maxY = Math.max(maxY, a.y as number);
      });
      const span = Math.max(maxX - minX, maxY - minY) || 1;
      const k = (target * 2) / span;
      const cx = (minX + maxX) / 2;
      const cy = (minY + maxY) / 2;
      g.updateEachNodeAttributes((_n, a) => ({
        ...a,
        x: ((a.x as number) - cx) * k,
        y: ((a.y as number) - cy) * k,
      }));
    };

    if (g.order > 0) {
      circular.assign(g, { scale: 300 });
      const settings = {
        ...forceAtlas2.inferSettings(g),
        gravity: 0.35,
        scalingRatio: 22,
        outboundAttractionDistribution: true,
      };
      fa2Settings = settings;
      forceAtlas2.assign(g, { iterations: 60, settings });
      fa2 = new FA2Layout(g, { settings });
      fa2Ref.current = fa2;
      if (layoutModeRef.current === "force") {
        fa2.start();
        stabilizeTimer = setTimeout(() => fa2?.stop(), 2500);
      } else if (layoutModeRef.current === "circular") {
        circular.assign(g, { scale: 300 });
      } else {
        circlepack.assign(g, { hierarchyAttributes: ["typeKey"] });
        rescaleWorld(300);
      }
    }

    layoutCtlRef.current = {
      apply: (mode) => {
        if (g.order === 0) return;
        if (stabilizeTimer) clearTimeout(stabilizeTimer);
        fa2?.stop();
        if (mode === "force") {
          forceAtlas2.assign(g, {
            iterations: 60,
            settings: fa2Settings ?? undefined,
          });
          fa2?.start();
          stabilizeTimer = setTimeout(() => fa2?.stop(), 2500);
        } else if (mode === "circular") {
          circular.assign(g, { scale: 300 });
        } else {
          circlepack.assign(g, { hierarchyAttributes: ["typeKey"] });
          rescaleWorld(300);
        }
        sigma.setCustomBBox(null);
        sigma.refresh();
        sigma.getCamera().animatedReset({ duration: 300 });
      },
    };

    sigmaRef.current?.kill();
    const sigma = new Sigma(g, containerRef.current, {
      ...sigmaOptions({
        defaultEdgeType: "line",
        edgeProgramClasses: withTopLayer({
          line: EdgeRectangleProgram,
          curved: EdgeCurveProgram,
        }),
        renderEdgeLabels: true,
        minCameraRatio: 0.04,
        maxCameraRatio: 8,
      }),
      nodeReducer: (node, attrs) => {
        const res = { ...attrs };
        const base = attrs.size as number;
        const sel =
          selectedRef.current && g.hasNode(selectedRef.current)
            ? selectedRef.current
            : null;
        const hov = hoverRef.current;
        if (sel === node) {
          const picked = selectedNode(res, attrs, base);
          return hov === node ? deferToHoverLayer(picked) : picked;
        }
        if (hov === node) return hoveredNode(res, attrs, base);
        if (sel) {
          if (g.areNeighbors(sel, node)) return neighborNode(res, base, 0.76);
          if (hov && g.areNeighbors(hov, node))
            return neighborNode(res, base, 0.76);
          return mutedNode(res, base);
        }
        if (hov && hov !== node && !g.areNeighbors(hov, node)) {
          return softMutedNode(res, attrs, base);
        }
        res.size = base * 0.7;
        return res;
      },
      edgeReducer: (edge, attrs) => {
        const res = { ...attrs };
        const isDerived = attrs.derived === true;
        if (isDerived && !showDerivedRef.current) {
          res.hidden = true;
          return res;
        }
        const [s, t] = g.extremities(edge);
        const hov = hoverRef.current;
        const sel =
          selectedRef.current && g.hasNode(selectedRef.current)
            ? selectedRef.current
            : null;
        const boost = () => {
          res.color =
            attrs.blocked === true
              ? lerpColor(EDGE_FOCUS_CONTEST, EDGE_DIM, 0.2)
              : attrs.contested === true
                ? EDGE_FOCUS_CONTEST
                : isDerived
                  ? EDGE_FOCUS_DERIVED
                  : EDGE_FOCUS;
          res.size = Math.max((attrs.size as number) * 1.42, 1.85);
          res.zIndex = 5;
          res.type = drawLast(String(res.type ?? "line"));
        };
        if (hov && (s === hov || t === hov)) {
          boost();
        } else if (hov && !sel) {
          res.color = lerpColor(String(res.color), EDGE_DIM, HOVER_MUTE);
          res.size = (attrs.size as number) * (1 - 0.4 * HOVER_MUTE);
          res.label = "";
        } else if (sel) {
          if (s === sel || t === sel) boost();
          else {
            res.color = EDGE_DIM;
            res.size = (attrs.size as number) * 0.6;
            res.label = "";
          }
        }
        return res;
      },
    });

    sigma.on("clickNode", ({ node }) => setSelected(node));
    sigma.on("clickStage", () => setSelected(null));
    sigma.on("enterNode", ({ node }) => {
      hoverRef.current = node;
      sigma.refresh();
    });
    sigma.on("leaveNode", () => {
      hoverRef.current = null;
      sigma.refresh();
    });
    sigma.on("enterEdge", ({ edge }) => {
      hoverEdgeRef.current = edge;
      sigma.refresh();
    });
    sigma.on("leaveEdge", () => {
      hoverEdgeRef.current = null;
      sigma.refresh();
    });

    attachDrag(sigma, {
      container: () => containerRef.current,
      hovering: () => !!hoverRef.current,
    });

    const updateEdgeLabels = () =>
      sigma.setSetting("renderEdgeLabels", sigma.getCamera().ratio < 1.2);
    sigma.getCamera().on("updated", updateEdgeLabels);
    updateEdgeLabels();

    const renderGrid = () => {
      if (gridRef.current) drawWorldGrid(gridRef.current, sigma);
    };
    sigma.getCamera().on("updated", renderGrid);
    sigma.on("resize", renderGrid);
    renderGrid();

    graphRef.current = g;
    sigmaRef.current = sigma;

    const offTheme = onThemeChange(() => {
      refreshPalette();
      sigma.setSetting("labelColor", { color: CANVAS_TEXT });
      sigma.setSetting("edgeLabelColor", { color: CANVAS_TEXT_2 });
      setThemeTick((t) => t + 1);
      sigma.refresh();
      if (gridRef.current) drawWorldGrid(gridRef.current, sigma);
    });

    return () => {
      offTheme();
      if (stabilizeTimer) clearTimeout(stabilizeTimer);
      fa2?.kill();
      fa2Ref.current = null;
      sigma.kill();
      sigmaRef.current = null;
      graphRef.current = null;
      layoutCtlRef.current = null;
    };
    // themeTick 仅触发 palette 刷新，不重建图
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nodes, edges, themeTick]);

  useEffect(() => {
    sigmaRef.current?.refresh();
  }, [selected, showDerived]);

  // 受控 selectedId 变化时同步侧栏
  useEffect(() => {
    if (selectedId === undefined) return;
    if (selectedId) {
      setPanelExiting(false);
      setPanelId(selectedId);
    } else if (panelId) {
      setPanelExiting(true);
      const t = window.setTimeout(() => {
        setPanelId(null);
        setPanelExiting(false);
      }, 170);
      return () => window.clearTimeout(t);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  const empty = nodes.length === 0;

  return (
    <div className={["kg", className].filter(Boolean).join(" ")}>
      <div className="kg-canvas">
        <canvas ref={gridRef} />
        <div ref={containerRef} className="kg-sigma" />
      </div>

      {/* 左下工具塔：推导边（可选）+ 布局 + 相机。不要底部时间轴。 */}
      <div className="kg-tools">
        {derivedCount > 0 && (
          <div className="u-tower">
            <button
              type="button"
              role="switch"
              aria-checked={showDerived}
              className={`u-tool${showDerived ? " is-on" : ""}`}
              title={labels.viewDerived}
              aria-label={labels.viewDerived}
              style={showDerived ? { color: EDGE_FOCUS_DERIVED } : undefined}
              onClick={() => setShowDerived((v) => !v)}
            >
              <Waypoints size={15} />
              <span className="u-tower-label">{labels.viewDerived}</span>
            </button>
          </div>
        )}

        <div className="u-tower">
          {(
            [
              { key: "force" as const, Icon: Orbit, label: labels.layoutForce },
              {
                key: "circular" as const,
                Icon: CircleDashed,
                label: labels.layoutCircular,
              },
              { key: "pack" as const, Icon: Grape, label: labels.layoutPack },
            ] as const
          ).map(({ key, Icon, label }) => (
            <button
              key={key}
              type="button"
              className={`u-tool${layoutMode === key ? " is-on" : ""}`}
              title={label}
              aria-label={label}
              onClick={() => {
                setLayoutMode(key);
                layoutModeRef.current = key;
                layoutCtlRef.current?.apply(key);
              }}
            >
              <Icon size={15} />
              <span className="u-tower-label">{label}</span>
            </button>
          ))}
        </div>

        <div className="u-tower">
          <button
            type="button"
            className="u-tool"
            title={labels.zoomIn}
            aria-label={labels.zoomIn}
            onClick={() =>
              sigmaRef.current?.getCamera().animatedZoom({ duration: 220 })
            }
          >
            <ZoomIn size={15} />
            <span className="u-tower-label">{labels.zoomIn}</span>
          </button>
          <button
            type="button"
            className="u-tool"
            title={labels.zoomOut}
            aria-label={labels.zoomOut}
            onClick={() =>
              sigmaRef.current?.getCamera().animatedUnzoom({ duration: 220 })
            }
          >
            <ZoomOut size={15} />
            <span className="u-tower-label">{labels.zoomOut}</span>
          </button>
          <div className="u-tool-divider" />
          <button
            type="button"
            className="u-tool"
            title={labels.fitView}
            aria-label={labels.fitView}
            onClick={() =>
              sigmaRef.current?.getCamera().animatedReset({ duration: 300 })
            }
          >
            <Maximize2 size={15} />
            <span className="u-tower-label">{labels.fitView}</span>
          </button>
        </div>
      </div>

      {panelNode && (
        <EntityPanel
          node={panelNode}
          nodesById={nodesById}
          edges={edges}
          exiting={panelExiting}
          onClose={() => setSelected(null)}
          onNavigate={(id) => setSelected(id)}
        />
      )}

      {loading ? (
        <div className="kg-overlay">
          <div className="kg-spinner" aria-label={labels.loading} />
        </div>
      ) : empty ? (
        <div className="kg-overlay">
          <div className="kg-overlay-card">{labels.empty}</div>
        </div>
      ) : null}
    </div>
  );
}
