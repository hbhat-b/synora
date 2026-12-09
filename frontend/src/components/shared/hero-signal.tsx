const BAR_COUNT = 56;
const FRAME_COUNT = 5;

function barHeight(index: number): number {
  const position = index / BAR_COUNT;
  const envelope = Math.sin(position * Math.PI) ** 0.6;
  const detail = 0.55 + 0.45 * Math.abs(Math.sin(index * 1.7) * Math.cos(index * 0.43));
  return Math.max(4, Math.round(88 * envelope * detail));
}

/** Decorative illustration: a narration waveform aligned above video frames. */
export function HeroSignal() {
  const bars = Array.from({ length: BAR_COUNT }, (_, index) => barHeight(index));
  return (
    <figure aria-hidden className="border-line bg-surface-sunken relative rounded-xl border p-6">
      <div className="text-ink-subtle flex items-center justify-between pb-4 text-[11px]">
        <span className="font-mono">narration.wav</span>
        <span className="font-mono">00:00:12.480</span>
      </div>
      <svg viewBox={`0 0 ${BAR_COUNT * 6} 100`} className="h-28 w-full" preserveAspectRatio="none">
        <defs>
          <linearGradient id="hero-wave" x1="0" x2="1" y1="0" y2="0">
            <stop offset="0" stopColor="#6366F1" />
            <stop offset="0.55" stopColor="#A78BFA" />
            <stop offset="1" stopColor="#2DD4BF" />
          </linearGradient>
        </defs>
        {bars.map((height, index) => (
          <rect
            key={index}
            x={index * 6 + 1}
            y={50 - height / 2}
            width={3}
            height={height}
            rx={1.5}
            fill="url(#hero-wave)"
            opacity={index < BAR_COUNT * 0.62 ? 1 : 0.35}
          />
        ))}
      </svg>
      <div
        className="mt-5 grid gap-2"
        style={{ gridTemplateColumns: `repeat(${FRAME_COUNT}, 1fr)` }}
      >
        {Array.from({ length: FRAME_COUNT }, (_, index) => (
          <div key={index} className="flex flex-col gap-1.5">
            <div className="border-line bg-surface-raised aspect-video rounded-sm border p-1.5">
              <div className="bg-line-strong h-1 w-1/2 rounded-full" />
              <div className="bg-line mt-1 h-1 w-1/3 rounded-full" />
              <div
                className={`mt-2 h-3 rounded-sm ${index === 2 ? "bg-primary-soft" : "bg-line"}`}
              />
            </div>
            <span className="text-ink-subtle font-mono text-[10px]">Scene {index + 1}</span>
          </div>
        ))}
      </div>
      <div className="bg-teal/70 absolute top-[118px] bottom-14 left-[62%] w-px" />
    </figure>
  );
}
