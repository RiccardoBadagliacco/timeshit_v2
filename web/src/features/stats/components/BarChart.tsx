import { AXIS_Y, BASELINE, CHART_HEIGHT, CHART_WIDTH, VALUE_GAP, layoutBars, type ChartInput } from "../lib/charts";

interface BarChartProps {
  inputs: readonly ChartInput[];
  /** What the picture says, read out in its place: the numbers a sighted user takes from the bars. */
  description: string;
}

// One SVG per chart: every size is an attribute (style-src 'self' forbids inline styles) and the box scales with the card.
export function BarChart({ inputs, description }: BarChartProps) {
  const bars = layoutBars(inputs);
  return (
    <svg
      viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`}
      role="img"
      aria-label={description}
      className="block h-auto w-full overflow-visible"
      data-chart="bars"
    >
      <line x1={0} x2={CHART_WIDTH} y1={BASELINE + 0.5} y2={BASELINE + 0.5} strokeWidth={1} className="stroke-line" />
      {bars.map((bar) => (
        <g key={bar.key}>
          <rect
            x={bar.x}
            y={bar.y}
            width={bar.width}
            height={bar.height}
            rx={2}
            data-bar={bar.key}
            className={bar.top ? "fill-sun" : bar.empty ? "fill-line" : "fill-sky"}
          />
          {bar.value !== null && (
            <text x={bar.centre} y={bar.y - VALUE_GAP} textAnchor="middle" fontSize={13} className="fill-cream font-black">
              {bar.value}
            </text>
          )}
          {bar.axis !== null && (
            <text x={bar.centre} y={AXIS_Y} textAnchor="middle" fontSize={13} className="fill-mute font-black">
              {bar.axis}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}
