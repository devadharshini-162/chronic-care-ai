const DEMO_METRICS = [
  {
    label: "Synthetic Cases",
    value: "12",
    note: "T2DM / HTN / CKD demo profiles",
    accent: "bg-teal-soft text-teal",
  },
  {
    label: "Reviewed ROs (Target)",
    value: "60",
    note: "Reduced-scope floor (ADR-0003)",
    accent: "bg-lavender-soft text-lavender",
  },
  {
    label: "Deterministic Checks",
    value: "100%",
    note: "3-state applicability + 5 UNKNOWN codes",
    accent: "bg-teal-soft text-teal",
  },
  {
    label: "Flagged Conflicts",
    value: "3",
    note: "Reviewed pair rules only",
    accent: "bg-coral-soft text-coral",
  },
];

export function DemoDashboardPage() {
  return (
    <section aria-labelledby="demo-dashboard-heading" className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="demo-dashboard-heading" className="text-2xl font-semibold text-ink">
            Demo Dashboard
          </h2>
          <p className="text-sm text-muted">
            Overview of synthetic evaluation metrics (mock data for UI demonstration).
          </p>
        </div>
        <span className="rounded-full bg-lavender-soft px-3 py-1 text-xs font-medium text-lavender">
          Synthetic Demo Data
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {DEMO_METRICS.map((m) => (
          <div
            key={m.label}
            className="rounded-xl border border-slate-200 bg-surface p-5 shadow-xs"
          >
            <span className={`inline-block rounded-md px-2 py-0.5 text-xs font-medium ${m.accent}`}>
              {m.label}
            </span>
            <p className="mt-3 text-3xl font-bold text-ink">{m.value}</p>
            <p className="mt-1 text-xs text-muted">{m.note}</p>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-slate-200 bg-surface p-6 shadow-xs">
        <h3 className="text-base font-semibold text-ink">Prototype Modules</h3>
        <p className="mt-1 text-sm text-muted">
          Use the sidebar to preview upcoming views: Patient Profile, New Assessment,
          Recommendation Review, Evidence Explorer, and Assessment History.
        </p>
      </div>
    </section>
  );
}
