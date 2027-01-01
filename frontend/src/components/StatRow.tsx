export interface Stat {
  label: string;
  value: number;
  hint?: string;
}

/** Row of real counts from /metrics. Values are never invented client-side. */
export function StatRow({ stats }: { stats: Stat[] }) {
  return (
    <div className="stat-row">
      {stats.map((stat) => (
        <div className="stat-card" key={stat.label}>
          <span className="stat-value">{stat.value.toLocaleString()}</span>
          <span className="stat-label">{stat.label}</span>
          {stat.hint && <span className="stat-hint">{stat.hint}</span>}
        </div>
      ))}
    </div>
  );
}
