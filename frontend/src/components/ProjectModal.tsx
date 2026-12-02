import { useState, type FormEvent } from 'react';
import type {
  AspectRatioType,
  CreatorProfile,
  PlatformType,
  Project,
  ProjectInput,
  ProjectStatusType,
} from '../types';

interface ProjectModalProps {
  initialProject?: Project | null;
  prefill?: Partial<ProjectInput> | null;
  profiles: CreatorProfile[];
  onClose: () => void;
  onSave: (payload: ProjectInput, existingId?: number) => Promise<void>;
}

export function ProjectModal({
  initialProject,
  prefill,
  profiles,
  onClose,
  onSave,
}: ProjectModalProps) {
  const [name, setName] = useState(initialProject?.name ?? prefill?.name ?? '');
  const [description, setDescription] = useState(
    initialProject?.description ?? prefill?.description ?? ''
  );
  const [platform, setPlatform] = useState<PlatformType>(
    initialProject?.platform ?? prefill?.platform ?? 'youtube_shorts'
  );
  const [niche, setNiche] = useState(initialProject?.niche ?? prefill?.niche ?? '');
  const [language, setLanguage] = useState(
    initialProject?.language ?? prefill?.language ?? 'en'
  );
  const [targetDuration, setTargetDuration] = useState(
    initialProject?.target_duration ?? prefill?.target_duration ?? 60
  );
  const [aspectRatio, setAspectRatio] = useState<AspectRatioType>(
    initialProject?.aspect_ratio ?? prefill?.aspect_ratio ?? '9:16'
  );
  const [status, setStatus] = useState<ProjectStatusType>(
    initialProject?.status ?? prefill?.status ?? 'draft'
  );
  const [profileId, setProfileId] = useState<string>(
    initialProject?.profile_id != null
      ? String(initialProject.profile_id)
      : prefill?.profile_id != null
        ? String(prefill.profile_id)
        : ''
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleProfileChange = (selectedId: string) => {
    setProfileId(selectedId);
    if (!initialProject && selectedId) {
      const profile = profiles.find((p) => String(p.id) === selectedId);
      if (profile) {
        if (!niche) setNiche(profile.niche);
        setLanguage(profile.default_language);
        setAspectRatio(profile.preferred_aspect_ratio);
      }
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Project name is required.');
      return;
    }

    setSaving(true);
    setError(null);
    try {
      await onSave(
        {
          name: name.trim(),
          description: description.trim(),
          platform,
          niche: niche.trim(),
          language: language.trim() || 'en',
          target_duration: Number(targetDuration) || 60,
          aspect_ratio: aspectRatio,
          status,
          profile_id: profileId ? Number(profileId) : null,
        },
        initialProject?.id
      );
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save project');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="project-modal-title">
      <div className="modal-panel">
        <div className="card-header">
          <h2 id="project-modal-title" className="card-title">
            {initialProject ? 'Edit Project' : 'Create New Project'}
          </h2>
          <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>
            Close
          </button>
        </div>

        {error && <div className="alert-banner alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-field">
            <label className="form-label" htmlFor="project-name">
              Project Name
            </label>
            <input
              id="project-name"
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Why Satellites Don't Fall"
              required
            />
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="project-description">
              Description
            </label>
            <textarea
              id="project-description"
              className="textarea"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Brief concept, hook, or production notes..."
            />
          </div>

          <div className="form-grid">
            <div className="form-field">
              <label className="form-label" htmlFor="project-platform">
                Platform
              </label>
              <select
                id="project-platform"
                className="select"
                value={platform}
                onChange={(e) => setPlatform(e.target.value as PlatformType)}
              >
                <option value="youtube_shorts">YouTube Shorts</option>
                <option value="instagram_reels">Instagram Reels</option>
                <option value="tiktok">TikTok</option>
              </select>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="project-aspect-ratio">
                Aspect Ratio
              </label>
              <select
                id="project-aspect-ratio"
                className="select"
                value={aspectRatio}
                onChange={(e) => setAspectRatio(e.target.value as AspectRatioType)}
              >
                <option value="9:16">9:16 (Vertical)</option>
                <option value="16:9">16:9 (Landscape)</option>
                <option value="1:1">1:1 (Square)</option>
              </select>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="project-niche">
                Niche
              </label>
              <input
                id="project-niche"
                className="input"
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
                placeholder="e.g., Science, Tech, History"
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="project-language">
                Language
              </label>
              <input
                id="project-language"
                className="input"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                placeholder="en"
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="project-duration">
                Target Duration (seconds)
              </label>
              <input
                id="project-duration"
                type="number"
                min={5}
                max={600}
                className="input"
                value={targetDuration}
                onChange={(e) => setTargetDuration(Number(e.target.value))}
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="project-status">
                Status
              </label>
              <select
                id="project-status"
                className="select"
                value={status}
                onChange={(e) => setStatus(e.target.value as ProjectStatusType)}
              >
                <option value="draft">Draft</option>
                <option value="in_progress">In Progress</option>
                <option value="review">Review</option>
                <option value="approved">Approved</option>
                <option value="exported">Exported</option>
              </select>
            </div>
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="project-profile">
              Creator Profile (Optional)
            </label>
            <select
              id="project-profile"
              className="select"
              value={profileId}
              onChange={(e) => handleProfileChange(e.target.value)}
            >
              <option value="">None (Custom)</option>
              {profiles.map((p) => (
                <option key={p.id} value={String(p.id)}>
                  {p.channel_name} {p.is_example ? '(Example)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div className="actions-row" style={{ justifyContent: 'flex-end', marginTop: 18 }}>
            <button type="button" className="btn btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? 'Saving...' : initialProject ? 'Save Changes' : 'Create Project'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
