import type { ReactNode } from "react";

export function Panel({
  title,
  actions,
  children,
}: {
  title: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="border border-graphite-700 bg-graphite-900">
      <header className="flex items-center justify-between border-b border-graphite-700 px-3 py-2">
        <h2 className="text-xs font-semibold uppercase tracking-widest text-gray-400">{title}</h2>
        {actions}
      </header>
      <div className="p-3">{children}</div>
    </section>
  );
}
