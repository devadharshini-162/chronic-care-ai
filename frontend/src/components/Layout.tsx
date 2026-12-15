import { NavLink, Outlet } from "react-router-dom";

export function Layout() {
  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `rounded-md px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? "bg-slate-900 text-white"
        : "text-slate-700 hover:bg-slate-200 hover:text-slate-900"
    }`;

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-slate-900 focus:px-3 focus:py-2 focus:text-white"
      >
        Skip to main content
      </a>

      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div>
            <p className="text-lg font-semibold tracking-tight text-slate-900">
              ChronicCare
            </p>
            <p className="text-xs text-slate-600">
              Non-Clinical Research Prototype • Frozen Protocol v1.0
            </p>
          </div>

          <nav aria-label="Primary navigation" className="flex items-center gap-2">
            <NavLink to="/doctor" className={navLinkClass}>
              Doctor Workspace
            </NavLink>
            <NavLink to="/patient" className={navLinkClass}>
              Patient Summary
            </NavLink>
          </nav>
        </div>
      </header>

      <main id="main-content" className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-5xl px-4 py-3 text-xs text-slate-500 sm:px-6">
          Research prototype only. Not for clinical diagnosis, prescribing, or real-world patient care.
        </div>
      </footer>
    </div>
  );
}
