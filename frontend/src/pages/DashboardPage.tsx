import type { HealthStatus, Project } from '../types';

export type NavSection =
  | 'dashboard'
  | 'trend_discovery'
  | 'saved_ideas'
  | 'scriptwriter'
  | 'script_workspace'
  | 'voiceover_studio'
  | 'storyboard_studio'
  | 'ai_providers'
  | 'projects'
  | 'profiles'
  | 'settings';

interface DashboardPageProps {
  health: HealthStatus | null;
  projects: Project[];
  onCreateProject: () => void;
  onEditProject: (project: Project) => void;
  onNavigate: (section: NavSection) => void;
}

const PLATFORM_LABELS: Record<Project['platform'], string> = {
  youtube_shorts: 'YouTube Shorts',
  instagram_reels: 'Instagram Reels',
  tiktok: 'TikTok',
};

const WORKFLOW_STAGES = [
  { label: '1. Ideas & Trends', state: 'Phase 2 Active' },
  { label: '2. Research & Sources', state: 'Phase 2 Active' },
  { label: '3. Script & Fact-Check', state: 'Phase 3 Active' },
  { label: '4. Voiceover Studio', state: 'Phase 4 Active' },
  { label: '5. Storyboard Studio', state: 'Phase 5.1 Active' },
  { label: '6. Review & Export', state: 'Approval-Gated' },
];

export function DashboardPage({
  health,
  projects,
  onCreateProject,
  onEditProject,
  onNavigate,
}: DashboardPageProps) {
  const recentProjects = projects.slice(0, 5);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Studio Dashboard</h1>
          <p className="page-subtitle">
            Local-first workspace for short-form video production. Create. Edit. Review. Publish.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={onCreateProject}>
          + Create New Project
        </button>
      </div>

      <div className="grid-3">
        <div className="card">
          <div className="stat-label">Backend API</div>
          <div className="stat-value">
            {health ? (
              <span className="badge badge-ok">Online · v{health.app_version}</span>
            ) : (
              <span className="badge badge-danger">Unavailable</span>
            )}
          </div>
          <div className="stat-meta">FastAPI local server</div>
        </div>

        <div className="card">
          <div className="stat-label">SQLite Database</div>
          <div className="stat-value">
            {health?.database_connected ? (
              <span className="badge badge-ok">Connected</span>
            ) : (
              <span className="badge badge-danger">Disconnected</span>
            )}
          </div>
          <div className="stat-meta">
            {health ? `${health.project_count} projects · ${health.profile_count} profiles` : 'Checking...'}
          </div>
        </div>

        <div className="card">
          <div className="stat-label">FFmpeg Media Engine</div>
          <div className="stat-value">
            {health?.ffmpeg_available ? (
              <span className="badge badge-ok">Ready</span>
            ) : (
              <span className="badge badge-warn">Not Detected</span>
            )}
          </div>
          <div className="stat-meta">
            {health?.ffmpeg_version ?? 'Install FFmpeg or set path in Settings'}
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Recent Projects</h2>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigate('projects')}
            >
              View All
            </button>
          </div>

          {recentProjects.length === 0 ? (
            <p className="page-subtitle">
              No projects yet. Create your first short-form video project to get started.
            </p>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Platform</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {recentProjects.map((project) => (
                    <tr key={project.id}>
                      <td>
                        <strong>{project.name}</strong>
                        <div className="stat-meta" style={{ marginTop: 2 }}>
                          {project.aspect_ratio} · {project.target_duration}s
                        </div>
                      </td>
                      <td>{PLATFORM_LABELS[project.platform]}</td>
                      <td>
                        <span className="badge badge-neutral">{project.status}</span>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => onEditProject(project)}
                        >
                          Edit
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Quick Access & Workflow</h2>
          </div>

          <div className="actions-row" style={{ flexWrap: 'wrap', marginBottom: 18 }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onNavigate('trend_discovery')}
            >
              Trend Discovery
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onNavigate('saved_ideas')}
            >
              Saved Ideas
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onNavigate('projects')}
            >
              Manage Projects
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onNavigate('profiles')}
            >
              Creator Profiles
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onNavigate('settings')}
            >
              App Settings
            </button>
          </div>

          <div className="stat-label">Production Pipeline Modules</div>
          <div className="workflow-chips">
            {WORKFLOW_STAGES.map((stage) => (
              <div key={stage.label} className="workflow-chip">
                <strong>{stage.label}</strong> · {stage.state}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
