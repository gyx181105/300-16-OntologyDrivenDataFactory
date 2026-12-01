"use client"

import * as React from "react"
import { cn } from "cn"
import styles from "./chart.module.css"
import * as RechartsPrimitive from "recharts"
import type { TooltipValueType } from "recharts"

// Format: { THEME_NAME: CSS_SELECTOR }
const THEMES = { light: "", dark: ".dark" } as const

const INITIAL_DIMENSION = { width: 320, height: 200 } as const
type TooltipNameType = number | string

export type ChartConfig = Record<
  string,
  {
    label?: React.ReactNode
    unit?: string
    icon?: React.ComponentType
  } & (
    | { color?: string; theme?: never }
    | { color?: never; theme: Record<keyof typeof THEMES, string> }
  )
>

/** Vertical columns round the top; horizontal bars round the trailing end. */
export const chartBarRadius = {
  vertical: [4, 4, 0, 0] as [number, number, number, number],
  horizontal: [0, 4, 4, 0] as [number, number, number, number],
}

/** 柱宽上限：宽屏下保持和设计规范页一致的柱宽，避免柱子被拉粗。 */
export const chartBarMaxSize = { single: 48, grouped: 28 } as const

const AXIS = { axisLine: false, tickLine: false, tickMargin: 8 } as const

export type ChartDatum = Record<string, unknown> & { fill?: string }

export type ChartSideLegendItem = {
  key: string
  label: React.ReactNode
  value: React.ReactNode
  color: string
}

type ChartContextProps = {
  config: ChartConfig
}

const ChartContext = React.createContext<ChartContextProps | null>(null)

function useChart() {
  const context = React.useContext(ChartContext)

  if (!context) {
    throw new Error("useChart must be used within a <ChartContainer />")
  }

  return context
}

function ChartContainer({
  id,
  className,
  children,
  config,
  initialDimension = INITIAL_DIMENSION,
  ...props
}: React.ComponentProps<"div"> & {
  config: ChartConfig
  children: React.ComponentProps<
    typeof RechartsPrimitive.ResponsiveContainer
  >["children"]
  initialDimension?: {
    width: number
    height: number
  }
}) {
  const uniqueId = React.useId()
  const chartId = `chart-${id ?? uniqueId.replace(/:/g, "")}`

  return (
    <ChartContext.Provider value={{ config }}>
      <div
        data-slot="chart"
        data-chart={chartId}
        className={cn(
          "flex aspect-video justify-center text-xs [&_.recharts-curve.recharts-tooltip-cursor]:stroke-border [&_.recharts-dot[stroke='#fff']]:stroke-transparent [&_.recharts-layer]:outline-hidden [&_.recharts-radial-bar-background-sector]:fill-muted [&_.recharts-rectangle.recharts-tooltip-cursor]:fill-muted [&_.recharts-reference-line_[stroke='#ccc']]:stroke-border [&_.recharts-sector]:outline-hidden [&_.recharts-sector[stroke='#fff']]:stroke-transparent",
          styles.chart,
          className
        )}
        {...props}
      >
        <ChartStyle id={chartId} config={config} />
        <RechartsPrimitive.ResponsiveContainer
          initialDimension={initialDimension}
        >
          {children}
        </RechartsPrimitive.ResponsiveContainer>
      </div>
    </ChartContext.Provider>
  )
}

const ChartStyle = ({ id, config }: { id: string; config: ChartConfig }) => {
  const colorConfig = Object.entries(config).filter(
    ([, config]) => config.theme ?? config.color
  )

  if (!colorConfig.length) {
    return null
  }

  return (
    <style
      dangerouslySetInnerHTML={{
        __html: Object.entries(THEMES)
          .map(
            ([theme, prefix]) => `
${prefix} [data-chart=${id}] {
${colorConfig
  .map(([key, itemConfig]) => {
    const color =
      itemConfig.theme?.[theme as keyof typeof itemConfig.theme] ??
      itemConfig.color
    return color ? `  --color-${key}: ${color};` : null
  })
  .join("\n")}
}
`
          )
          .join("\n"),
      }}
    />
  )
}

const ChartTooltip = RechartsPrimitive.Tooltip

