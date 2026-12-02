import { useEffect, useState } from 'react';
import { voiceApi } from '../../services/api';
import type { ProjectSpeaker, TTSProviderStatus, VoiceInfo } from '../../types';

interface VoiceSelectorProps {
  providers: TTSProviderStatus[];
  speaker: ProjectSpeaker | null;
  onSaveSpeaker: (data: Omit<ProjectSpeaker, 'id' | 'project_id' | 'updated_at'>) => Promise<void>;
  onProvidersUpdated: (updated: TTSProviderStatus[]) => void;
  onPreviewBlob: (blobUrl: string, label: string) => void;
}

export function VoiceSelector({
  providers,
  speaker,
  onSaveSpeaker,
  onProvidersUpdated,
  onPreviewBlob,
}: VoiceSelectorProps) {
  const [provider, setProvider] = useState(speaker?.provider ?? 'edge_tts');
  const [language, setLanguage] = useState(speaker?.language ?? 'en');
  const [voiceId, setVoiceId] = useState(speaker?.voice_id ?? '');
  const [rate, setRate] = useState(speaker?.rate ?? 1.0);
  const [pitch, setPitch] = useState(speaker?.pitch ?? 0);
  const [volume, setVolume] = useState(speaker?.volume ?? 1.0);
  const [pauseSeconds, setPauseSeconds] = useState(speaker?.pause_seconds ?? 0.35);

  const [voices, setVoices] = useState<VoiceInfo[]>([]);
  const [loadingVoices, setLoadingVoices] = useState(false);
  const [elevenKey, setElevenKey] = useState('');
  const [previewing, setPreviewing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (speaker) {
      setProvider(speaker.provider);
      setLanguage(speaker.language);
      setVoiceId(speaker.voice_id);
      setRate(speaker.rate);
      setPitch(speaker.pitch);
      setVolume(speaker.volume);
      setPauseSeconds(speaker.pause_seconds);
    }
  }, [speaker]);

  const activeProviderMeta = providers.find((p) => p.id === provider);
  const caps = activeProviderMeta?.capabilities;

  useEffect(() => {
    if (!activeProviderMeta?.available) {
      setVoices([]);
      return;
    }
    setLoadingVoices(true);
    void voiceApi
      .listVoices(provider, language.trim() || undefined)
      .then((list) => {
        setVoices(list);
        if (list.length > 0 && !list.some((v) => v.id === voiceId)) {
          setVoiceId(list[0].id);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load voices'))
      .finally(() => setLoadingVoices(false));
  }, [provider, language, activeProviderMeta?.available]);

  const handlePreview = async () => {
    if (!voiceId) return;
    setPreviewing(true);
    setError(null);
    try {
      const url = await voiceApi.previewVoice({
        provider,
        voice_id: voiceId,
        text: `Hello, this is ${speaker?.speaker_name ?? 'Narrator'} speaking on ReelForge AI.`,
        rate,
        pitch,
        volume,
      });
      onPreviewBlob(url, `Preview · ${voiceId}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Preview failed');
    } finally {
      setPreviewing(false);
    }
  };

  return (
    <div>
      {error && <div className="alert-banner alert-error">{error}</div>}

      <div className="form-field">
        <label className="form-label" htmlFor="vs-provider">
          TTS Provider
        </label>
        <select
          id="vs-provider"
          className="select"
          value={provider}
          onChange={(e) => setProvider(e.target.value)}
        >
          {providers.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} {p.available ? '' : '(Unavailable)'}
            </option>
          ))}
        </select>
        {activeProviderMeta && (
          <div className="stat-meta">
            {activeProviderMeta.reason} {activeProviderMeta.limitations}
          </div>
        )}
      </div>

      {provider === 'elevenlabs' && (
        <div className="form-field">
          <label className="form-label" htmlFor="vs-el-key">
            ElevenLabs API Key {activeProviderMeta?.has_api_key ? '(Stored securely)' : ''}
          </label>
          <div className="actions-row">
            <input
              id="vs-el-key"
              type="password"
              className="input"
              value={elevenKey}
              onChange={(e) => setElevenKey(e.target.value)}
              placeholder="Paste ElevenLabs API key..."
            />
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                if (!elevenKey.trim()) return;
                void voiceApi.saveElevenLabsKey(elevenKey.trim()).then((u) => {
                  onProvidersUpdated(u);
                  setElevenKey('');
                });
              }}
            >
              Save Key
            </button>
          </div>
        </div>
      )}

      <div className="form-grid">
        <div className="form-field">
          <label className="form-label" htmlFor="vs-lang">
            Language Filter
          </label>
          <input
            id="vs-lang"
            className="input"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            placeholder="e.g. en, ta, hi"
          />
        </div>

        <div className="form-field">
          <label className="form-label" htmlFor="vs-pause">
            Default Pause (s)
          </label>
          <input
            id="vs-pause"
            type="number"
            min={0}
            max={5}
            step={0.1}
            className="input"
            value={pauseSeconds}
            onChange={(e) => setPauseSeconds(Number(e.target.value) || 0)}
          />
        </div>
      </div>

      <div className="form-field">
        <label className="form-label" htmlFor="vs-voice">
          Voice {loadingVoices ? '(Loading...)' : `(${voices.length})`}
        </label>
        <select
          id="vs-voice"
          className="select"
          value={voiceId}
          onChange={(e) => setVoiceId(e.target.value)}
          disabled={voices.length === 0}
        >
          {voices.length === 0 ? (
            <option value="">No voices available</option>
          ) : (
            voices.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name} ({v.language} · {v.gender})
              </option>
            ))
          )}
        </select>
      </div>

      {/* Capability-gated controls */}
      {caps?.supports_rate && (
        <div className="form-field">
          <label className="form-label" htmlFor="vs-rate">
            Speech Rate: {rate.toFixed(2)}x
          </label>
          <input
            id="vs-rate"
            type="range"
            min={0.6}
            max={1.6}
            step={0.05}
            value={rate}
            onChange={(e) => setRate(Number(e.target.value))}
          />
        </div>
      )}

      {caps?.supports_pitch && (
        <div className="form-field">
          <label className="form-label" htmlFor="vs-pitch">
            Pitch Offset: {pitch >= 0 ? `+${pitch}` : pitch} Hz
          </label>
          <input
            id="vs-pitch"
            type="range"
            min={-15}
            max={15}
            step={1}
            value={pitch}
            onChange={(e) => setPitch(Number(e.target.value))}
          />
        </div>
      )}

      {caps?.supports_volume && (
        <div className="form-field">
          <label className="form-label" htmlFor="vs-volume">
            Volume: {Math.round(volume * 100)}%
          </label>
          <input
            id="vs-volume"
            type="range"
            min={0.4}
            max={1.6}
            step={0.05}
            value={volume}
            onChange={(e) => setVolume(Number(e.target.value))}
          />
        </div>
      )}

      <div className="actions-row" style={{ marginTop: 10 }}>
        {caps?.supports_preview && (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={!voiceId || previewing}
            onClick={() => void handlePreview()}
          >
            {previewing ? 'Previewing...' : 'Voice Preview'}
          </button>
        )}
        <button
          type="button"
          className="btn btn-primary btn-sm"
          disabled={!speaker}
          onClick={() =>
            speaker &&
            void onSaveSpeaker({
              speaker_name: speaker.speaker_name,
              provider,
              voice_id: voiceId,
              language,
              rate,
              pitch,
              volume,
              pause_seconds: pauseSeconds,
            })
          }
        >
          Apply to {speaker?.speaker_name ?? 'Speaker'}
        </button>
      </div>
    </div>
  );
}
