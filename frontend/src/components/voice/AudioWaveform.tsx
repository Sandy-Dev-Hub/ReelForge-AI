interface AudioWaveformProps {
  peaks: number[];
  label?: string;
}

export function AudioWaveform({ peaks, label = 'Audio Waveform' }: AudioWaveformProps) {
  if (!peaks || peaks.length === 0) {
    return (
      <div
        style={{
          backgroundColor: 'var(--bg-input)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-sm)',
          padding: '18px 12px',
          textAlign: 'center',
          fontSize: '0.82rem',
          color: 'var(--text-muted)',
        }}
      >
        No waveform data yet. Generate or import audio to render real FFmpeg peaks.
      </div>
    );
  }

  return (
    <div>
      <div className="stat-label">{label}</div>
      <div
        aria-label={label}
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 2,
          height: 64,
          padding: '8px 10px',
          backgroundColor: 'var(--bg-input)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-sm)',
          overflow: 'hidden',
        }}
      >
        {peaks.map((amp, idx) => {
          const heightPct = Math.max(8, Math.round(amp * 100));
          return (
            <div
              key={idx}
              style={{
                flex: 1,
                height: `${heightPct}%`,
                backgroundColor: 'var(--accent)',
                borderRadius: 2,
                opacity: 0.85,
              }}
            />
          );
        })}
      </div>
    </div>
  );
}
