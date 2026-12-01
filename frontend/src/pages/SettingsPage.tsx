import { useEffect, useState, type FormEvent } from 'react';
import type { AppSettings, PreviewResolutionType } from '../types';

interface SettingsPageProps {
  settings: AppSettings | null;
  onSaveSettings: (data: Partial<Omit<AppSettings, 'id' | 'updated_at'>>) => Promise<void>;
}

export function SettingsPage({ settings, onSaveSettings }: SettingsPageProps) {
  const [storageLocation, setStorageLocation] = useState('./storage');
  const [tempCleanupEnabled, setTempCleanupEnabled] = useState(true);
  const [previewResolution, setPreviewResolution] = useState<PreviewResolutionType>('480p');
  const [sequentialProcessing, setSequentialProcessing] = useState(true);
  const [ffmpegPath, setFfmpegPath] = useState('');
  const [requirePublishApproval, setRequirePublishApproval] = useState(true);
  const [aiProvider, setAiProvider] = useState('none');
  const [ttsProvider, setTtsProvider] = useState('none');
  const [researchProvider, setResearchProvider] = useState('none');
  const [imageProvider, setImageProvider] = useState('none');
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (settings) {
      setStorageLocation(settings.storage_location);
      setTempCleanupEnabled(settings.temp_cleanup_enabled);
      setPreviewResolution(settings.preview_resolution);
      setSequentialProcessing(settings.sequential_media_processing);
      setFfmpegPath(settings.ffmpeg_path);
      setRequirePublishApproval(settings.require_publish_approval);
      setAiProvider(settings.ai_provider);
      setTtsProvider(settings.tts_provider);
      setResearchProvider(settings.research_provider);
      setImageProvider(settings.image_provider);
    }
  }, [settings]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      await onSaveSettings({
        storage_location: storageLocation.trim() || './storage',
        temp_cleanup_enabled: tempCleanupEnabled,
        preview_resolution: previewResolution,
        sequential_media_processing: sequentialProcessing,
        ffmpeg_path: ffmpegPath.trim(),
        require_publish_approval: requirePublishApproval,
        ai_provider: aiProvider,
        tts_provider: ttsProvider,
        research_provider: researchProvider,
        image_provider: imageProvider,
      });
      setSavedMsg('Settings saved.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">
            Local storage, 8 GB RAM media optimization, and optional provider placeholders.
          </p>
        </div>
      </div>

      {savedMsg && <div className="alert-banner alert-success">{savedMsg}</div>}
      {error && <div className="alert-banner alert-error">{error}</div>}

      <form onSubmit={handleSubmit}>
        <div className="grid-2">
          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Storage & Media Processing</h2>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="settings-storage">
                Storage Location
              </label>
              <input
                id="settings-storage"
                className="input"
                value={storageLocation}
                onChange={(e) => setStorageLocation(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="settings-preview-res">
                Preview Resolution (Low-RAM Friendly)
              </label>
              <select
                id="settings-preview-res"
                className="select"
                value={previewResolution}
                onChange={(e) => setPreviewResolution(e.target.value as PreviewResolutionType)}
              >
                <option value="360p">360p (Lowest Memory)</option>
                <option value="480p">480p (Recommended)</option>
                <option value="720p">720p (Higher Detail)</option>
              </select>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="settings-ffmpeg">
                Custom FFmpeg Executable Path (Optional)
              </label>
              <input
                id="settings-ffmpeg"
                className="input"
                value={ffmpegPath}
                onChange={(e) => setFfmpegPath(e.target.value)}
                placeholder="Leave blank to use system PATH"
              />
            </div>

            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={sequentialProcessing}
                onChange={(e) => setSequentialProcessing(e.target.checked)}
              />
              <span>
                <strong>Sequential Media Processing</strong>
                <div className="stat-meta">Process one clip at a time to stay within 8 GB RAM.</div>
              </span>
            </label>

            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={tempCleanupEnabled}
                onChange={(e) => setTempCleanupEnabled(e.target.checked)}
              />
              <span>
                <strong>Automatic Temp File Cleanup</strong>
                <div className="stat-meta">Remove temporary render artifacts after completion.</div>
              </span>
            </label>
          </div>

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Safety & Provider Placeholders</h2>
            </div>

            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={requirePublishApproval}
                onChange={(e) => setRequirePublishApproval(e.target.checked)}
              />
              <span>
                <strong>Require Explicit Publish Approval</strong>
                <div className="stat-meta">
                  Publishing remains disabled until you explicitly review and approve.
                </div>
              </span>
            </label>

            <div className="form-grid" style={{ marginTop: 12 }}>
              <div className="form-field">
                <label className="form-label" htmlFor="provider-ai">
                  AI Script Provider
                </label>
                <select
                  id="provider-ai"
                  className="select"
                  value={aiProvider}
                  onChange={(e) => setAiProvider(e.target.value)}
                >
                  <option value="none">None (Phase 1 Placeholder)</option>
                  <option value="local_template">Local Template</option>
                  <option value="external_optional">External API (Phase 2+)</option>
                </select>
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="provider-tts">
                  TTS Voice Provider
                </label>
                <select
                  id="provider-tts"
                  className="select"
                  value={ttsProvider}
                  onChange={(e) => setTtsProvider(e.target.value)}
                >
                  <option value="none">None (Phase 1 Placeholder)</option>
                  <option value="import_audio">Manual Audio Import</option>
                  <option value="external_optional">External TTS (Phase 3+)</option>
                </select>
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="provider-research">
                  Research Provider
                </label>
                <select
                  id="provider-research"
                  className="select"
                  value={researchProvider}
                  onChange={(e) => setResearchProvider(e.target.value)}
                >
                  <option value="none">None (Phase 1 Placeholder)</option>
                  <option value="manual_sources">Manual Source Links</option>
                </select>
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="provider-image">
                  Image Generation Provider
                </label>
                <select
                  id="provider-image"
                  className="select"
                  value={imageProvider}
                  onChange={(e) => setImageProvider(e.target.value)}
                >
                  <option value="none">None (Phase 1 Placeholder)</option>
                  <option value="local_assets">Local Media Assets</option>
                </select>
              </div>
            </div>

            <div className="actions-row" style={{ justifyContent: 'flex-end', marginTop: 16 }}>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? 'Saving...' : 'Save Settings'}
              </button>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
}
