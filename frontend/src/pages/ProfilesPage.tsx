import { useState, type FormEvent } from 'react';
import type { AspectRatioType, CreatorProfile, CreatorProfileInput } from '../types';

interface ProfilesPageProps {
  profiles: CreatorProfile[];
  onCreateProfile: (data: CreatorProfileInput) => Promise<void>;
  onUpdateProfile: (id: number, data: Partial<CreatorProfileInput>) => Promise<void>;
  onDeleteProfile: (id: number) => Promise<void>;
}

const EMPTY_FORM: CreatorProfileInput = {
  channel_name: '',
  niche: '',
  default_language: 'en',
  preferred_tone: 'Informative and clear',
  caption_style: 'bold-centered-highlight',
  brand_colors: {
    primary: '#F97316',
    secondary: '#18181B',
    text: '#FAFAFA',
  },
  preferred_aspect_ratio: '9:16',
  output_folder: './storage/exports',
};

export function ProfilesPage({
  profiles,
  onCreateProfile,
  onUpdateProfile,
  onDeleteProfile,
}: ProfilesPageProps) {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<CreatorProfileInput>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const startEdit = (profile: CreatorProfile) => {
    setEditingId(profile.id);
    setForm({
      channel_name: profile.channel_name,
      niche: profile.niche,
      default_language: profile.default_language,
      preferred_tone: profile.preferred_tone,
      caption_style: profile.caption_style,
      brand_colors: { ...profile.brand_colors },
      preferred_aspect_ratio: profile.preferred_aspect_ratio,
      output_folder: profile.output_folder,
    });
    setError(null);
  };

  const resetForm = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setError(null);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!form.channel_name.trim()) {
      setError('Channel name is required.');
      return;
    }

    setSaving(true);
    setError(null);
    try {
      if (editingId !== null) {
        await onUpdateProfile(editingId, form);
      } else {
        await onCreateProfile(form);
      }
      resetForm();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save profile');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Creator Profiles</h1>
          <p className="page-subtitle">
            Configure reusable channel presets for niche, language, tone, captions, and brand colors.
          </p>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">{editingId !== null ? 'Edit Profile' : 'New Creator Profile'}</h2>
            {editingId !== null && (
              <button type="button" className="btn btn-secondary btn-sm" onClick={resetForm}>
                Cancel Edit
              </button>
            )}
          </div>

          {error && <div className="alert-banner alert-error">{error}</div>}

          <form onSubmit={handleSubmit}>
            <div className="form-field">
              <label className="form-label" htmlFor="profile-channel-name">
                Channel Name
              </label>
              <input
                id="profile-channel-name"
                className="input"
                value={form.channel_name}
                onChange={(e) => setForm({ ...form, channel_name: e.target.value })}
                placeholder="e.g., My Creator Channel"
                required
              />
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="profile-niche">
                  Niche
                </label>
                <input
                  id="profile-niche"
                  className="input"
                  value={form.niche}
                  onChange={(e) => setForm({ ...form, niche: e.target.value })}
                  placeholder="e.g., Tech Explainers"
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="profile-language">
                  Default Language
                </label>
                <input
                  id="profile-language"
                  className="input"
                  value={form.default_language}
                  onChange={(e) => setForm({ ...form, default_language: e.target.value })}
                />
              </div>
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="profile-tone">
                  Preferred Tone
                </label>
                <input
                  id="profile-tone"
                  className="input"
                  value={form.preferred_tone}
                  onChange={(e) => setForm({ ...form, preferred_tone: e.target.value })}
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="profile-caption">
                  Caption Style
                </label>
                <input
                  id="profile-caption"
                  className="input"
                  value={form.caption_style}
                  onChange={(e) => setForm({ ...form, caption_style: e.target.value })}
                />
              </div>
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="profile-aspect">
                  Preferred Aspect Ratio
                </label>
                <select
                  id="profile-aspect"
                  className="select"
                  value={form.preferred_aspect_ratio}
                  onChange={(e) =>
                    setForm({ ...form, preferred_aspect_ratio: e.target.value as AspectRatioType })
                  }
                >
                  <option value="9:16">9:16 (Vertical)</option>
                  <option value="16:9">16:9 (Landscape)</option>
                  <option value="1:1">1:1 (Square)</option>
                </select>
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="profile-output">
                  Output Folder
                </label>
                <input
                  id="profile-output"
                  className="input"
                  value={form.output_folder}
                  onChange={(e) => setForm({ ...form, output_folder: e.target.value })}
                />
              </div>
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="color-primary">
                  Primary Color
                </label>
                <input
                  id="color-primary"
                  className="input"
                  value={form.brand_colors.primary}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      brand_colors: { ...form.brand_colors, primary: e.target.value },
                    })
                  }
                />
              </div>
              <div className="form-field">
                <label className="form-label" htmlFor="color-secondary">
                  Secondary Color
                </label>
                <input
                  id="color-secondary"
                  className="input"
                  value={form.brand_colors.secondary}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      brand_colors: { ...form.brand_colors, secondary: e.target.value },
                    })
                  }
                />
              </div>
              <div className="form-field">
                <label className="form-label" htmlFor="color-text">
                  Text Color
                </label>
                <input
                  id="color-text"
                  className="input"
                  value={form.brand_colors.text}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      brand_colors: { ...form.brand_colors, text: e.target.value },
                    })
                  }
                />
              </div>
            </div>

            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? 'Saving...' : editingId !== null ? 'Update Profile' : 'Create Profile'}
            </button>
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Configured Profiles ({profiles.length})</h2>
          </div>

          {profiles.map((profile) => (
            <div
              key={profile.id}
              style={{
                padding: '12px 0',
                borderBottom: '1px solid var(--border-subtle)',
              }}
            >
              <div className="card-header" style={{ marginBottom: 6 }}>
                <div className="actions-row">
                  <strong>{profile.channel_name}</strong>
                  {profile.is_example && <span className="badge badge-accent">Example</span>}
                </div>
                <div className="actions-row">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => startEdit(profile)}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => onDeleteProfile(profile.id)}
                  >
                    Delete
                  </button>
                </div>
              </div>
              <div className="stat-meta">
                {profile.niche || 'General'} · {profile.default_language.toUpperCase()} ·{' '}
                {profile.preferred_aspect_ratio} · Tone: {profile.preferred_tone}
              </div>
              <div className="stat-meta">Output: {profile.output_folder}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
