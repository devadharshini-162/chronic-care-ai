interface DemoPlaceholderPageProps {
  title: string;
  description: string;
}

export function DemoPlaceholderPage({ title, description }: DemoPlaceholderPageProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-surface p-6 shadow-xs space-y-2">
      <span className="inline-block rounded-full bg-lavender-soft px-2.5 py-0.5 text-xs font-medium text-lavender">
        Synthetic Demo Placeholder
      </span>
      <h2 className="text-xl font-semibold text-ink">{title}</h2>
      <p className="text-sm text-muted">{description}</p>
    </section>
  );
}
