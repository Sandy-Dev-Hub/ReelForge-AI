import type { ProjectVoiceoverState } from '../../types';

interface AudioTimelineProps {
  timeline: ProjectVoiceoverState['timeline'];
}

export function AudioTimeline({ timeline }: AudioTimelineProps) {
  if (!timeline.scenes || timeline.scenes.length === 0) {
    return (
      <p className="stat-meta">
        Timeline will appear once scenes are imported and audio durations are measured.
      </p>
    );
  }

  return (
    <div>
      <div className="actions-row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
        <span className="stat-label">Audio Timeline</span>
        <span className="stat-meta">Total: {timeline.total_duration_seconds.toFixed(2)}s</span>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        {timeline.scenes.map((sc) => (
          <div
            key={sc.scene_id}
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              padding: '6px 10px',
              backgroundColor: 'var(--bg-input)',
              borderRadius: 'var(--radius-sm)',
              border: '1px solid var(--border-subtle)',
              fontSize: '0.82rem',
            }}
          >
            <div>
              <strong>{sc.scene_id}</strong> · {sc.speaker}
            </div>
            <div className="stat-meta">
              {sc.start_seconds.toFixed(2)}s → {sc.end_seconds.toFixed(2)}s ({sc.actual_duration_seconds.toFixed(2)}s)
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
