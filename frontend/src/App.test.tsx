import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { api, scriptApi, storyboardApi, voiceApi } from './services/api';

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
  voiceApi: {
    listProviders: vi.fn(),
    listVoices: vi.fn(),
    saveElevenLabsKey: vi.fn(),
    deleteElevenLabsKey: vi.fn(),
    previewVoice: vi.fn(),
    getProjectVoiceover: vi.fn(),
    importScript: vi.fn(),
    upsertSpeaker: vi.fn(),
    updateScene: vi.fn(),
    cleanScenes: vi.fn(),
    importAudioFile: vi.fn(),
    generateVoiceover: vi.fn(),
    getJobStatus: vi.fn(),
    cancelJob: vi.fn(),
    retryJob: vi.fn(),
    mergeVoiceover: vi.fn(),
    exportAudioUrl: vi.fn(),
  },
  storyboardApi: {
    getHardware: vi.fn(),
    getStoryboard: vi.fn(),
    generate: vi.fn(),
    createShot: vi.fn(),
    updateShot: vi.fn(),
    duplicateShot: vi.fn(),
    deleteShot: vi.fn(),
    reorderShots: vi.fn(),
    exportUrl: vi.fn(() => '/api/projects/1/storyboard/export?download=1'),
  },
}));

const mockedApi = vi.mocked(api);
const mockedScriptApi = vi.mocked(scriptApi);
const mockedVoiceApi = vi.mocked(voiceApi);
const mockedStoryboardApi = vi.mocked(storyboardApi);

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
    mockedVoiceApi.listProviders.mockResolvedValue([
      {
        id: 'edge_tts',
        name: 'Edge TTS (Online, Unofficial)',
        mode: 'online_unofficial',
        available: true,
        configured: true,
        requires_api_key: false,
        has_api_key: false,
        reason: 'Ready',
        limitations: 'Unofficial online service.',
        capabilities: {
          supports_rate: true,
          supports_pitch: true,
          supports_volume: true,
          supports_preview: true,
          supported_formats: ['mp3'],
          supports_word_timings: true,
        },
      },
    ]);
    mockedVoiceApi.listVoices.mockResolvedValue([
      {
        id: 'en-US-AriaNeural',
        name: 'Aria Neural',
        language: 'en-US',
        gender: 'female',
        provider: 'edge_tts',
        model_version: '',
        licence: '',
        notes: '',
      },
    ]);
    mockedVoiceApi.getProjectVoiceover.mockResolvedValue({
      project_id: 1,
      scenes: [
        {
          id: 10,
          project_id: 1,
          script_id: 1,
          script_version: 1,
          scene_number: 1,
          speaker_name: 'Host',
          narration_text: 'Welcome to ReelForge AI.',
          estimated_duration_seconds: 3.5,
          actual_duration_seconds: null,
          pause_seconds: 0.35,
          status: 'pending',
          is_outdated: true,
          error_message: '',
          audio_asset: null,
        },
      ],
      speakers: [
        {
          id: 1,
          project_id: 1,
          speaker_name: 'Host',
          provider: 'edge_tts',
          voice_id: 'en-US-AriaNeural',
          language: 'en',
          rate: 1.0,
          pitch: 0,
          volume: 1.0,
          pause_seconds: 0.35,
          updated_at: '2026-12-02T00:00:00Z',
        },
      ],
      jobs: [],
      timeline: { project_id: 1, total_duration_seconds: 0, scenes: [] },
      merged_audio_path: '',
      merged_waveform_peaks: [],
      total_duration_seconds: 0,
    });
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

  it('navigates to Voiceover Studio and displays scenes, outdated warning, and voice controls', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Studio Dashboard')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Voiceover Studio' }));

    await waitFor(() => {
      expect(screen.getByText('Welcome to ReelForge AI.')).toBeInTheDocument();
    });

    expect(screen.getByText(/outdated audio/i)).toBeInTheDocument();
    expect(screen.getByLabelText('TTS Provider')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Generate All' })).toBeInTheDocument();
  });

  it('navigates to Storyboard Studio, generates shots, and displays provisional timing warning', async () => {
    mockedStoryboardApi.getHardware.mockResolvedValue({
      os_name: 'Windows 11',
      cpu_cores: 8,
      total_ram_mb: 8192,
      available_ram_mb: 3500,
      available_storage_gb: 45.2,
      gpu_available: false,
      gpu_name: 'No dedicated NVIDIA GPU detected',
      ffmpeg_available: true,
      ffprobe_available: true,
      hardware_encoders: ['libx264'],
      recommended_preview_resolution: '480p',
      recommended_max_threads: 2,
      sequential_processing_recommended: true,
      local_ai_video_supported: false,
      recommendations: [],
    });
    mockedStoryboardApi.getStoryboard.mockRejectedValue(
      new Error('Storyboard not yet generated for this project')
    );
    mockedStoryboardApi.generate.mockResolvedValue({
      id: 1,
      project_id: 1,
      script_id: null,
      title: 'Ocean Depth Facts — Storyboard',
      aspect_ratio: '9:16',
      has_provisional_timings: true,
      total_duration_seconds: 8.5,
      generation_mode: 'rule_based',
      ai_provider_used: '',
      ai_model_used: '',
      created_at: '2026-12-01T00:00:00Z',
      updated_at: '2026-12-01T00:00:00Z',
      available_visual_types: ['stock_image'],
      available_authenticity_levels: ['licensed_stock'],
      shots: [
        {
          id: 11,
          storyboard_id: 1,
          scene_number: 1,
          shot_order: 1,
          scene_title: 'Mariana Trench Opening',
          narration_text: 'The deepest part of the ocean is nearly 11 kilometers down.',
          speaker_name: 'Narrator',
          start_seconds: 0,
          duration_seconds: 8.5,
          is_provisional_timing: true,
          visual_type: 'stock_image',
          visual_authenticity: 'licensed_stock',
          visual_description: 'Deep ocean abyssal zone illustration',
          image_prompt: 'Deep ocean trench',
          video_prompt: 'Slow push-in underwater',
          stock_query: 'deep ocean underwater',
          camera_movement: 'Slow push-in',
          transition: 'Cut',
          text_overlay: '11 KM DEEP',
          source_references: [],
          music_suggestion: 'Ambient underwater',
          sfx_suggestion: 'Subtle whoosh',
          is_locked: false,
          asset_id: null,
          template_id: '',
          updated_at: '2026-12-01T00:00:00Z',
        },
      ],
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('Studio Dashboard')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Storyboard Studio' }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Generate Storyboard' })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Generate Storyboard' }));

    await waitFor(() => {
      expect(screen.getByText(/Mariana Trench Opening/)).toBeInTheDocument();
    });

    expect(screen.getByText(/Provisional Timings/i)).toBeInTheDocument();
    expect(screen.getByText('Export JSON (v1)')).toBeInTheDocument();
  });
});