function ChartTooltipContent({
  active,
  payload,
  className,
  indicator = "dot",
  hideLabel = false,
  hideIndicator = false,
  label,
  labelFormatter,
  labelClassName,
  formatter,
  color,
  nameKey,
  labelKey,
}: React.ComponentProps<typeof RechartsPrimitive.Tooltip> &
  React.ComponentProps<"div"> & {
    hideLabel?: boolean
    hideIndicator?: boolean
    indicator?: "line" | "dot" | "dashed"
    nameKey?: string
    labelKey?: string
  } & Omit<
    RechartsPrimitive.DefaultTooltipContentProps<
      TooltipValueType,
      TooltipNameType
    >,
    "accessibilityLayer"
  >) {
  const { config } = useChart()

  const tooltipLabel = React.useMemo(() => {
    if (hideLabel || !payload?.length) {
      return null
    }

    const [item] = payload
    const key = `${labelKey ?? item?.dataKey ?? item?.name ?? "value"}`
    const itemConfig = getPayloadConfigFromPayload(config, item, key)
    const value =
      !labelKey && (typeof label === "string" || typeof label === "number")
        ? (config[label]?.label ?? label)
        : itemConfig?.label

    if (labelFormatter) {
      return (
        <div className={cn("font-medium", labelClassName)}>
          {labelFormatter(value, payload)}
        </div>
      )
    }

    if (value == null) {
      return null
    }

    return <div className={cn("font-medium", labelClassName)}>{value}</div>
  }, [
    label,
    labelFormatter,
    payload,
    hideLabel,
    labelClassName,
    config,
    labelKey,
  ])

  if (!active || !payload?.length) {
    return null
  }

  const nestLabel = payload.length === 1 && indicator !== "dot"

  return (
    <div
      data-slot="chart-tooltip"
      className={cn(
        "grid min-w-32 items-start gap-1.5 max-w-72 rounded-lg border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md",
        className
      )}
    >
      {!nestLabel ? tooltipLabel : null}
      <div className="grid gap-1.5">
        {payload
          .filter((item) => item.type !== "none")
          .map((item, index) => {
            const key = `${nameKey ?? item.name ?? item.dataKey ?? "value"}`
            const itemConfig = getPayloadConfigFromPayload(config, item, key)
            const indicatorColor = color ?? item.payload?.fill ?? item.color

            return (
              <div
                key={index}
                className={cn(
                  "flex w-full flex-wrap items-stretch gap-2 [&>svg]:h-2.5 [&>svg]:w-2.5 [&>svg]:text-muted-foreground",
                  indicator === "dot" && "items-center"
                )}
              >
                {formatter && item?.value !== undefined && item.name ? (
                  formatter(item.value, item.name, item, index, item.payload)
                ) : (
                  <>
                    {itemConfig?.icon ? (
                      <itemConfig.icon />
                    ) : (
                      !hideIndicator && (
                        <div
                          className={cn(
                            "shrink-0 rounded-[2px] border-(--color-border) bg-(--color-bg)",
                            {
                              "h-2.5 w-2.5": indicator === "dot",
                              "w-1": indicator === "line",
                              "w-0 border-[1.5px] border-dashed bg-transparent":
                                indicator === "dashed",
                              "my-0.5": nestLabel && indicator === "dashed",
                            }
                          )}
                          style={
                            {
                              "--color-bg": indicatorColor,
                              "--color-border": indicatorColor,
                            } as React.CSSProperties
                          }
                        />
                      )
                    )}
                    <div
                      className={cn(
                        "flex min-w-0 flex-1 justify-between gap-4 leading-normal",
                        nestLabel ? "items-end" : "items-center"
                      )}
                    >
                      <div className="grid gap-1.5">
                        {nestLabel ? tooltipLabel : null}
                        <span className="text-muted-foreground">
                          {itemConfig?.label ?? item.name}
                        </span>
                      </div>
                      {item.value != null && (
                        <span className="shrink-0 font-sans text-popover-foreground tabular-nums">
                          {typeof item.value === "number"
                            ? item.value.toLocaleString()
                            : String(item.value)}
                          {itemConfig?.unit ? ` ${itemConfig.unit}` : null}
                        </span>
                      )}
                    </div>
                  </>
                )}
              </div>
            )
          })}
      </div>
    </div>
  )
}

const ChartLegend = RechartsPrimitive.Legend

