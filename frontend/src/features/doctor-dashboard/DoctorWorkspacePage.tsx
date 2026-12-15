export function DoctorWorkspacePage() {
  return (
    <section aria-labelledby="doctor-heading" className="space-y-4">
      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <span className="inline-block rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
          Placeholder Route
        </span>
        <h1 id="doctor-heading" className="mt-2 text-2xl font-semibold text-slate-900">
          Doctor Workspace
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          This is the Sprint 1 skeleton for the clinician review workspace. Patient facts,
          applicability evaluations, co-applicability findings, evidence spans, and approval
          controls will be integrated in later sprints.
        </p>
      </div>
    </section>
  );
}
