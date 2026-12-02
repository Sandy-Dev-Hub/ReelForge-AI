import { useCallback, useEffect, useState } from 'react';
import { ProjectModal } from './components/ProjectModal';
import { AIProvidersPage } from './pages/AIProvidersPage';
import { DashboardPage, type NavSection } from './pages/DashboardPage';
import { ProfilesPage } from './pages/ProfilesPage';
import { ProjectsPage } from './pages/ProjectsPage';
import { SavedIdeasPage } from './pages/SavedIdeasPage';
import { ScriptWorkspacePage } from './pages/ScriptWorkspacePage';
import { ScriptwriterPage } from './pages/ScriptwriterPage';
import { SettingsPage } from './pages/SettingsPage';
import { StoryboardStudioPage } from './pages/StoryboardStudioPage';
import { TrendDiscoveryPage } from './pages/TrendDiscoveryPage';
import { VoiceoverStudioPage } from './pages/VoiceoverStudioPage';
import { api, scriptApi } from './services/api';
import type {
  AIProviderView,
  AppSettings,
  CreatorProfile,
  CreatorProfileInput,
  HealthStatus,
  Project,
  ProjectInput,
  ProviderStatus,
  SavedIdea,
  Script,
  TrendItem,
} from './types';

export function App() {
  const [section, setSection] = useState<NavSection>('dashboard');
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [profiles, setProfiles] = useState<CreatorProfile[]>([]);
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [providers, setProviders] = useState<ProviderStatus[]>([]);
  const [savedIdeas, setSavedIdeas] = useState<SavedIdea[]>([]);
  const [aiProviders, setAiProviders] = useState<AIProviderView[]>([]);
  const [scripts, setScripts] = useState<Script[]>([]);
  const [selectedScriptId, setSelectedScriptId] = useState<number | null>(null);

  const [draftTopic, setDraftTopic] = useState('');
  const [draftSources, setDraftSources] = useState<Array<Record<string, unknown>>>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<Project | null>(null);
  const [projectPrefill, setProjectPrefill] = useState<Partial<ProjectInput> | null>(null);

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const [h, proj, prof, cfg, prov, ideas, aiProv, scriptList] = await Promise.all([
        api.getHealth(),
        api.listProjects(),
        api.listProfiles(),
        api.getSettings(),
        api.listResearchProviders(),
        api.listSavedIdeas(),
        scriptApi.listAIProviders(),
        scriptApi.listScripts(),
      ]);
      setHealth(h);
      setProjects(proj);
      setProfiles(prof);
      setSettings(cfg);
      setProviders(prov);
      setSavedIdeas(ideas);
      setAiProviders(aiProv);
      setScripts(scriptList);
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

  const openCreateProject = (prefill?: Partial<ProjectInput>) => {
    setEditingProject(null);
    setProjectPrefill(prefill ?? null);
    setModalOpen(true);
  };

  const openEditProject = (project: Project) => {
    setEditingProject(project);
    setProjectPrefill(null);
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

  const handleSaveIdea = async (
    trend: TrendItem,
    niche: string,
    profileId: number | null
  ) => {
    await api.saveIdea({
      trend_id: trend.trend_id,
      title: trend.title,
      summary: trend.summary,
      platform: trend.platform,
      niche,
      keywords: trend.keywords,
      sources: trend.sources,
      observed_metrics: trend.observed_metrics,
      trend_score: trend.trend_score,
      score_status: trend.score_status,
      score_factors: trend.score_factors,
      why_interesting: trend.why_interesting,
      data_confidence: trend.data_confidence,
      profile_id: profileId,
    });
    await loadAll();
  };

  const handleDeleteIdea = async (id: number) => {
    await api.deleteSavedIdea(id);
    await loadAll();
  };

  const handleGenerateScriptFromTrend = (trend: TrendItem) => {
    setDraftTopic(trend.title);
    setDraftSources(
      trend.sources.map((s) => ({
        name: s.name,
        url: s.url,
        summary: trend.summary,
      }))
    );
    setSection('scriptwriter');
  };

  const handleScriptCreated = (script: Script) => {
    setScripts((prev) => [script, ...prev]);
    setSelectedScriptId(script.id);
    setSection('script_workspace');
  };

  const handleScriptUpdated = (updated: Script) => {
    setScripts((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
  };

  const handleScriptDeleted = async (id: number) => {
    await scriptApi.deleteScript(id);
    setScripts((prev) => prev.filter((s) => s.id !== id));
    if (selectedScriptId === id) setSelectedScriptId(null);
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
            className={`nav-btn ${section === 'trend_discovery' ? 'active' : ''}`}
            onClick={() => setSection('trend_discovery')}
          >
            <span>Trend Discovery</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${section === 'saved_ideas' ? 'active' : ''}`}
            onClick={() => setSection('saved_ideas')}
          >
            <span>Saved Ideas</span>
            <span className="badge badge-neutral">{savedIdeas.length}</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${section === 'scriptwriter' ? 'active' : ''}`}
            onClick={() => setSection('scriptwriter')}
          >
            <span>AI Scriptwriter</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${section === 'script_workspace' ? 'active' : ''}`}
            onClick={() => setSection('script_workspace')}
          >
            <span>Script Workspace</span>
            <span className="badge badge-neutral">{scripts.length}</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${section === 'voiceover_studio' ? 'active' : ''}`}
            onClick={() => setSection('voiceover_studio')}
          >
            <span>Voiceover Studio</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${section === 'storyboard_studio' ? 'active' : ''}`}
            onClick={() => setSection('storyboard_studio')}
          >
            <span>Storyboard Studio</span>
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
            className={`nav-btn ${section === 'ai_providers' ? 'active' : ''}`}
            onClick={() => setSection('ai_providers')}
          >
            <span>AI Providers</span>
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
          <div>Local-First · Phase 3</div>
          <div>Explicit approval required before publishing.</div>
        </div>
      </aside>

      <main className="main-content">
        {error && (
          <div
            className="alert-banner alert-error"
            role="alert"
            style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}
          >
            <span>{error}</span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => void loadAll()}
            >
              Retry Connection
            </button>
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
                onCreateProject={() => openCreateProject()}
                onEditProject={openEditProject}
                onNavigate={setSection}
              />
            )}
            {section === 'trend_discovery' && (
              <TrendDiscoveryPage
                profiles={profiles}
                providers={providers}
                onSaveIdea={handleSaveIdea}
                onAddToProject={(prefill) => openCreateProject(prefill)}
                onGenerateScript={handleGenerateScriptFromTrend}
              />
            )}
            {section === 'saved_ideas' && (
              <SavedIdeasPage
                ideas={savedIdeas}
                onDeleteIdea={handleDeleteIdea}
                onAddToProject={(prefill) => openCreateProject(prefill)}
              />
            )}
            {section === 'scriptwriter' && (
              <ScriptwriterPage
                profiles={profiles}
                projects={projects}
                savedIdeas={savedIdeas}
                aiProviders={aiProviders}
                initialTopic={draftTopic}
                initialSources={draftSources}
                onOpenAIProviders={() => setSection('ai_providers')}
                onScriptCreated={handleScriptCreated}
              />
            )}
            {section === 'script_workspace' && (
              <ScriptWorkspacePage
                scripts={scripts}
                selectedScriptId={selectedScriptId}
                onSelectScript={setSelectedScriptId}
                onScriptUpdated={handleScriptUpdated}
                onScriptDeleted={handleScriptDeleted}
                onOpenVoiceoverStudio={(script) => {
                  setSelectedScriptId(script.id);
                  setSection('voiceover_studio');
                }}
              />
            )}
            {section === 'voiceover_studio' && (
              <VoiceoverStudioPage
                projects={projects}
                scripts={scripts}
                initialScriptId={selectedScriptId}
              />
            )}
            {section === 'storyboard_studio' && (
              <StoryboardStudioPage
                projects={projects}
                scripts={scripts}
                aiProviders={aiProviders}
                initialScriptId={selectedScriptId}
              />
            )}
            {section === 'ai_providers' && (
              <AIProvidersPage providers={aiProviders} onRefresh={setAiProviders} />
            )}
            {section === 'projects' && (
              <ProjectsPage
                projects={projects}
                onCreateProject={() => openCreateProject()}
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
          prefill={projectPrefill}
          profiles={profiles}
          onClose={() => setModalOpen(false)}
          onSave={handleSaveProject}
        />
      )}
    </div>
  );
}

export default App;
