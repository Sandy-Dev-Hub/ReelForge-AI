import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { api, scriptApi } from './services/api';

vi.mock('./services/api', () => ({
  api: {
    getHealth: vi.fn(),
    listProjects: vi.fn(),
    listProfiles: vi.fn(),
    getSettings: vi.fn(),
    createProject: vi.fn(),
    updateProject: vi.fn(),
    deleteProject: vi.fn(),
    createProfile: vi.fn(),
    updateProfile: vi.fn(),
    deleteProfile: vi.fn(),
    updateSettings: vi.fn(),
    listResearchProviders: vi.fn(),
    searchTrends: vi.fn(),
    listSavedIdeas: vi.fn(),
    saveIdea: vi.fn(),
    deleteSavedIdea: vi.fn(),
    getOpportunities: vi.fn(),
  },
  scriptApi: {
    listAIProviders: vi.fn(),
    listScripts: vi.fn(),
    updateAIProvider: vi.fn(),
    removeAIProviderKey: vi.fn(),
    testAIProvider: vi.fn(),
    analyzeTopic: vi.fn(),
    generateScript: vi.fn(),
    updateScript: vi.fn(),
    deleteScript: vi.fn(),
    generateHooks: vi.fn(),
    factCheckScript: vi.fn(),
    reviewClaim: vi.fn(),
    listScriptVersions: vi.fn(),
    restoreScriptVersion: vi.fn(),
    exportScriptUrl: vi.fn(),
    listAutoResearchProviders: vi.fn(),
    runAutoResearch: vi.fn(),
  },
}));

const mockedApi = vi.mocked(api);
const mockedScriptApi = vi.mocked(scriptApi);

