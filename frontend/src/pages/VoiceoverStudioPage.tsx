import { useCallback, useEffect, useState } from 'react';
import { AudioPlayer } from '../components/voice/AudioPlayer';
import { AudioTimeline } from '../components/voice/AudioTimeline';
import { AudioWaveform } from '../components/voice/AudioWaveform';
import { GenerationQueue } from '../components/voice/GenerationQueue';
import { SceneAudioCard } from '../components/voice/SceneAudioCard';
import { SpeakerManager } from '../components/voice/SpeakerManager';
import { VoiceSelector } from '../components/voice/VoiceSelector';
import { voiceApi } from '../services/api';
import type {
  AudioFormatType,
  Project,
  ProjectSpeaker,
  ProjectVoiceoverState,
  Script,
  TTSProviderStatus,
  VoiceoverScene,
} from '../types';

interface VoiceoverStudioPageProps {
  projects: Project[];
  scripts: Script[];
  initialProjectId?: number | null;
  initialScriptId?: number | null;
}

export function VoiceoverStudioPage({
  projects,
  scripts,
  initialProjectId,
  initialScriptId,
}: VoiceoverStudioPageProps) {
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(
    initialProjectId ?? projects[0]?.id ?? null
  );
  const [selectedScriptId, setSelectedScriptId] = useState<number | null>(
    initialScriptId ?? scripts[0]?.id ?? null
  );

  const [providers, setProviders] = useState<TTSProviderStatus[]>([]);
  const [state, setState] = useState<ProjectVoiceoverState | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<number | null>(null);
  const [activeSpeakerName, setActiveSpeakerName] = useState<string>('Narrator');

  const [outputFormat, setOutputFormat] = useState<AudioFormatType>('mp3');
  const [trimSilence, setTrimSilence] = useState(false);
  const [mergeVolume, setMergeVolume] = useState(1.0);
  const [normalizeLoudness, setNormalizeLoudness] = useState(true);

  const [playerSrc, setPlayerSrc] = useState<string | null>(null);
  const [playerTitle, setPlayerTitle] = useState<string>('No audio selected');
  const [playerSpeaker, setPlayerSpeaker] = useState<string | undefined>(undefined);
  const [activePeaks, setActivePeaks] = useState<number[]>([]);

  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadVoiceover = useCallback(async (projId: number) => {
    try {
      const [provList, voState] = await Promise.all([
        voiceApi.listProviders(),
        voiceApi.getProjectVoiceover(projId),
      ]);
      setProviders(provList);
      setState(voState);
      if (voState.speakers.length > 0) {
        setActiveSpeakerName((prev) =>
          voState.speakers.some((s) => s.speaker_name === prev)
            ? prev
            : voState.speakers[0].speaker_name
        );
      }
      if (voState.merged_audio_path) {
        setActivePeaks(voState.merged_waveform_peaks);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load Voiceover Studio');
    }
  }, []);

  useEffect(() => {
    if (selectedProjectId != null) {
      void loadVoiceover(selectedProjectId);
    }
  }, [selectedProjectId, loadVoiceover]);

  // Poll while a job is queued or processing
  const hasRunningJob = Boolean(
    state?.jobs.some((j) => j.status === 'queued' || j.status === 'processing')
  );
  useEffect(() => {
    if (!hasRunningJob || selectedProjectId == null) return;
    const timer = setInterval(() => {
      void loadVoiceover(selectedProjectId);
    }, 1500);
    return () => clearInterval(timer);
  }, [hasRunningJob, selectedProjectId, loadVoiceover]);

  if (projects.length === 0 || selectedProjectId == null) {
    return (
      <div className="card">
        <h1 className="page-title">Voiceover Studio</h1>
        <p className="page-subtitle">
          Create a project in <strong>Projects</strong> first, then import a script to generate or import voiceovers.
        </p>
      </div>
    );
  }

  const scenes = state?.scenes ?? [];
  const speakers = state?.speakers ?? [];
  const activeSpeaker: ProjectSpeaker | null =
    speakers.find((s) => s.speaker_name === activeSpeakerName) ?? speakers[0] ?? null;

  const outdatedCount = scenes.filter((s) => s.is_outdated).length;
  const cleanupCount = scenes.filter((s) => s.needs_cleanup).length;

  const handleImportScript = async () => {
    if (selectedScriptId == null) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await voiceApi.importScript(selectedProjectId, selectedScriptId);
      setState(updated);
      setNotice(`Imported ${updated.scenes.length} scene(s) into Voiceover Studio.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to import script');
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateScenes = async (sceneIds: number[]) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await voiceApi.generateVoiceover(selectedProjectId, {
        scene_ids: sceneIds,
        output_format: outputFormat,
        use_cache: true,
      });
      await loadVoiceover(selectedProjectId);
      setNotice(`Queued voice generation for ${sceneIds.length} scene(s).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start generation');
    } finally {
      setBusy(false);
    }
  };

  const handleMerge = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await voiceApi.mergeVoiceover(selectedProjectId, {
        output_format: outputFormat,
        normalize_loudness: normalizeLoudness,
        trim_silence: trimSilence,
        volume: mergeVolume,
      });
      setState(updated);
      setPlayerSrc(voiceApi.exportAudioUrl(selectedProjectId, undefined, false, Date.now()));
      setPlayerTitle(`Complete Narration (${outputFormat.toUpperCase()})`);
      setPlayerSpeaker(undefined);
      setActivePeaks(updated.merged_waveform_peaks);
      setNotice(`Merged complete narration (${updated.total_duration_seconds.toFixed(2)}s).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to merge narration');
    } finally {
      setBusy(false);
    }
  };

  const handlePreviewScene = (scene: VoiceoverScene) => {
    setSelectedSceneId(scene.id);
    setPlayerSrc(voiceApi.exportAudioUrl(selectedProjectId, scene.id, false, Date.now()));
    setPlayerTitle(`Scene ${scene.scene_number}`);
    setPlayerSpeaker(scene.speaker_name);
    setActivePeaks(scene.audio_asset?.waveform_peaks ?? []);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Voiceover Studio</h1>
          <p className="page-subtitle">
            Generate single-speaker or multi-speaker narration, import recordings, and export timeline-synced audio.
          </p>
        </div>

        <div className="actions-row" style={{ flexWrap: 'wrap' }}>
          <select
            aria-label="Select project for voiceover"
            className="select"
            style={{ width: 200 }}
            value={String(selectedProjectId)}
            onChange={(e) => setSelectedProjectId(Number(e.target.value))}
          >
            {projects.map((p) => (
              <option key={p.id} value={String(p.id)}>
                {p.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Select script to import"
            className="select"
            style={{ width: 220 }}
            value={selectedScriptId != null ? String(selectedScriptId) : ''}
            onChange={(e) => setSelectedScriptId(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">Select script...</option>
            {scripts.map((s) => (
              <option key={s.id} value={String(s.id)}>
                {s.title} (v{s.current_version})
              </option>
            ))}
          </select>

          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={busy || selectedScriptId == null}
            onClick={() => void handleImportScript()}
          >
            Import Script Scenes
          </button>
        </div>
      </div>

      {cleanupCount > 0 && (
        <div
          className="alert-banner alert-error"
          role="status"
          style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}
        >
          <span>
            {cleanupCount} scene(s) contain Markdown or script labels (e.g. **Spoken Narration:**). Clean them before regenerating audio.
          </span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={busy}
            onClick={() => {
              void voiceApi.cleanScenes(selectedProjectId).then((updated) => {
                setState(updated);
                setNotice('Cleaned narration text across scenes and marked affected audio outdated.');
              });
            }}
          >
            Clean All Narration Text
          </button>
        </div>
      )}
      {outdatedCount > 0 && (
        <div className="alert-banner alert-error" role="status">
          {outdatedCount} scene(s) have outdated audio because the script or narration was edited. Regenerate affected scenes before exporting.
        </div>
      )}
      {notice && <div className="alert-banner alert-success">{notice}</div>}
      {error && <div className="alert-banner alert-error">{error}</div>}

      {/* 3-Panel Studio Workspace */}
      <div className="voiceover-grid">
        {/* LEFT PANEL: Script & Scenes */}
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Script & Scenes ({scenes.length})</h2>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={busy || scenes.length === 0}
              onClick={() => void handleGenerateScenes(scenes.map((s) => s.id))}
            >
              Generate All
            </button>
          </div>

          {scenes.length === 0 ? (
            <p className="stat-meta">
              No scenes in this project yet. Select a script above and click <strong>Import Script Scenes</strong>.
            </p>
          ) : (
            scenes.map((sc) => {
              const spMeta = speakers.find((sp) => sp.speaker_name === sc.speaker_name);
              const isPaid = spMeta?.provider === 'elevenlabs';
              return (
                <SceneAudioCard
                  key={sc.id}
                  scene={sc}
                  speakers={speakers}
                  selected={selectedSceneId === sc.id}
                  isPaidProvider={isPaid}
                  onSelect={() => setSelectedSceneId(sc.id)}
                  onSaveScene={async (sid, data) => {
                    await voiceApi.updateScene(selectedProjectId, sid, data);
                    await loadVoiceover(selectedProjectId);
                  }}
                  onGenerateScene={(sid) => handleGenerateScenes([sid])}
                  onCleanScene={async (sid, regenerateAfter) => {
                    const updated = await voiceApi.cleanScenes(selectedProjectId, sid);
                    setState(updated);
                    if (regenerateAfter) {
                      await handleGenerateScenes([sid]);
                    } else {
                      setNotice(`Cleaned Scene ${sc.scene_number} narration text. Click Regenerate when ready.`);
                    }
                  }}
                  onImportAudio={async (sid, file) => {
                    await voiceApi.importAudioFile(selectedProjectId, file, sid, sc.speaker_name);
                    await loadVoiceover(selectedProjectId);
                    setNotice(`Imported audio for Scene ${sc.scene_number}.`);
                  }}
                  onPreviewScene={handlePreviewScene}
                />
              );
            })
          )}
        </div>

        {/* MIDDLE PANEL: Audio Workspace */}
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Audio Workspace</h2>
            <div className="actions-row">
              <select
                aria-label="Export format"
                className="select"
                style={{ width: 90 }}
                value={outputFormat}
                onChange={(e) => setOutputFormat(e.target.value as AudioFormatType)}
              >
                <option value="mp3">MP3</option>
                <option value="wav">WAV</option>
              </select>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={busy || scenes.every((s) => !s.audio_asset)}
                onClick={() => void handleMerge()}
              >
                Merge All
              </button>
            </div>
          </div>

          <div style={{ marginBottom: 14 }}>
            <AudioWaveform peaks={activePeaks} label={playerTitle} />
          </div>

          <div style={{ marginBottom: 14 }}>
            <AudioPlayer src={playerSrc} title={playerTitle} speaker={playerSpeaker} autoPlay />
          </div>

          <div className="form-grid" style={{ marginBottom: 12 }}>
            <label className="checkbox-row" style={{ padding: '4px 0' }}>
              <input
                type="checkbox"
                checked={normalizeLoudness}
                onChange={(e) => setNormalizeLoudness(e.target.checked)}
              />
              <span>Loudness Normalize (-16 LUFS)</span>
            </label>
            <label className="checkbox-row" style={{ padding: '4px 0' }}>
              <input
                type="checkbox"
                checked={trimSilence}
                onChange={(e) => setTrimSilence(e.target.checked)}
              />
              <span>Trim Leading/Trailing Silence</span>
            </label>
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="vo-merge-vol">
              Master Volume: {Math.round(mergeVolume * 100)}%
            </label>
            <input
              id="vo-merge-vol"
              type="range"
              min={0.4}
              max={1.6}
              step={0.05}
              value={mergeVolume}
              onChange={(e) => setMergeVolume(Number(e.target.value))}
            />
          </div>

          {state?.merged_audio_path && (
            <div className="actions-row" style={{ marginBottom: 14 }}>
              <a
                className="btn btn-secondary btn-sm"
                href={voiceApi.exportAudioUrl(selectedProjectId, undefined, true)}
                download={`project_${selectedProjectId}_narration.${outputFormat}`}
              >
                Download Complete Narration
              </a>
            </div>
          )}

          {state && <AudioTimeline timeline={state.timeline} />}

          {state && (
            <GenerationQueue
              jobs={state.jobs}
              onCancel={async (jid) => {
                await voiceApi.cancelJob(jid);
                await loadVoiceover(selectedProjectId);
              }}
              onRetry={async (jid) => {
                await voiceApi.retryJob(jid);
                await loadVoiceover(selectedProjectId);
              }}
            />
          )}
        </div>

        {/* RIGHT PANEL: Voice Settings & Speakers */}
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Voice Settings</h2>
          </div>

          <SpeakerManager
            speakers={speakers}
            activeSpeakerName={activeSpeakerName}
            onSelectSpeaker={setActiveSpeakerName}
            onAddSpeaker={async (name) => {
              await voiceApi.upsertSpeaker(selectedProjectId, {
                speaker_name: name,
                provider: 'edge_tts',
                voice_id: '',
                language: 'en',
                rate: 1.0,
                pitch: 0,
                volume: 1.0,
                pause_seconds: 0.35,
              });
              setActiveSpeakerName(name);
              await loadVoiceover(selectedProjectId);
            }}
          />

          <VoiceSelector
            providers={providers}
            speaker={activeSpeaker}
            onSaveSpeaker={async (data) => {
              await voiceApi.upsertSpeaker(selectedProjectId, data);
              await loadVoiceover(selectedProjectId);
              setNotice(`Saved voice settings for ${data.speaker_name}.`);
            }}
            onProvidersUpdated={setProviders}
            onPreviewBlob={(blobUrl, label) => {
              setPlayerSrc(blobUrl);
              setPlayerTitle(label);
              setPlayerSpeaker(activeSpeaker?.speaker_name);
            }}
          />
        </div>
      </div>
    </div>
  );
}
