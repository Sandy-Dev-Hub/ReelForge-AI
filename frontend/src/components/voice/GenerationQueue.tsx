import type { AudioJob } from '../../types';

interface GenerationQueueProps {
  jobs: AudioJob[];
  onCancel: (jobId: number) => Promise<void>;
  onRetry: (jobId: number) => Promise<void>;
}

export function GenerationQueue({ jobs, onCancel, onRetry }: GenerationQueueProps) {
  if (jobs.length === 0) {
    return null;
  }

  return (
    <div style={{ marginTop: 14 }}>
      <div className="stat-label">Generation Queue</div>
      {jobs.slice(0, 4).map((job) => (
        <div
          key={job.id}
          style={{
            padding: '8px 10px',
            borderRadius: 'var(--radius-sm)',
            backgroundColor: 'var(--bg-input)',
            border: '1px solid var(--border-subtle)',
            marginBottom: 6,
          }}
        >
          <div className="actions-row" style={{ justifyContent: 'space-between' }}>
            <span style={{ fontSize: '0.82rem' }}>
              Job #{job.id} · {job.completed_count}/{job.total_count} scenes
            </span>
            <div className="actions-row">
              <span
                className={`badge ${
                  job.status === 'completed'
                    ? 'badge-ok'
                    : job.status === 'failed'
                      ? 'badge-danger'
                      : 'badge-accent'
                }`}
              >
                {job.status}
              </span>
              {(job.status === 'queued' || job.status === 'processing') && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => void onCancel(job.id)}
                >
                  Cancel
                </button>
              )}
              {job.status === 'failed' && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => void onRetry(job.id)}
                >
                  Retry
                </button>
              )}
            </div>
          </div>
          {job.error_message && (
            <div className="stat-meta" style={{ color: 'var(--danger)' }}>
              {job.error_message}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
