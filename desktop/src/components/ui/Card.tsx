import type { ReactNode } from "react";

export default function Card({
  children,
  className = ""
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`rounded-xl border border-slate-700 bg-slate-900 p-5 ${className}`}>
      {children}
    </section>
  );
}