function ChartLegendContent({
  className,
  hideIcon = false,
  payload,
  verticalAlign = "bottom",
  nameKey,
}: React.ComponentProps<"div"> & {
  hideIcon?: boolean
  nameKey?: string
} & RechartsPrimitive.DefaultLegendContentProps) {
  const { config } = useChart()

  if (!payload?.length) {
    return null
  }

  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-xs text-muted-foreground",
        verticalAlign === "top" ? "pb-3" : "pt-3",
        className
      )}
    >
      {payload
        .filter((item) => item.type !== "none")
        .map((item, index) => {
          const key = `${nameKey ?? item.dataKey ?? "value"}`
          const itemConfig = getPayloadConfigFromPayload(config, item, key)

          return (
            <div
              key={index}
              className={cn(
                "flex items-center gap-1.5 [&>svg]:h-3 [&>svg]:w-3 [&>svg]:text-muted-foreground"
              )}
            >
              {itemConfig?.icon && !hideIcon ? (
                <itemConfig.icon />
              ) : (
                <div
                  className="h-2 w-2 shrink-0 rounded-[2px]"
                  style={{
                    backgroundColor: item.color,
                  }}
                />
              )}
              {itemConfig?.label ?? item.value}
            </div>
          )
        })}
    </div>
  )
}

function getPayloadConfigFromPayload(
  config: ChartConfig,
  payload: unknown,
  key: string
) {
  if (typeof payload !== "object" || payload === null) {
    return undefined
  }

  const payloadPayload =
    "payload" in payload &&
    typeof payload.payload === "object" &&
    payload.payload !== null
      ? payload.payload
      : undefined

  let configLabelKey: string = key

  if (
    key in payload &&
    typeof payload[key as keyof typeof payload] === "string"
  ) {
    configLabelKey = payload[key as keyof typeof payload] as string
  } else if (
    payloadPayload &&
    key in payloadPayload &&
    typeof payloadPayload[key as keyof typeof payloadPayload] === "string"
  ) {
    configLabelKey = payloadPayload[
      key as keyof typeof payloadPayload
    ] as string
  }

  return configLabelKey in config ? config[configLabelKey] : config[key]
}

function formatLegendValue(value: unknown, unit?: string) {
  const text =
    typeof value === "number" ? value.toLocaleString() : String(value ?? "")
  return unit ? `${text} ${unit}` : text
}

function ChartSideLegend({
  items,
  className,
  "aria-label": ariaLabel = "图例",
}: {
  items: ChartSideLegendItem[]
  className?: string
  "aria-label"?: string
}) {
  if (!items.length) return null
  return (
    <ul className={cn(styles.sideLegend, className)} aria-label={ariaLabel}>
      {items.map((item) => (
        <li key={item.key}>
          <i style={{ background: item.color }} />
          <span>{item.label}</span>
          <b>{item.value}</b>
        </li>
      ))}
    </ul>
  )
}

function ChartDonutLabel({
  value,
  caption,
}: {
  value: React.ReactNode
  caption: React.ReactNode
}) {
  return (
    <RechartsPrimitive.Label
      content={({ viewBox }) =>
        viewBox && "cx" in viewBox ? (
          <text
            x={viewBox.cx}
            y={viewBox.cy}
            textAnchor="middle"
            dominantBaseline="middle"
          >
            <tspan
              x={viewBox.cx}
              y={viewBox.cy}
              className="fill-foreground text-2xl font-semibold"
            >
              {value}
            </tspan>
            <tspan
              x={viewBox.cx}
              y={(viewBox.cy ?? 0) + 20}
              className="fill-muted-foreground text-xs"
            >
              {caption}
            </tspan>
          </text>
        ) : null
      }
    />
  )
}

