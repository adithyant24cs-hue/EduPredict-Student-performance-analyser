type Props = {
  title: string;
  value: string | number;
  description?: string;
};

export default function StatCard({ title, value, description }: Props) {
  return (
    <div className="rounded-xl border border-slate-700 bg-slate-900 p-5">
      <p className="text-sm text-slate-400">{title}</p>
      <h2 className="mt-2 text-3xl font-bold text-white">{value}</h2>
      {description && (
        <p className="mt-2 text-xs text-slate-400">{description}</p>
      )}
    </div>
  );
}
