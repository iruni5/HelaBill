import { useId } from "react";
import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

/**
 * Chart wrappers in the reference style: grey bars, the current period in the accent colour,
 * hatched estimates, no gradients. Values are passed as display-ready numbers for plotting
 * ONLY; every figure a user reads is also shown as text in a table alternative (§8 a11y).
 */
export interface BarDatum {
  key: string;
  label: string;
  value: number;
  highlight?: boolean;
  estimate?: boolean;
}

const AXIS_TICK = { fill: "var(--text-3)", fontSize: 11 };

interface ChartFrameProps {
  summary: string;
  height?: number;
  children: ReactNode;
}

/** role="img" + aria-label summary; the chart itself is hidden from screen readers. */
function ChartFrame({ summary, height = 180, children }: ChartFrameProps) {
  return (
    <div role="img" aria-label={summary} style={{ height }} className="w-full">
      <div aria-hidden className="h-full w-full">
        {children}
      </div>
    </div>
  );
}

function HatchDefs({ id, color }: { id: string; color: string }) {
  return (
    <defs>
      <pattern
        id={id}
        width="6"
        height="6"
        patternUnits="userSpaceOnUse"
        patternTransform="rotate(45)"
      >
        <rect width="6" height="6" fill={color} opacity="0.35" />
        <line x1="0" y1="0" x2="0" y2="6" stroke="var(--warn)" strokeWidth="2" />
      </pattern>
    </defs>
  );
}

export function BarSeriesChart({
  data,
  summary,
  height,
  showAxis = true,
}: {
  data: BarDatum[];
  summary: string;
  height?: number;
  showAxis?: boolean;
}) {
  // React 19 ids look like "«r1»"; anything but [A-Za-z0-9_-] breaks the url(#id) reference.
  const hatchId = `hatch-${useId().replace(/[^A-Za-z0-9_-]/g, "")}`;
  return (
    <ChartFrame summary={summary} height={height}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
          <HatchDefs id={hatchId} color="var(--data-1)" />
          {showAxis ? (
            <CartesianGrid vertical={false} stroke="var(--data-2)" strokeDasharray="2 4" />
          ) : null}
          <XAxis
            dataKey="label"
            tick={AXIS_TICK}
            axisLine={false}
            tickLine={false}
            hide={!showAxis}
          />
          <YAxis tick={AXIS_TICK} axisLine={false} tickLine={false} width={32} hide={!showAxis} />
          <Tooltip
            cursor={{ fill: "rgba(255,255,255,0.04)" }}
            contentStyle={{
              background: "var(--panel-solid)",
              border: "1px solid var(--border)",
              borderRadius: 12,
              color: "var(--text-1)",
            }}
            labelStyle={{ color: "var(--text-2)" }}
            formatter={(value) => [`${String(value)} kWh`, ""]}
            separator=""
          />
          <Bar dataKey="value" radius={[6, 6, 6, 6]} isAnimationActive={false} maxBarSize={36}>
            {data.map((d) => (
              <Cell
                key={d.key}
                fill={
                  d.estimate ? `url(#${hatchId})` : d.highlight ? "var(--accent)" : "var(--data-1)"
                }
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Diverging bars around zero for period-over-period change (%). */
export function DivergingBarChart({
  data,
  summary,
  height,
}: {
  data: BarDatum[];
  summary: string;
  height?: number;
}) {
  return (
    <ChartFrame summary={summary} height={height}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
          <XAxis dataKey="label" tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <YAxis tick={AXIS_TICK} axisLine={false} tickLine={false} width={36} unit="%" />
          <ReferenceLine y={0} stroke="var(--data-1)" />
          <Tooltip
            cursor={{ fill: "rgba(255,255,255,0.04)" }}
            contentStyle={{
              background: "var(--panel-solid)",
              border: "1px solid var(--border)",
              borderRadius: 12,
              color: "var(--text-1)",
            }}
            formatter={(value) => [`${String(value)}%`, ""]}
            separator=""
          />
          <Bar dataKey="value" radius={[4, 4, 4, 4]} isAnimationActive={false} maxBarSize={28}>
            {data.map((d) => (
              <Cell
                key={d.key}
                fill={
                  d.highlight ? "var(--accent)" : d.value >= 0 ? "var(--data-1)" : "var(--data-2)"
                }
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}