function ChartDonut({
  config,
  data,
  dataKey = "value",
  nameKey = "key",
  className,
  chartClassName,
  innerRadius = 54,
  outerRadius = 80,
  paddingAngle = 4,
  strokeWidth = 0,
  empty,
  legendExtra,
  legendLabel = "图例",
  children,
  "aria-label": ariaLabel,
}: {
  config: ChartConfig
  data: ChartDatum[]
  dataKey?: string
  nameKey?: string
  className?: string
  chartClassName?: string
  innerRadius?: number
  outerRadius?: number
  paddingAngle?: number
  strokeWidth?: number
  empty?: React.ReactNode
  legendExtra?: React.ReactNode
  legendLabel?: string
  children?: React.ReactNode
  "aria-label"?: string
}) {
  const total = data.reduce((sum, row) => sum + (Number(row[dataKey]) || 0), 0)
  if (empty && total <= 0) return empty

  const items = data.map((row) => {
    const key = String(row[nameKey] ?? "")
    const item = config[key]
    const color = row.fill ?? item?.color ?? `var(--color-${key})`
    return {
      key,
      label: item?.label ?? key,
      value: formatLegendValue(row[dataKey], item?.unit),
      color,
    }
  })
  const pieData = data.filter((row) => (Number(row[dataKey]) || 0) > 0)

  return (
    <div data-chart-kind="donut" className={cn(styles.donut, className)}>
      <ChartContainer
        config={config}
        className={cn("aspect-auto h-[190px] w-full", chartClassName)}
        aria-label={ariaLabel}
      >
        <RechartsPrimitive.PieChart accessibilityLayer>
          <RechartsPrimitive.Pie
            data={pieData}
            dataKey={dataKey}
            nameKey={nameKey}
            innerRadius={innerRadius}
            outerRadius={outerRadius}
            paddingAngle={paddingAngle}
            strokeWidth={strokeWidth}
            isAnimationActive={false}
          >
            {pieData.map((row) => {
              const key = String(row[nameKey] ?? "")
              return (
                <RechartsPrimitive.Cell
                  key={key}
                  fill={row.fill ?? `var(--color-${key})`}
                />
              )
            })}
            {children}
          </RechartsPrimitive.Pie>
          <ChartTooltip content={<ChartTooltipContent nameKey={nameKey} />} />
        </RechartsPrimitive.PieChart>
      </ChartContainer>
      <div className="flex min-w-0 flex-col gap-3">
        <ChartSideLegend items={items} aria-label={legendLabel} />
        {legendExtra}
      </div>
    </div>
  )
}

function ChartRankBar({
  config,
  data,
  dataKey,
  nameKey = "name",
  className,
  categoryWidth = 72,
  barSize = 18,
  tickFormatter,
  domain,
  ticks,
  unit,
  hideXAxis = false,
  fill,
  margin = { left: 0, right: 16 },
  children,
  tooltip,
  "aria-label": ariaLabel,
}: {
  config: ChartConfig
  data: ChartDatum[]
  dataKey: string
  nameKey?: string
  className?: string
  categoryWidth?: number
  barSize?: number
  tickFormatter?: (value: number) => string
  domain?: [number, number | "auto"]
  ticks?: number[]
  unit?: string
  hideXAxis?: boolean
  fill?: string
  margin?: { left?: number; right?: number; top?: number; bottom?: number }
  children?: React.ReactNode
  tooltip?: React.ReactElement
  "aria-label"?: string
}) {
  const max = data.reduce((sum, row) => Math.max(sum, Number(row[dataKey]) || 0), 0)
  return (
    <ChartContainer
      config={config}
      className={cn("aspect-auto h-64 w-full", className)}
      data-chart-kind="rank-bar"
      aria-label={ariaLabel}
    >
      <RechartsPrimitive.BarChart
        accessibilityLayer
        data={data}
        layout="vertical"
        margin={margin}
      >
        <RechartsPrimitive.CartesianGrid horizontal={false} />
        <RechartsPrimitive.YAxis
          type="category"
          dataKey={nameKey}
          width={categoryWidth}
          {...AXIS}
        />
        <RechartsPrimitive.XAxis
          type="number"
          hide={hideXAxis}
          domain={domain ?? (max ? [0, "auto"] : [0, 1])}
          ticks={hideXAxis ? undefined : ticks ?? (max ? undefined : [0])}
          tickFormatter={tickFormatter}
          unit={unit}
          {...AXIS}
        />
        <ChartTooltip content={tooltip ?? <ChartTooltipContent />} />
        <RechartsPrimitive.Bar
          dataKey={dataKey}
          fill={fill ?? `var(--color-${dataKey})`}
          radius={chartBarRadius.horizontal}
          barSize={barSize}
          isAnimationActive={false}
        >
          {children}
        </RechartsPrimitive.Bar>
      </RechartsPrimitive.BarChart>
    </ChartContainer>
  )
}

export {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  ChartLegend,
  ChartLegendContent,
  ChartStyle,
  ChartSideLegend,
  ChartDonut,
  ChartDonutLabel,
  ChartRankBar,
}
