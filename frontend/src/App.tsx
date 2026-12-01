import { useCallback, useEffect, useState } from 'react';
import { ProjectModal } from './components/ProjectModal';
import { DashboardPage, type NavSection } from './pages/DashboardPage';
import { ProfilesPage } from './pages/ProfilesPage';
import { ProjectsPage } from './pages/ProjectsPage';
import { SettingsPage } from './pages/SettingsPage';
import { api } from './services/api';
import type {
  AppSettings,
  CreatorProfile,
  CreatorProfileInput,
  HealthStatus,
  Project,
  ProjectInput,
} from './types';

export function App() {
  const [section, setSection] = useState<NavSection>('dashboard');
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [profiles, setProfiles] = useState<CreatorProfile[]>([]);
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<Project | null>(null);

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const [h, proj, prof, cfg] = await Promise.all([
        api.getHealth(),
        api.listProjects(),
        api.listProfiles(),
        api.getSettings(),
      ]);
      setHealth(h);
      setProjects(proj);
      setProfiles(prof);
      setSettings(cfg);
    } catch (err) {
      setError(
        err instanceof Error
          ? `Unable to reach ReelForge backend: ${err.message}`
          : 'Unable to reach ReelForge backend'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const openCreateProject = () => {
    setEditingProject(null);
    setModalOpen(true);
  };

  const openEditProject = (project: Project) => {
    setEditingProject(project);
    setModalOpen(true);
  };

  const handleSaveProject = async (payload: ProjectInput, existingId?: number) => {
    if (existingId != null) {
      await api.updateProject(existingId, payload);
    } else {
      await api.createProject(payload);
    }
    await loadAll();
  };

  const handleDeleteProject = async (id: number) => {
    await api.deleteProject(id);
    await loadAll();
  };

  const handleCreateProfile = async (data: CreatorProfileInput) => {
    await api.createProfile(data);
    await loadAll();
  };

  const handleUpdateProfile = async (id: number, data: Partial<CreatorProfileInput>) => {
    await api.updateProfile(id, data);
    await loadAll();
  };

  const handleDeleteProfile = async (id: number) => {
    await api.deleteProfile(id);
    await loadAll();
  };

  const handleSaveSettings = async (
    data: Partial<Omit<AppSettings, 'id' | 'updated_at'>>
  ) => {
    const updated = await api.updateSettings(data);
    setSettings(updated);
    const updatedHealth = await api.getHealth();
    setHealth(updatedHealth);
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">
            <span className="brand-mark">RF</span>
            <span>ReelForge AI</span>
          </div>
          <p className="brand-tagline">Create. Edit. Review. Publish.</p>
        </div>

        <div className="nav-section-label">Workspace</div>
        <nav className="nav-list" aria-label="Main navigation">
          <button
            type="button"
            className={`nav-btn ${section === 'dashboard' ? 'active' : ''}`}
            onClick={() => setSection('dashboard')}
          >
            <span>Dashboard</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${section === 'projects' ? 'active' : ''}`}
            onClick={() => setSection('projects')}
          >
            <span>Projects</span>
            <span className="badge badge-neutral">{projects.length}</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${section === 'profiles' ? 'active' : ''}`}
            onClick={() => setSection('profiles')}
          >
            <span>Creator Profiles</span>
            <span className="badge badge-neutral">{profiles.length}</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${section === 'settings' ? 'active' : ''}`}
            onClick={() => setSection('settings')}
          >
            <span>Settings</span>
          </button>
        </nav>

        <div className="sidebar-footer">
          <div>Local-First · Phase 1</div>
          <div>Explicit approval required before publishing.</div>
        </div>
      </aside>

      <main className="main-content">
        {error && (
          <div className="alert-banner alert-error" role="alert">
            {error}
          </div>
        )}

        {loading ? (
          <div className="card">Loading ReelForge AI workspace...</div>
        ) : (
          <>
            {section === 'dashboard' && (
              <DashboardPage
                health={health}
                projects={projects}
                onCreateProject={openCreateProject}
                onEditProject={openEditProject}
                onNavigate={setSection}
              />
            )}
            {section === 'projects' && (
              <ProjectsPage
                projects={projects}
                onCreateProject={openCreateProject}
                onEditProject={openEditProject}
                onDeleteProject={handleDeleteProject}
              />
            )}
            {section === 'profiles' && (
              <ProfilesPage
                profiles={profiles}
                onCreateProfile={handleCreateProfile}
                onUpdateProfile={handleUpdateProfile}
                onDeleteProfile={handleDeleteProfile}
              />
            )}
            {section === 'settings' && (
              <SettingsPage settings={settings} onSaveSettings={handleSaveSettings} />
            )}
          </>
        )}
      </main>

      {modalOpen && (
        <ProjectModal
          initialProject={editingProject}
          profiles={profiles}
          onClose={() => setModalOpen(false)}
          onSave={handleSaveProject}
        />
      )}
    </div>
  );
}

export default App;