describe('ReelForge AI App', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedApi.getHealth.mockResolvedValue({
      status: 'ok',
      app_name: 'ReelForge AI',
      app_version: '0.1.0',
      database_connected: true,
      ffmpeg_available: true,
      ffmpeg_version: 'ffmpeg version 9.0.1',
      pillow_version: '11.0.0',
      project_count: 1,
      profile_count: 1,
    });
    mockedApi.listProjects.mockResolvedValue([
      {
        id: 1,
        name: 'Ocean Depth Facts',
        description: 'Quick 60s ocean explainer',
        platform: 'youtube_shorts',
        niche: 'Science',
        language: 'en',
        target_duration: 60,
        aspect_ratio: '9:16',
        status: 'draft',
        profile_id: 1,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);
    mockedApi.listProfiles.mockResolvedValue([
      {
        id: 1,
        channel_name: 'StoryRush Studio',
        niche: 'Science & History',
        default_language: 'en',
        preferred_tone: 'Energetic',
        caption_style: 'bold-centered-highlight',
        brand_colors: { primary: '#F97316', secondary: '#18181B', text: '#FAFAFA' },
        preferred_aspect_ratio: '9:16',
        output_folder: './storage/exports/storyrush-studio',
        is_example: true,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);
    mockedApi.getSettings.mockResolvedValue({
      id: 1,
      storage_location: './storage',
      temp_cleanup_enabled: true,
      preview_resolution: '480p',
      sequential_media_processing: true,
      ffmpeg_path: '',
      require_publish_approval: true,
      ai_provider: 'none',
      tts_provider: 'none',
      research_provider: 'none',
      image_provider: 'none',
      updated_at: '2026-12-01T00:00:00Z',
    });
    mockedApi.listResearchProviders.mockResolvedValue([
      {
        id: 'manual',
        name: 'Manual Topic Research',
        available: true,
        requires_api_key: false,
        configured: true,
        reason: 'Ready',
        limitations: '',
      },
    ]);
    mockedApi.listSavedIdeas.mockResolvedValue([]);
    mockedScriptApi.listAIProviders.mockResolvedValue([
      {
        id: 'gemini',
        name: 'Google Gemini API',
        tier: 'free_tier',
        available: false,
        configured: false,
        is_active: false,
        requires_api_key: true,
        has_api_key: false,
        default_model: 'gemini-2.5-flash',
        selected_model: 'gemini-2.5-flash',
        available_models: ['gemini-2.5-flash'],
        base_url: 'https://generativelanguage.googleapis.com/v1beta',
        reason: 'Gemini API key not configured.',
        limitations: 'Subject to free tier limits.',
        storage_mode: 'os_keyring',
        storage_note: 'OS Credential Manager active.',
      },
    ]);
    mockedScriptApi.listScripts.mockResolvedValue([]);
    mockedScriptApi.listAutoResearchProviders.mockResolvedValue([]);
  });

  it('renders dashboard with system status and recent projects', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Studio Dashboard')).toBeInTheDocument();
    });

    expect(screen.getByText('Connected')).toBeInTheDocument();
    expect(screen.getByText('Ready')).toBeInTheDocument();
    expect(screen.getByText('Ocean Depth Facts')).toBeInTheDocument();
  });

  it('opens Create New Project modal and submits a new project', async () => {
    mockedApi.createProject.mockResolvedValue({
      id: 2,
      name: 'Black Hole Myth',
      description: 'Debunking black hole myths',
      platform: 'tiktok',
      niche: 'Space',
      language: 'en',
      target_duration: 45,
      aspect_ratio: '9:16',
      status: 'draft',
      profile_id: null,
      created_at: '2026-12-01T00:00:00Z',
      updated_at: '2026-12-01T00:00:00Z',
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('+ Create New Project')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('+ Create New Project'));
    fireEvent.change(screen.getByLabelText('Project Name'), {
      target: { value: 'Black Hole Myth' },
    });
    fireEvent.change(screen.getByLabelText('Platform'), {
      target: { value: 'tiktok' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create Project' }));

    await waitFor(() => {
      expect(mockedApi.createProject).toHaveBeenCalledWith(
        expect.objectContaining({
          name: 'Black Hole Myth',
          platform: 'tiktok',
        })
      );
    });
  });

  it('navigates to Trend Discovery, searches, and displays Not enough data honestly', async () => {
    mockedApi.searchTrends.mockResolvedValue({
      trends: [
        {
          trend_id: 'abc123',
          topic_key: 'deep ocean',
          title: 'Deep Ocean Bioluminescence',
          summary: 'Manual research anchor for deep ocean.',
          platform: 'youtube',
          providers: ['manual'],
          sources: [
            {
              name: 'Wikipedia',
              url: 'https://en.wikipedia.org/wiki/Bioluminescence',
              provider: 'manual',
            },
          ],
          published_at: null,
          observed_at: '2026-12-01T00:00:00Z',
          keywords: ['ocean', 'bioluminescence'],
          observed_metrics: {},
          unavailable_metrics: ['view_count', 'search_volume'],
          calculated_metrics: {},
          why_interesting: 'Limited public metrics available; treat as an exploratory research lead.',
          data_confidence: 'low',
          trend_score: null,
          score_status: 'Not enough data',
          score_factors: [],
        },
      ],
      total: 1,
      providers_used: ['manual'],
      warnings: [],
      cached: false,
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Studio Dashboard')).toBeInTheDocument();
    });

    fireEvent.click(screen.getAllByRole('button', { name: 'Trend Discovery' })[0]);
    fireEvent.change(screen.getByLabelText('Keyword or Topic'), {
      target: { value: 'Deep Ocean' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Discover Trends' }));

    await waitFor(() => {
      expect(screen.getByText('Deep Ocean Bioluminescence')).toBeInTheDocument();
    });
    expect(screen.getByText('Not enough data')).toBeInTheDocument();
  });

  it('navigates to AI Scriptwriter and shows setup notice when no AI provider is active', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Studio Dashboard')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'AI Scriptwriter' }));
    expect(screen.getByText(/No active AI provider is configured/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Configure AI Provider' }));
    expect(screen.getByText('AI Provider Manager')).toBeInTheDocument();
    expect(screen.getByText('Google Gemini API')).toBeInTheDocument();
  });
});
