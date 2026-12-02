import type {
  AppSettings,
  CreatorProfile,
  CreatorProfileInput,
  HardwareCapabilities,
  HealthStatus,
  OpportunityResponse,
  Project,
  ProjectInput,
  ProviderStatus,
  ResearchSearchRequest,
  ResearchSearchResponse,
  SavedIdea,
  SaveIdeaRequest,
  Storyboard,
  StoryboardShot,
} from '../types';

const API_BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: {
        'Content-Type': 'application/json',
        ...(options?.headers ?? {}),
      },
      ...options,
    });
  } catch {
    throw new Error(
      'Cannot reach the ReelForge AI backend (http://127.0.0.1:8000). Ensure the backend server is running via scripts/start_backend.bat.'
    );
  }

  if (!response.ok) {
    let message =
      response.status >= 502
        ? 'ReelForge AI backend is unreachable or starting up (http://127.0.0.1:8000).'
        : `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (body?.detail) {
        message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<HealthStatus>('/health'),

  listProjects: () => request<Project[]>('/projects'),
  createProject: (data: ProjectInput) =>
    request<Project>('/projects', { method: 'POST', body: JSON.stringify(data) }),
  updateProject: (id: number, data: Partial<ProjectInput>) =>
    request<Project>(`/projects/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteProject: (id: number) =>
    request<void>(`/projects/${id}`, { method: 'DELETE' }),

  listProfiles: () => request<CreatorProfile[]>('/profiles'),
  createProfile: (data: CreatorProfileInput) =>
    request<CreatorProfile>('/profiles', { method: 'POST', body: JSON.stringify(data) }),
  updateProfile: (id: number, data: Partial<CreatorProfileInput>) =>
    request<CreatorProfile>(`/profiles/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteProfile: (id: number) =>
    request<void>(`/profiles/${id}`, { method: 'DELETE' }),

  getSettings: () => request<AppSettings>('/settings'),
  updateSettings: (data: Partial<Omit<AppSettings, 'id' | 'updated_at'>>) =>
    request<AppSettings>('/settings', { method: 'PUT', body: JSON.stringify(data) }),

  // Phase 2: Trend Discovery & Research
  listResearchProviders: () => request<ProviderStatus[]>('/research/providers'),
  searchTrends: (data: ResearchSearchRequest) =>
    request<ResearchSearchResponse>('/research/search', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  listSavedIdeas: () => request<SavedIdea[]>('/research/saved'),
  saveIdea: (data: SaveIdeaRequest) =>
    request<SavedIdea>('/research/save', { method: 'POST', body: JSON.stringify(data) }),
  deleteSavedIdea: (id: number) =>
    request<void>(`/research/saved/${id}`, { method: 'DELETE' }),
  getOpportunities: (data: { topic: string; niche: string; keywords: string[] }) =>
    request<OpportunityResponse>('/research/opportunities', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
};

// Phase 3 API client extensions
import type {
  AIProviderView,
  AutoResearchResponse,
  HookItem,
  ResearchModeType,
  Script,
  ScriptClaim,
  ScriptGenerateRequest,
  ScriptVersion,
  TopicAnalysis,
} from '../types';

export const scriptApi = {
  listAIProviders: (refreshModels = false) =>
    request<AIProviderView[]>(`/ai/providers${refreshModels ? '?refresh_models=true' : ''}`),
  updateAIProvider: (
    providerId: string,
    data: {
      is_active: boolean;
      enabled: boolean;
      selected_model: string;
      fallback_model?: string;
      allow_fallback?: boolean;
      base_url: string;
      api_key?: string;
    }
  ) =>
    request<AIProviderView[]>(`/ai/providers/${providerId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  removeAIProviderKey: (providerId: string) =>
    request<AIProviderView[]>(`/ai/providers/${providerId}/key`, { method: 'DELETE' }),
  testAIProvider: (providerId: string) =>
    request<{ ok: boolean; provider: string; message: string; model?: string }>(
      '/ai/providers/test',
      { method: 'POST', body: JSON.stringify({ provider_id: providerId }) }
    ),

  analyzeTopic: (data: {
    topic: string;
    niche: string;
    sources: Array<Record<string, unknown>>;
    auto_research?: boolean;
    research_mode?: ResearchModeType;
  }) => request<TopicAnalysis>('/topics/analyze', { method: 'POST', body: JSON.stringify(data) }),

  listAutoResearchProviders: () => request<ProviderStatus[]>('/research/auto/providers'),
  runAutoResearch: (data: {
    topic: string;
    mode: ResearchModeType;
    niche?: string;
    use_cache?: boolean;
  }) =>
    request<AutoResearchResponse>('/research/auto', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  listScripts: () => request<Script[]>('/scripts'),
  generateScript: (data: ScriptGenerateRequest) =>
    request<Script>('/scripts/generate', { method: 'POST', body: JSON.stringify(data) }),
  updateScript: (
    scriptId: number,
    data: {
      title?: string;
      current_content?: string;
      tone?: string;
      target_duration_seconds?: number;
      actual_duration_seconds?: number | null;
      change_note?: string;
      save_version?: boolean;
    }
  ) =>
    request<Script>(`/scripts/${scriptId}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteScript: (scriptId: number) =>
    request<void>(`/scripts/${scriptId}`, { method: 'DELETE' }),

  generateHooks: (scriptId: number) =>
    request<{ script_id: number; hooks: HookItem[] }>(`/scripts/${scriptId}/hooks`, {
      method: 'POST',
    }),
  factCheckScript: (scriptId: number) =>
    request<ScriptClaim[]>(`/scripts/${scriptId}/fact-check`, { method: 'POST' }),
  reviewClaim: (scriptId: number, claimId: number, user_reviewed: boolean, approved: boolean) =>
    request<ScriptClaim>(`/scripts/${scriptId}/claims/${claimId}`, {
      method: 'PUT',
      body: JSON.stringify({ user_reviewed, approved }),
    }),
  listScriptVersions: (scriptId: number) =>
    request<ScriptVersion[]>(`/scripts/${scriptId}/versions`),
  restoreScriptVersion: (scriptId: number, versionId: number) =>
    request<Script>(`/scripts/${scriptId}/restore/${versionId}`, { method: 'POST' }),

  exportScriptUrl: (scriptId: number, format: 'txt' | 'md') =>
    `${API_BASE}/scripts/${scriptId}/export?format=${format}`,
};

// Phase 4 Voiceover Studio API client
import type {
  AudioFormatType,
  AudioJob,
  ProjectSpeaker,
  ProjectVoiceoverState,
  TTSProviderStatus,
  VoiceInfo,
  VoiceoverScene,
} from '../types';

export const voiceApi = {
  listProviders: () => request<TTSProviderStatus[]>('/voice/providers'),
  listVoices: (provider: string, language?: string) =>
    request<VoiceInfo[]>(
      `/voice/providers/${provider}/voices${language ? `?language=${encodeURIComponent(language)}` : ''}`
    ),
  saveElevenLabsKey: (apiKey: string) =>
    request<TTSProviderStatus[]>('/voice/providers/elevenlabs/key', {
      method: 'PUT',
      body: JSON.stringify({ api_key: apiKey }),
    }),
  deleteElevenLabsKey: () =>
    request<TTSProviderStatus[]>('/voice/providers/elevenlabs/key', { method: 'DELETE' }),
  previewVoice: async (data: {
    provider: string;
    voice_id: string;
    text: string;
    rate: number;
    pitch: number;
    volume: number;
  }): Promise<string> => {
    const resp = await fetch(`${API_BASE}/voice/preview`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!resp.ok) {
      let msg = `Preview failed (${resp.status})`;
      try {
        const b = await resp.json();
        if (b?.detail) msg = String(b.detail);
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    const blob = await resp.blob();
    return URL.createObjectURL(blob);
  },

  getProjectVoiceover: (projectId: number) =>
    request<ProjectVoiceoverState>(`/projects/${projectId}/voiceover`),
  importScript: (projectId: number, scriptId: number) =>
    request<ProjectVoiceoverState>(`/projects/${projectId}/voiceover/import-script`, {
      method: 'POST',
      body: JSON.stringify({ script_id: scriptId }),
    }),
  upsertSpeaker: (
    projectId: number,
    data: Omit<ProjectSpeaker, 'id' | 'project_id' | 'updated_at'>
  ) =>
    request<ProjectSpeaker[]>(`/projects/${projectId}/voiceover/speakers`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  updateScene: (
    projectId: number,
    sceneId: number,
    data: {
      narration_text?: string;
      speaker_name?: string;
      pause_seconds?: number;
      scene_number?: number;
    }
  ) =>
    request<VoiceoverScene>(`/projects/${projectId}/voiceover/scenes/${sceneId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  cleanScenes: (projectId: number, sceneId?: number) =>
    request<ProjectVoiceoverState>(
      `/projects/${projectId}/voiceover/clean-scenes${sceneId != null ? `?scene_id=${sceneId}` : ''}`,
      { method: 'POST' }
    ),
  importAudioFile: async (
    projectId: number,
    file: File,
    sceneId?: number,
    speakerName = 'Narrator'
  ): Promise<VoiceoverScene> => {
    const form = new FormData();
    form.append('file', file);
    if (sceneId != null) form.append('scene_id', String(sceneId));
    form.append('speaker_name', speakerName);
    const resp = await fetch(`${API_BASE}/projects/${projectId}/voiceover/import`, {
      method: 'POST',
      body: form,
    });
    if (!resp.ok) {
      let msg = `Import failed (${resp.status})`;
      try {
        const b = await resp.json();
        if (b?.detail) msg = String(b.detail);
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    return resp.json() as Promise<VoiceoverScene>;
  },

  generateVoiceover: (
    projectId: number,
    data: { scene_ids: number[]; output_format: AudioFormatType; use_cache?: boolean }
  ) =>
    request<AudioJob>(`/projects/${projectId}/voiceover/generate`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  getJobStatus: (jobId: number) => request<AudioJob>(`/voice/jobs/${jobId}`),
  cancelJob: (jobId: number) =>
    request<AudioJob>(`/voice/jobs/${jobId}/cancel`, { method: 'POST' }),
  retryJob: (jobId: number) =>
    request<AudioJob>(`/voice/jobs/${jobId}/retry`, { method: 'POST' }),

  mergeVoiceover: (
    projectId: number,
    data: {
      output_format: AudioFormatType;
      normalize_loudness?: boolean;
      trim_silence?: boolean;
      volume?: number;
      fade_in?: number;
      fade_out?: number;
    }
  ) =>
    request<ProjectVoiceoverState>(`/projects/${projectId}/voiceover/merge`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  exportAudioUrl: (
    projectId: number,
    sceneId?: number,
    download = false,
    cacheBust?: number
  ) => {
    const params = new URLSearchParams();
    if (sceneId != null) params.set('scene_id', String(sceneId));
    if (download) params.set('download', '1');
    if (cacheBust != null) params.set('t', String(cacheBust));
    const qs = params.toString();
    return `${API_BASE}/projects/${projectId}/voiceover/export${qs ? `?${qs}` : ''}`;
  },
};

export const storyboardApi = {
  getHardware: () => request<HardwareCapabilities>('/system/hardware'),
  getStoryboard: (projectId: number) =>
    request<Storyboard>(`/projects/${projectId}/storyboard`),
  generate: (
    projectId: number,
    data: {
      script_id?: number | null;
      use_ai?: boolean;
      preserve_locked?: boolean;
      shots_per_scene?: number | null;
      scene_number?: number | null;
    }
  ) =>
    request<Storyboard>(`/projects/${projectId}/storyboard/generate`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  createShot: (projectId: number, data: Partial<StoryboardShot>) =>
    request<StoryboardShot>(`/projects/${projectId}/storyboard/shots`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateShot: (projectId: number, shotId: number, data: Partial<StoryboardShot>) =>
    request<StoryboardShot>(`/projects/${projectId}/storyboard/shots/${shotId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),
  duplicateShot: (projectId: number, shotId: number) =>
    request<Storyboard>(`/projects/${projectId}/storyboard/shots/${shotId}/duplicate`, {
      method: 'POST',
    }),
  deleteShot: (projectId: number, shotId: number) =>
    request<Storyboard>(`/projects/${projectId}/storyboard/shots/${shotId}`, {
      method: 'DELETE',
    }),
  reorderShots: (projectId: number, shotIds: number[]) =>
    request<Storyboard>(`/projects/${projectId}/storyboard/reorder`, {
      method: 'POST',
      body: JSON.stringify({ shot_ids: shotIds }),
    }),
  exportUrl: (projectId: number, download = true) =>
    `${API_BASE}/projects/${projectId}/storyboard/export${download ? '?download=1' : ''}`,
};
