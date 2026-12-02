import { useRef, useState } from 'react';
import type { ProjectSpeaker, VoiceoverScene } from '../../types';

interface SceneAudioCardProps {
  scene: VoiceoverScene;
  speakers: ProjectSpeaker[];
  selected: boolean;
  isPaidProvider?: boolean;
  onSelect: () => void;
  onSaveScene: (
    sceneId: number,
    data: { narration_text?: string; speaker_name?: string; pause_seconds?: number }
  ) => Promise<void>;
  onGenerateScene: (sceneId: number) => Promise<void>;
  onCleanScene: (sceneId: number, regenerateAfter: boolean) => Promise<void>;
  onImportAudio: (sceneId: number, file: File) => Promise<void>;
  onPreviewScene: (scene: VoiceoverScene) => void;
}

export function SceneAudioCard({
  scene,
  speakers,
  selected,
  isPaidProvider = false,
  onSelect,
  onSaveScene,
  onGenerateScene,
  onCleanScene,
  onImportAudio,
  onPreviewScene,
}: SceneAudioCardProps) {
  const [editing, setEditing] = useState(false);
  const [showTtsInput, setShowTtsInput] = useState(false);
  const [text, setText] = useState(scene.narration_text);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const statusBadge = scene.is_outdated
    ? 'badge-warn'
    : scene.status === 'completed'
      ? 'badge-ok'
      : scene.status === 'failed'
        ? 'badge-danger'
        : 'badge-neutral';

  const statusLabel = scene.is_outdated ? 'outdated' : scene.status;

  return (
    <div
      onClick={onSelect}
      style={{
        padding: 12,
        borderRadius: 'var(--radius-sm)',
        border: `1px solid ${selected ? 'var(--accent)' : 'var(--border-subtle)'}`,
        backgroundColor: selected ? 'rgba(249, 115, 22, 0.06)' : 'var(--bg-input)',
        marginBottom: 10,
        cursor: 'pointer',
      }}
    >
      <div className="actions-row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
        <strong>Scene {scene.scene_number}</strong>
        <div className="actions-row">
          {scene.needs_cleanup && <span className="badge badge-warn">Needs cleanup</span>}
          <span className={`badge ${statusBadge}`}>{statusLabel}</span>
          <span className="stat-meta">
            {scene.actual_duration_seconds != null
              ? `${scene.actual_duration_seconds}s`
              : `~${scene.estimated_duration_seconds}s`}
          </span>
        </div>
      </div>

      <div className="form-grid" style={{ marginBottom: 6 }}>
        <select
          aria-label={`Speaker for Scene ${scene.scene_number}`}
          className="select"
          value={scene.speaker_name}
          onClick={(e) => e.stopPropagation()}
          onChange={(e) => void onSaveScene(scene.id, { speaker_name: e.target.value })}
        >
          {speakers.map((sp) => (
            <option key={sp.speaker_name} value={sp.speaker_name}>
              {sp.speaker_name}
            </option>
          ))}
          {!speakers.some((sp) => sp.speaker_name === scene.speaker_name) && (
            <option value={scene.speaker_name}>{scene.speaker_name}</option>
          )}
        </select>

        <input
          aria-label={`Pause after Scene ${scene.scene_number}`}
          type="number"
          min={0}
          max={5}
          step={0.1}
          className="input"
          value={scene.pause_seconds}
          onClick={(e) => e.stopPropagation()}
          onChange={(e) =>
            void onSaveScene(scene.id, { pause_seconds: Number(e.target.value) || 0 })
          }
          title="Pause after scene (seconds)"
        />
      </div>

      {editing ? (
        <div onClick={(e) => e.stopPropagation()}>
          <textarea
            className="textarea"
            rows={3}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <div className="actions-row" style={{ marginTop: 6 }}>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => {
                void onSaveScene(scene.id, { narration_text: text });
                setEditing(false);
              }}
            >
              Save Text
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                setText(scene.narration_text);
                setEditing(false);
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', margin: '4px 0 8px' }}>
          {scene.narration_text}
        </p>
      )}

      {scene.error_message && (
        <div className="stat-meta" style={{ color: 'var(--danger)', marginBottom: 6 }}>
          {scene.error_message}
        </div>
      )}

      {showTtsInput && (
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-subtle)',
            borderRadius: 6,
            padding: '6px 8px',
            marginBottom: 8,
            fontSize: '0.78rem',
            color: 'var(--text-secondary)',
          }}
          onClick={(e) => e.stopPropagation()}
        >
          <strong>TTS Input:</strong> {scene.tts_input ?? scene.narration_text}
        </div>
      )}

      <div className="actions-row" style={{ flexWrap: 'wrap' }} onClick={(e) => e.stopPropagation()}>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          onClick={() => void onGenerateScene(scene.id)}
        >
          {scene.audio_asset ? 'Regenerate' : 'Generate'}
        </button>
        {scene.needs_cleanup && (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => void onCleanScene(scene.id, !isPaidProvider)}
          >
            {isPaidProvider ? 'Clean Text' : 'Clean & Regenerate'}
          </button>
        )}
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => setShowTtsInput((v) => !v)}
        >
          {showTtsInput ? 'Hide TTS Input' : 'TTS Input'}
        </button>
        {scene.audio_asset && (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onPreviewScene(scene)}
          >
            Listen
          </button>
        )}
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => setEditing(true)}
        >
          Edit Text
        </button>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => fileRef.current?.click()}
        >
          Import Audio
        </button>
        <input
          ref={fileRef}
          type="file"
          accept=".mp3,.wav,.m4a,.ogg,.flac"
          style={{ display: 'none' }}
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) void onImportAudio(scene.id, file);
            e.target.value = '';
          }}
        />
      </div>
    </div>
  );
}
