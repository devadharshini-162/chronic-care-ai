import { NavLink, Outlet } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/demo", label: "Dashboard", end: true },
  { to: "/demo/patient", label: "Patient Profile", end: false },
  { to: "/demo/assessment", label: "New Assessment", end: false },
  { to: "/demo/review", label: "Recommendation Review", end: false },
  { to: "/demo/evidence", label: "Evidence Explorer", end: false },
  { to: "/demo/history", label: "Assessment History", end: false },
];

export function DemoLayout() {
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `block rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? "bg-teal text-white"
        : "text-ink/80 hover:bg-teal-soft hover:text-teal"
    }`;

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col md:flex-row">
      <a
        href="#demo-main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-teal focus:px-3 focus:py-2 focus:text-white"
      >
        Skip to demo content
      </a>

      <aside className="w-full md:w-64 shrink-0 border-b md:border-b-0 md:border-r border-slate-200 bg-surface">
        <div className="p-5 border-b border-slate-200">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-teal text-white text-sm font-bold">
              CC
            </span>
            <div>
              <p className="text-base font-semibold text-ink">ChronicCare</p>
              <p className="text-[11px] font-medium text-teal">Interactive Demo</p>
            </div>
          </div>
          <span className="mt-3 inline-block rounded-full bg-lavender-soft px-2.5 py-0.5 text-[11px] font-medium text-lavender">
            Synthetic Demo Data
          </span>
        </div>

        <nav aria-label="Demo navigation" className="p-3 space-y-1">
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className={linkClass}>
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 mt-auto border-t border-slate-200 text-xs text-muted">
          <NavLink to="/doctor" className="text-teal hover:underline font-medium">
            ← Back to Doctor Workspace
          </NavLink>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="border-b border-slate-200 bg-surface px-6 py-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-ink">
              ChronicCare Decision-Support Prototype
            </h1>
            <p className="text-xs text-muted">
              Non-clinical engineering evaluation demo • Frozen Protocol v1.0
            </p>
          </div>
          <span className="rounded-md bg-coral-soft px-2.5 py-1 text-xs font-medium text-coral">
            Prototype Only — Not for Clinical Care
          </span>
        </header>

        <main id="demo-main" className="flex-1 p-6 max-w-6xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
