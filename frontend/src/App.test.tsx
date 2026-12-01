import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { api } from './services/api';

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
  },
}));

const mockedApi = vi.mocked(api);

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
});
