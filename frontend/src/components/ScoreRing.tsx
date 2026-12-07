export function ScoreRing({
  score,
  label,
  title,
  accent = 'blue',
}: {
  score: number
  label: string
  title: string
  accent?: 'blue' | 'green'
}) {
  const clamped = Math.max(0, Math.min(100, score))
  const strokeColor =
    clamped >= 75
      ? accent === 'green'
        ? '#16A34A'
        : '#2563EB'
      : clamped >= 50
        ? '#F59E0B'
        : '#DC2626'

  const radius = 36
  const circumference = 2 * Math.PI * radius
  const dashOffset = circumference - (clamped / 100) * circumference

  return (
    <div className="flex items-center gap-4">
      <div className="relative w-24 h-24 shrink-0">
        <svg className="w-24 h-24 -rotate-90" viewBox="0 0 88 88">
          <circle cx="44" cy="44" r={radius} fill="none" stroke="#E2E8F0" strokeWidth="8" />
          <circle
            cx="44"
            cy="44"
            r={radius}
            fill="none"
            stroke={strokeColor}
            strokeWidth="8"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-xl font-bold text-slate-900">{clamped}</span>
          <span className="text-[10px] uppercase tracking-wider text-slate-500">/100</span>
        </div>
      </div>
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</p>
        <p className="text-base font-bold text-slate-900 mt-0.5">{label}</p>
      </div>
    </div>
  )
}
