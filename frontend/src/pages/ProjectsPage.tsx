import { useState } from 'react';
import type { PlatformType, Project } from '../types';

interface ProjectsPageProps {
  projects: Project[];
  onCreateProject: () => void;
  onEditProject: (project: Project) => void;
  onDeleteProject: (id: number) => Promise<void>;
}

const PLATFORM_LABELS: Record<PlatformType, string> = {
  youtube_shorts: 'YouTube Shorts',
  instagram_reels: 'Instagram Reels',
  tiktok: 'TikTok',
};

export function ProjectsPage({
  projects,
  onCreateProject,
  onEditProject,
  onDeleteProject,
}: ProjectsPageProps) {
  const [platformFilter, setPlatformFilter] = useState<string>('all');
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const filtered =
    platformFilter === 'all'
      ? projects
      : projects.filter((p) => p.platform === platformFilter);

  const handleDelete = async (project: Project) => {
    setDeletingId(project.id);
    try {
      await onDeleteProject(project.id);
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Projects</h1>
          <p className="page-subtitle">
            Create, configure, and manage short-form video projects stored locally in SQLite.
          </p>
        </div>
        <div className="actions-row">
          <select
            aria-label="Filter by platform"
            className="select"
            style={{ width: 180 }}
            value={platformFilter}
            onChange={(e) => setPlatformFilter(e.target.value)}
          >
            <option value="all">All Platforms</option>
            <option value="youtube_shorts">YouTube Shorts</option>
            <option value="instagram_reels">Instagram Reels</option>
            <option value="tiktok">TikTok</option>
          </select>
          <button type="button" className="btn btn-primary" onClick={onCreateProject}>
            + New Project
          </button>
        </div>
      </div>

      <div className="card">
        {filtered.length === 0 ? (
          <p className="page-subtitle">
            No matching projects found. Click <strong>+ New Project</strong> to create one.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Platform</th>
                  <th>Niche / Language</th>
                  <th>Format</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((project) => (
                  <tr key={project.id}>
                    <td>
                      <strong>{project.name}</strong>
                      {project.description && (
                        <div className="stat-meta" style={{ marginTop: 2 }}>
                          {project.description}
                        </div>
                      )}
                    </td>
                    <td>{PLATFORM_LABELS[project.platform]}</td>
                    <td>
                      {project.niche || 'General'} · {project.language.toUpperCase()}
                    </td>
                    <td>
                      {project.aspect_ratio} · {project.target_duration}s
                    </td>
                    <td>
                      <span className="badge badge-accent">{project.status}</span>
                    </td>
                    <td>
                      <div className="actions-row">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => onEditProject(project)}
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          disabled={deletingId === project.id}
                          onClick={() => handleDelete(project)}
                        >
                          {deletingId === project.id ? 'Deleting...' : 'Delete'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
