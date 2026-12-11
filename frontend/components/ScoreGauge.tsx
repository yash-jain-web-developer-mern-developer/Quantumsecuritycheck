const COLORS: Record<string, string> = {
  A: "#34d399", B: "#a3e635", C: "#facc15", D: "#fb923c", F: "#f87171",
};

export default function ScoreGauge({ score, grade, size = 240 }: { score: number; grade: string; size?: number }) {
  const r = 90, cx = 110, cy = 110;
  const circ = Math.PI * r; // half circle
  const pct = Math.max(0, Math.min(100, score)) / 100;
  const color = COLORS[grade] || "#7c6cff";
  return (
    <div style={{ width: size }} className="relative mx-auto">
      <svg viewBox="0 0 220 130" className="w-full" role="img" aria-label={`Grade ${grade}, score ${score} out of 100`}>
        <path d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`} fill="none" stroke="#1e2a4a" strokeWidth="16" strokeLinecap="round" />
        <path
          d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
          fill="none" stroke={color} strokeWidth="16" strokeLinecap="round"
          strokeDasharray={`${circ * pct} ${circ}`}
          style={{ transition: "stroke-dasharray 1s ease" }}
        />
      </svg>
      <div className="absolute inset-x-0 bottom-0 text-center">
        <div className="text-6xl font-extrabold leading-none" style={{ color }}>{grade}</div>
        <div className="mt-1 text-sm text-slate-400"><b className="text-slate-200">{score}</b> / 100</div>
      </div>
    </div>
  );
}
