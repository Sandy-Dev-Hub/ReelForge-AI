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
