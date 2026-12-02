import { useState } from 'react';
import { api } from '../services/api';
import type { OpportunityResponse, ProjectInput, SavedIdea } from '../types';

interface SavedIdeasPageProps {
  ideas: SavedIdea[];
  onDeleteIdea: (id: number) => Promise<void>;
  onAddToProject: (prefill: Partial<ProjectInput>) => void;
}

export function SavedIdeasPage({ ideas, onDeleteIdea, onAddToProject }: SavedIdeasPageProps) {
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [selectedIdea, setSelectedIdea] = useState<SavedIdea | null>(null);
  const [angles, setAngles] = useState<OpportunityResponse | null>(null);

  const handleDelete = async (id: number) => {
    setDeletingId(id);
    try {
      await onDeleteIdea(id);
    } finally {
      setDeletingId(null);
    }
  };

  const handleViewAngles = async (idea: SavedIdea) => {
    setSelectedIdea(idea);
    setAngles(null);
    try {
      const res = await api.getOpportunities({
        topic: idea.title,
        niche: idea.niche,
        keywords: idea.keywords,
      });
      setAngles(res);
    } catch {
      setAngles(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Saved Ideas</h1>
          <p className="page-subtitle">
            Content opportunities saved from Trend Discovery, ready to convert into projects.
          </p>
        </div>
      </div>

      {ideas.length === 0 ? (
        <div className="card">
          <p className="page-subtitle">
            No saved ideas yet. Use <strong>Trend Discovery</strong> to research topics and save promising angles.
          </p>
        </div>
      ) : (
        <div className="grid-2">
          {ideas.map((idea) => (
            <div key={idea.id} className="card">
              <div className="card-header">
                <div>
                  <h3 className="card-title">{idea.title}</h3>
                  <div className="stat-meta">
                    {idea.platform.toUpperCase()} · {idea.niche || 'General'} · Saved{' '}
                    {new Date(idea.created_at).toLocaleDateString()}
                  </div>
                </div>
                <span
                  className={`badge ${
                    idea.trend_score !== null ? 'badge-accent' : 'badge-neutral'
                  }`}
                >
                  {idea.trend_score !== null
                    ? `Score: ${idea.trend_score}/100`
                    : idea.score_status}
                </span>
              </div>

              <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
                {idea.summary}
              </p>

              <div className="actions-row" style={{ flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => void handleViewAngles(idea)}
                >
                  View Angles
                </button>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() =>
                    onAddToProject({
                      name: idea.title.slice(0, 140),
                      description: idea.summary,
                      niche: idea.niche,
                      profile_id: idea.profile_id,
                    })
                  }
                >
                  Add to Project
                </button>
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  disabled={deletingId === idea.id}
                  onClick={() => void handleDelete(idea.id)}
                >
                  {deletingId === idea.id ? 'Removing...' : 'Delete'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {selectedIdea && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Saved Idea Angles">
          <div className="modal-panel" style={{ maxWidth: 680 }}>
            <div className="card-header">
              <h2 className="card-title">{selectedIdea.title}</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setSelectedIdea(null)}
              >
                Close
              </button>
            </div>
            {angles ? (
              <div>
                <div className="stat-meta" style={{ marginBottom: 10 }}>
                  {angles.generation_mode}
                </div>
                {angles.angles.map((a) => (
                  <div
                    key={a.angle_type}
                    style={{ padding: '8px 0', borderBottom: '1px solid var(--border-subtle)' }}
                  >
                    <strong style={{ color: 'var(--accent)' }}>{a.angle_type}:</strong> {a.headline}
                    <div className="stat-meta">Hook: {a.hook_idea}</div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="stat-meta">Loading angles...</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
