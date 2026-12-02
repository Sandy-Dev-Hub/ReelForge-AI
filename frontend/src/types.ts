export type PlatformType = 'youtube_shorts' | 'instagram_reels' | 'tiktok';
export type AspectRatioType = '9:16' | '16:9' | '1:1';
export type ProjectStatusType = 'draft' | 'in_progress' | 'review' | 'approved' | 'exported';
export type PreviewResolutionType = '360p' | '480p' | '720p';

export interface BrandColors {
  primary: string;
  secondary: string;
  text: string;
}

export interface CreatorProfile {
  id: number;
  channel_name: string;
  niche: string;
  default_language: string;
  preferred_tone: string;
  caption_style: string;
  brand_colors: BrandColors;
  preferred_aspect_ratio: AspectRatioType;
  output_folder: string;
  is_example: boolean;
  created_at: string;
  updated_at: string;
}

export interface CreatorProfileInput {
  channel_name: string;
  niche: string;
  default_language: string;
  preferred_tone: string;
  caption_style: string;
  brand_colors: BrandColors;
  preferred_aspect_ratio: AspectRatioType;
  output_folder: string;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  platform: PlatformType;
  niche: string;
  language: string;
  target_duration: number;
  aspect_ratio: AspectRatioType;
  status: ProjectStatusType;
  profile_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectInput {
  name: string;
  description: string;
  platform: PlatformType;
  niche: string;
  language: string;
  target_duration: number;
  aspect_ratio: AspectRatioType;
  status: ProjectStatusType;
  profile_id: number | null;
}

export interface AppSettings {
  id: number;
  storage_location: string;
  temp_cleanup_enabled: boolean;
  preview_resolution: PreviewResolutionType;
  sequential_media_processing: boolean;
  ffmpeg_path: string;
  require_publish_approval: boolean;
  ai_provider: string;
  tts_provider: string;
  research_provider: string;
  image_provider: string;
  updated_at: string;
}

export interface HealthStatus {
  status: string;
  app_name: string;
  app_version: string;
  database_connected: boolean;
  ffmpeg_available: boolean;
  ffmpeg_version: string | null;
  pillow_version: string;
  project_count: number;
  profile_count: number;
}

// ---------------------------------------------------------------------------
// Phase 2: Trend Discovery & Research Types
// ---------------------------------------------------------------------------

export type ResearchPlatformType = 'youtube' | 'instagram' | 'tiktok' | 'all';
export type TimeRangeType = '24h' | '7d' | '30d' | '90d';

export interface ProviderStatus {
  id: string;
  name: string;
  available: boolean;
  requires_api_key: boolean;
  configured: boolean;
  reason: string;
  limitations: string;
}

export interface ScoreFactor {
  name: string;
  points: number;
  max_points: number;
  detail: string;
}

export interface TrendSource {
  name: string;
  url: string;
  provider: string;
}

export interface TrendItem {
  trend_id: string;
  topic_key: string;
  title: string;
  summary: string;
  platform: string;
  providers: string[];
  sources: TrendSource[];
  published_at: string | null;
  observed_at: string;
  keywords: string[];
  observed_metrics: Record<string, unknown>;
  unavailable_metrics: string[];
  calculated_metrics: Record<string, unknown>;
  why_interesting: string;
  data_confidence: 'low' | 'medium' | 'high' | string;
  trend_score: number | null;
  score_status: string;
  score_factors: ScoreFactor[];
}

export interface ResearchSearchRequest {
  keyword: string;
  niche: string;
  platform: ResearchPlatformType;
  region: string;
  language: string;
  time_range: TimeRangeType;
  profile_id: number | null;
  limit?: number;
  use_cache?: boolean;
}

export interface ResearchSearchResponse {
  trends: TrendItem[];
  total: number;
  providers_used: string[];
  warnings: string[];
  cached: boolean;
}

export interface SaveIdeaRequest {
  trend_id: string;
  title: string;
  summary: string;
  platform: string;
  niche: string;
  keywords: string[];
  sources: TrendSource[];
  observed_metrics: Record<string, unknown>;
  trend_score: number | null;
  score_status: string;
  score_factors: ScoreFactor[];
  why_interesting: string;
  data_confidence: string;
  notes?: string;
  profile_id?: number | null;
  project_id?: number | null;
}

export interface SavedIdea {
  id: number;
  trend_id: string;
  title: string;
  summary: string;
  platform: string;
  niche: string;
  keywords: string[];
  sources: TrendSource[];
  observed_metrics: Record<string, unknown>;
  trend_score: number | null;
  score_status: string;
  score_factors: ScoreFactor[];
  why_interesting: string;
  data_confidence: string;
  notes: string;
  profile_id: number | null;
  project_id: number | null;
  created_at: string;
}

export interface ContentAngle {
  angle_type: string;
  headline: string;
  hook_idea: string;
  notes: string;
}

export interface OpportunityResponse {
  topic: string;
  generation_mode: string;
  angles: ContentAngle[];
}

// ---------------------------------------------------------------------------
// Phase 3: AI Providers, Scriptwriter, Storyboard & Fact-Checking Types
// ---------------------------------------------------------------------------

export type VideoFormatType = 'short_form' | 'long_form' | 'custom';
export type DetailLevelType = 'concise' | 'balanced' | 'detailed';

export interface AIProviderView {
  id: string;
  name: string;
  tier: string;
  available: boolean;
  configured: boolean;
  is_active: boolean;
  requires_api_key: boolean;
  has_api_key: boolean;
  default_model: string;
  selected_model: string;
  fallback_model?: string;
  allow_fallback?: boolean;
  available_models: string[];
  base_url: string;
  reason: string;
  limitations: string;
  storage_mode: string;
  storage_note: string;
}

export interface TopicAnalysis {
  id?: number | null;
  topic: string;
  main_subject: string;
  subtopics: string[];
  entities_and_dates: string[];
  key_factual_questions: string[];
  storytelling_angles: string[];
  sourced_facts: Array<{
    statement: string;
    source_name: string;
    source_url: string;
    origin: string;
  }>;
  ai_interpretations: string[];
  knowledge_gaps: string[];
  sources_used: Array<Record<string, unknown>>;
}

export interface ScriptScene {
  id?: number;
  scene_number: number;
  estimated_start_seconds: number;
  estimated_duration_seconds: number;
  narration: string;
  visual_description: string;
  suggested_footage: string;
  camera_movement: string;
  transition: string;
  on_screen_text: string;
  subtitle_text: string;
  sfx_suggestion: string;
  music_mood: string;
}

export interface ClaimEvidence {
  id?: number;
  source_name: string;
  source_url: string;
  source_type: string;
  source_excerpt: string;
  is_outdated: boolean;
  weak_source_note: string;
}

export interface ScriptClaim {
  id?: number;
  claim_text: string;
  status: string;
  confidence: string;
  explanation: string;
  suggested_correction: string;
  user_reviewed: boolean;
  approved: boolean;
  evidences: ClaimEvidence[];
}

export interface ScriptVersion {
  id: number;
  version_number: number;
  content: string;
  narration_text: string;
  word_count: number;
  estimated_duration_seconds: number;
  change_note: string;
  created_at: string;
}

export interface HookItem {
  hook_type: string;
  text: string;
}

export interface Script {
  id: number;
  title: string;
  topic: string;
  video_format: VideoFormatType;
  aspect_ratio: string;
  target_duration_seconds: number;
  language: string;
  tone: string;
  audience: string;
  storytelling_style: string;
  structure_sections: string[];
  detail_level: DetailLevelType;
  wpm_rate: number;
  current_content: string;
  narration_text: string;
  word_count: number;
  estimated_duration_seconds: number;
  actual_duration_seconds: number | null;
  selected_sources: Array<Record<string, unknown>>;
  hooks: HookItem[];
  ai_provider_used: string;
  ai_model_used: string;
  ai_usage_info: Record<string, unknown>;
  current_version: number;
  profile_id: number | null;
  project_id: number | null;
  saved_idea_id: number | null;
  created_at: string;
  updated_at: string;
  scenes: ScriptScene[];
  claims: ScriptClaim[];
}

export interface ScriptGenerateRequest {
  title?: string;
  topic: string;
  video_format: VideoFormatType;
  aspect_ratio?: AspectRatioType;
  target_duration_seconds: number;
  language: string;
  tone: string;
  audience: string;
  storytelling_style: string;
  structure_sections?: string[];
  num_scenes: number;
  detail_level: DetailLevelType;
  wpm_rate?: number;
  profile_id: number | null;
  project_id: number | null;
  saved_idea_id: number | null;
  selected_sources: Array<Record<string, unknown>>;
}

// ---------------------------------------------------------------------------
// Phase 3.1: Automated Research & Evidence Collection Types
// ---------------------------------------------------------------------------

export type ResearchModeType = 'quick' | 'standard' | 'deep';

export interface AutoResearchSource {
  title: string;
  url: string;
  author_or_org: string;
  published_at: string | null;
  excerpt: string;
  source_type: string;
  provider: string;
  retrieved_at: string;
  quality_note: string;
}

export interface AutoResearchResponse {
  topic: string;
  mode: ResearchModeType;
  target_range: string;
  queries_generated: string[];
  research_questions: string[];
  sources: AutoResearchSource[];
  conflicts: Array<{ type: string; description: string; source_url: string }>;
  knowledge_gaps: string[];
  providers_used: string[];
  warnings: string[];
  cached: boolean;
}

// ---------------------------------------------------------------------------
// Phase 4: Voiceover Studio & Audio Engine Types
// ---------------------------------------------------------------------------

export type AudioFormatType = 'mp3' | 'wav';

export interface TTSCapabilities {
  supports_rate: boolean;
  supports_pitch: boolean;
  supports_volume: boolean;
  supports_preview: boolean;
  supported_formats: string[];
  supports_word_timings: boolean;
}

export interface TTSProviderStatus {
  id: string;
  name: string;
  mode: string;
  available: boolean;
  configured: boolean;
  requires_api_key: boolean;
  has_api_key: boolean;
  reason: string;
  limitations: string;
  capabilities: TTSCapabilities;
}

export interface VoiceInfo {
  id: string;
  name: string;
  language: string;
  gender: string;
  provider: string;
  model_version: string;
  licence: string;
  notes: string;
}

export interface ProjectSpeaker {
  id: number;
  project_id: number;
  speaker_name: string;
  provider: string;
  voice_id: string;
  language: string;
  rate: number;
  pitch: number;
  volume: number;
  pause_seconds: number;
  updated_at: string;
}

export interface AudioAsset {
  id: number;
  relative_path: string;
  output_format: string;
  provider: string;
  voice_id: string;
  duration_seconds: number;
  waveform_peaks: number[];
  word_timings: Array<Record<string, unknown>>;
  is_imported: boolean;
  created_at: string;
}

export interface VoiceoverScene {
  id: number;
  project_id: number;
  script_id: number | null;
  script_version: number | null;
  scene_number: number;
  speaker_name: string;
  narration_text: string;
  tts_input?: string;
  needs_cleanup?: boolean;
  estimated_duration_seconds: number;
  actual_duration_seconds: number | null;
  pause_seconds: number;
  status: string;
  is_outdated: boolean;
  error_message: string;
  audio_asset: AudioAsset | null;
}

export interface AudioJob {
  id: number;
  project_id: number;
  scene_ids: number[];
  completed_count: number;
  total_count: number;
  status: string;
  error_message: string;
  cancel_requested: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProjectVoiceoverState {
  project_id: number;
  scenes: VoiceoverScene[];
  speakers: ProjectSpeaker[];
  jobs: AudioJob[];
  timeline: {
    project_id: number;
    total_duration_seconds: number;
    scenes: Array<{
      scene_id: string;
      scene_number: number;
      speaker: string;
      start_seconds: number;
      end_seconds: number;
      actual_duration_seconds: number;
      pause_seconds: number;
      audio_file: string;
    }>;
  };
  merged_audio_path: string;
  merged_waveform_peaks: number[];
  total_duration_seconds: number;
}

// ---------------------------------------------------------------------------
// Phase 5.1: Automatic Storyboard Studio & Hardware Types
// ---------------------------------------------------------------------------

export interface HardwareCapabilities {
  os_name: string;
  cpu_cores: number;
  total_ram_mb: number;
  available_ram_mb: number;
  available_storage_gb: number;
  gpu_available: boolean;
  gpu_name: string;
  ffmpeg_available: boolean;
  ffprobe_available: boolean;
  hardware_encoders: string[];
  recommended_preview_resolution: string;
  recommended_max_threads: number;
  sequential_processing_recommended: boolean;
  local_ai_video_supported: boolean;
  recommendations: string[];
}

export interface StoryboardShot {
  id: number;
  storyboard_id: number;
  scene_number: number;
  shot_order: number;
  scene_title: string;
  narration_text: string;
  speaker_name: string;
  start_seconds: number;
  duration_seconds: number;
  is_provisional_timing: boolean;
  visual_type: string;
  visual_authenticity: string;
  visual_description: string;
  image_prompt: string;
  video_prompt: string;
  stock_query: string;
  camera_movement: string;
  transition: string;
  text_overlay: string;
  source_references: Array<{ title?: string; url?: string; source_type?: string }>;
  music_suggestion: string;
  sfx_suggestion: string;
  is_locked: boolean;
  asset_id: number | null;
  template_id: string;
  updated_at: string;
}

export interface Storyboard {
  id: number;
  project_id: number;
  script_id: number | null;
  title: string;
  aspect_ratio: string;
  has_provisional_timings: boolean;
  total_duration_seconds: number;
  generation_mode: string;
  ai_provider_used: string;
  ai_model_used: string;
  created_at: string;
  updated_at: string;
  shots: StoryboardShot[];
  available_visual_types: string[];
  available_authenticity_levels: string[];
}
