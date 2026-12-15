interface Series {
  label: string;
  color: string;
  points: { x: number; y: number }[];
}

interface Props {
  series: Series[];
  height?: number;
  yLabel?: string;
}

/** Small dependency-free SVG line chart for sensor history. */
export function LineChart({ series, height = 180, yLabel }: Props) {
  const width = 640;
  const pad = { top: 12, right: 12, bottom: 24, left: 40 };
  const all = series.flatMap((s) => s.points);
  if (all.length < 2) return <p className="muted">Not enough readings yet to draw a chart.</p>;

  const xs = all.map((p) => p.x);
  const ys = all.map((p) => p.y);
  const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
  let [y0, y1] = [Math.min(...ys), Math.max(...ys)];
  if (y0 === y1) [y0, y1] = [y0 - 1, y1 + 1];
  const sx = (x: number) => pad.left + ((x - x0) / (x1 - x0 || 1)) * (width - pad.left - pad.right);
  const sy = (y: number) => pad.top + (1 - (y - y0) / (y1 - y0)) * (height - pad.top - pad.bottom);
  const ticks = [y0, (y0 + y1) / 2, y1];
  const timeFmt = (x: number) =>
    new Date(x).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric" });

  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={yLabel ?? "Sensor chart"}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.left} x2={width - pad.right} y1={sy(t)} y2={sy(t)} className="grid" />
            <text x={pad.left - 6} y={sy(t) + 4} textAnchor="end" className="axis">
              {t.toFixed(0)}
            </text>
          </g>
        ))}
        <text x={pad.left} y={height - 6} className="axis">{timeFmt(x0)}</text>
        <text x={width - pad.right} y={height - 6} textAnchor="end" className="axis">
          {timeFmt(x1)}
        </text>
        {series.map((s) => (
          <polyline
            key={s.label}
            fill="none"
            stroke={s.color}
            strokeWidth={2}
            strokeLinejoin="round"
            points={s.points.map((p) => `${sx(p.x)},${sy(p.y)}`).join(" ")}
          />
        ))}
      </svg>
      <figcaption>
        {series.map((s) => (
          <span key={s.label} className="legend">
            <i style={{ background: s.color }} /> {s.label}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}
