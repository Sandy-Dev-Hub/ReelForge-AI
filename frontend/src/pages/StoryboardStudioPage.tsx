import { useCallback, useEffect, useMemo, useState } from 'react';
import { storyboardApi } from '../services/api';
import type {
  AIProviderView,
  HardwareCapabilities,
  Project,
  Script,
  Storyboard,
  StoryboardShot,
} from '../types';

interface StoryboardStudioPageProps {
  projects: Project[];
  scripts: Script[];
  aiProviders: AIProviderView[];
  initialProjectId?: number | null;
  initialScriptId?: number | null;
}

const AUTHENTICITY_LABELS: Record<string, { label: string; cls: string }> = {
  authentic_evidence: { label: 'Authentic Evidence', cls: 'badge-ok' },
  licensed_stock: { label: 'Licensed Stock', cls: 'badge-neutral' },
  illustrative_generated: { label: 'Illustrative (Generated)', cls: 'badge-warn' },
  procedural_graphic: { label: 'Procedural Graphic', cls: 'badge-neutral' },
  user_provided: { label: 'User Provided', cls: 'badge-neutral' },
};

const VISUAL_TYPE_OPTIONS = [
  'historical_photograph',
  'historical_document',
  'stock_image',
  'stock_video',
  'ai_generated_illustration',
  'ai_generated_video',
  'map',
  'timeline',
  'diagram',
  'infographic',
  'article_evidence',
  'animated_text',
  'podcast_character',
  'screen_recording',
  'procedural_animation',
  'user_uploaded_media',
];

const AUTHENTICITY_OPTIONS = [
  'authentic_evidence',
  'licensed_stock',
  'illustrative_generated',
  'procedural_graphic',
  'user_provided',
];

function formatLabel(value: string): string {
  return value.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

export function StoryboardStudioPage({
  projects,
  scripts,
  aiProviders,
  initialProjectId,
  initialScriptId,
}: StoryboardStudioPageProps) {
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(
    initialProjectId ?? projects[0]?.id ?? null
  );
  const [selectedScriptId, setSelectedScriptId] = useState<number | null>(
    initialScriptId ?? null
  );
  const [storyboard, setStoryboard] = useState<Storyboard | null>(null);
  const [hardware, setHardware] = useState<HardwareCapabilities | null>(null);
  const [selectedShotId, setSelectedShotId] = useState<number | null>(null);
  const [draftShot, setDraftShot] = useState<StoryboardShot | null>(null);

  const [shotsPerScene, setShotsPerScene] = useState<string>('auto');
  const [useAi, setUseAi] = useState<boolean>(true);
  const [preserveLocked, setPreserveLocked] = useState<boolean>(true);

  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [savingShot, setSavingShot] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const activeAiProvider = useMemo(
    () => aiProviders.find((p) => p.is_active && p.available) ?? null,
    [aiProviders]
  );

  const projectScripts = useMemo(
    () =>
      selectedProjectId != null
        ? scripts.filter((s) => s.project_id === selectedProjectId || s.project_id == null)
        : scripts,
    [scripts, selectedProjectId]
  );

  useEffect(() => {
    if (selectedProjectId == null && projects.length > 0) {
      setSelectedProjectId(projects[0].id);
    }
  }, [projects, selectedProjectId]);

  useEffect(() => {
    void storyboardApi
      .getHardware()
      .then(setHardware)
      .catch(() => {
        // Non-blocking diagnostic
      });
  }, []);

  const loadStoryboard = useCallback(async (projectId: number) => {
    setLoading(true);
    setError(null);
    try {
      const sb = await storyboardApi.getStoryboard(projectId);
      setStoryboard(sb);
      setSelectedShotId((prev) =>
        prev && sb.shots.some((s) => s.id === prev) ? prev : sb.shots[0]?.id ?? null
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to load storyboard';
      if (msg.toLowerCase().includes('not yet generated') || msg.toLowerCase().includes('not found')) {
        setStoryboard(null);
        setSelectedShotId(null);
      } else {
        setError(msg);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (selectedProjectId != null) {
      void loadStoryboard(selectedProjectId);
    }
  }, [selectedProjectId, loadStoryboard]);

  useEffect(() => {
    const found = storyboard?.shots.find((s) => s.id === selectedShotId) ?? null;
    setDraftShot(found ? { ...found } : null);
  }, [storyboard, selectedShotId]);

  const handleGenerate = async (sceneNumber?: number) => {
    if (selectedProjectId == null) return;
    setGenerating(true);
    setError(null);
    setStatusMessage(null);
    try {
      const sb = await storyboardApi.generate(selectedProjectId, {
        script_id: selectedScriptId,
        use_ai: useAi && activeAiProvider != null,
        preserve_locked: preserveLocked,
        shots_per_scene: shotsPerScene === 'auto' ? null : Number(shotsPerScene),
        scene_number: sceneNumber ?? null,
      });
      setStoryboard(sb);
      setSelectedShotId(sb.shots[0]?.id ?? null);
      setStatusMessage(
        sceneNumber != null
          ? `Regenerated Scene ${sceneNumber} (${sb.generation_mode}).`
          : `Generated ${sb.shots.length} storyboard shots (${sb.generation_mode}).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Storyboard generation failed');
    } finally {
      setGenerating(false);
    }
  };

  const handleAddShot = async () => {
    if (selectedProjectId == null) return;
    setError(null);
    try {
      const created = await storyboardApi.createShot(selectedProjectId, {
        scene_number: (storyboard?.shots[storyboard.shots.length - 1]?.scene_number ?? 1),
        scene_title: 'New Custom Shot',
        duration_seconds: 4,
        visual_type: 'stock_image',
        visual_authenticity: 'licensed_stock',
        visual_description: 'Describe the visual for this shot...',
      });
      await loadStoryboard(selectedProjectId);
      setSelectedShotId(created.id);
      setStatusMessage('Added custom shot.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add shot');
    }
  };

  const handleSaveShot = async () => {
    if (selectedProjectId == null || !draftShot) return;
    setSavingShot(true);
    setError(null);
    setStatusMessage(null);
    try {
      const updated = await storyboardApi.updateShot(selectedProjectId, draftShot.id, {
        scene_title: draftShot.scene_title,
        narration_text: draftShot.narration_text,
        speaker_name: draftShot.speaker_name,
        duration_seconds: Number(draftShot.duration_seconds) || 1,
        visual_type: draftShot.visual_type,
        visual_authenticity: draftShot.visual_authenticity,
        visual_description: draftShot.visual_description,
        image_prompt: draftShot.image_prompt,
        video_prompt: draftShot.video_prompt,
        stock_query: draftShot.stock_query,
        camera_movement: draftShot.camera_movement,
        transition: draftShot.transition,
        text_overlay: draftShot.text_overlay,
        music_suggestion: draftShot.music_suggestion,
        sfx_suggestion: draftShot.sfx_suggestion,
        is_locked: draftShot.is_locked,
      });
      await loadStoryboard(selectedProjectId);
      setSelectedShotId(updated.id);
      setStatusMessage(`Saved Shot #${updated.shot_order}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save shot');
    } finally {
      setSavingShot(false);
    }
  };

  const handleToggleLock = async (shot: StoryboardShot) => {
    if (selectedProjectId == null) return;
    setError(null);
    try {
      await storyboardApi.updateShot(selectedProjectId, shot.id, { is_locked: !shot.is_locked });
      await loadStoryboard(selectedProjectId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to toggle lock');
    }
  };

  const handleDuplicate = async (shotId: number) => {
    if (selectedProjectId == null) return;
    setError(null);
    try {
      const sb = await storyboardApi.duplicateShot(selectedProjectId, shotId);
      setStoryboard(sb);
      setStatusMessage('Duplicated shot.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to duplicate shot');
    }
  };

  const handleDelete = async (shotId: number) => {
    if (selectedProjectId == null) return;
    setError(null);
    try {
      const sb = await storyboardApi.deleteShot(selectedProjectId, shotId);
      setStoryboard(sb);
      setSelectedShotId(sb.shots[0]?.id ?? null);
      setStatusMessage('Deleted shot.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete shot');
    }
  };

  const handleMove = async (index: number, direction: -1 | 1) => {
    if (selectedProjectId == null || !storyboard) return;
    const target = index + direction;
    if (target < 0 || target >= storyboard.shots.length) return;
    const ids = storyboard.shots.map((s) => s.id);
    const [moved] = ids.splice(index, 1);
    ids.splice(target, 0, moved);
    setError(null);
    try {
      const sb = await storyboardApi.reorderShots(selectedProjectId, ids);
      setStoryboard(sb);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reorder shots');
    }
  };

  if (projects.length === 0) {
    return (
      <div>
        <div className="page-header">
          <div>
            <h1 className="page-title">Storyboard Studio</h1>
            <p className="page-subtitle">Create a project first to generate a visual storyboard.</p>
          </div>
        </div>
        <div className="card">No projects found. Create a project from the Dashboard or Projects page.</div>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Storyboard Studio</h1>
          <p className="page-subtitle">
            Multi-shot visual production plan synced to Voiceover Studio timings (Phase 5.1).
          </p>
        </div>
        {storyboard && selectedProjectId != null && (
          <a
            href={storyboardApi.exportUrl(selectedProjectId, true)}
            className="btn btn-secondary"
            download
          >
            Export JSON (v1)
          </a>
        )}
      </div>

      {hardware && (
        <div className="card" style={{ marginBottom: 16 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', justifyContent: 'space-between' }}>
            <div>
              <strong>Mode A Ready:</strong> {hardware.cpu_cores} CPU cores ·{' '}
              {hardware.available_ram_mb > 0
                ? `${Math.round(hardware.available_ram_mb / 1024 * 10) / 10} GB free / ${Math.round(hardware.total_ram_mb / 1024 * 10) / 10} GB RAM`
                : 'RAM detected at runtime'}{' '}
              · {hardware.available_storage_gb} GB disk free
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <span className={`badge ${hardware.ffmpeg_available ? 'badge-ok' : 'badge-warn'}`}>
                {hardware.ffmpeg_available ? 'FFmpeg Ready' : 'FFmpeg Missing'}
              </span>
              <span className="badge badge-neutral">
                Preview: {hardware.recommended_preview_resolution}
              </span>
            </div>
          </div>
        </div>
      )}

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="grid-3" style={{ gap: 12, alignItems: 'end' }}>
          <div className="form-group">
            <label htmlFor="sb-project-select">Project</label>
            <select
              id="sb-project-select"
              value={selectedProjectId ?? ''}
              onChange={(e) => setSelectedProjectId(Number(e.target.value))}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.aspect_ratio})
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="sb-script-select">Source Script (Optional)</label>
            <select
              id="sb-script-select"
              value={selectedScriptId ?? ''}
              onChange={(e) => setSelectedScriptId(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">Latest project script / Voiceover scenes</option>
              {projectScripts.map((sc) => (
                <option key={sc.id} value={sc.id}>
                  {sc.title} ({sc.target_duration_seconds}s)
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="sb-shots-per-scene">Shots per Scene</label>
            <select
              id="sb-shots-per-scene"
              value={shotsPerScene}
              onChange={(e) => setShotsPerScene(e.target.value)}
            >
              <option value="auto">Auto (based on duration)</option>
              <option value="1">1 shot / scene</option>
              <option value="2">2 shots / scene</option>
              <option value="3">3 shots / scene</option>
              <option value="4">4 shots / scene</option>
            </select>
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'center', marginTop: 12 }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={useAi && activeAiProvider != null}
              disabled={activeAiProvider == null}
              onChange={(e) => setUseAi(e.target.checked)}
            />
            <span>
              AI-assisted visual suggestions{' '}
              {activeAiProvider ? `(${activeAiProvider.name})` : '(Rule-based Mode A active)'}
            </span>
          </label>

          <label style={{ display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={preserveLocked}
              onChange={(e) => setPreserveLocked(e.target.checked)}
            />
            <span>Preserve locked shots</span>
          </label>

          <div style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
            <button type="button" className="btn btn-secondary" onClick={() => void handleAddShot()}>
              + Add Shot
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={generating || selectedProjectId == null}
              onClick={() => void handleGenerate()}
            >
              {generating ? 'Generating...' : storyboard ? 'Regenerate Storyboard' : 'Generate Storyboard'}
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="alert-banner alert-error" role="alert" style={{ marginBottom: 16 }}>
          {error}
        </div>
      )}
      {statusMessage && (
        <div className="alert-banner alert-ok" style={{ marginBottom: 16 }}>
          {statusMessage}
        </div>
      )}

      {loading ? (
        <div className="card">Loading storyboard...</div>
      ) : !storyboard ? (
        <div className="card">
          <h2 className="card-title">No Storyboard Generated Yet</h2>
          <p className="page-subtitle" style={{ marginTop: 6 }}>
            Click <strong>Generate Storyboard</strong> to convert your Voiceover Studio scenes or script
            into a shot-by-shot visual plan. Works in free Mode A even without an AI API key.
          </p>
        </div>
      ) : (
        <>
          <div className="card" style={{ marginBottom: 16 }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', justifyContent: 'space-between' }}>
              <div>
                <strong>{storyboard.title}</strong> · {storyboard.shots.length} shots ·{' '}
                {storyboard.total_duration_seconds.toFixed(1)}s total · Aspect {storyboard.aspect_ratio}
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <span className="badge badge-neutral">Mode: {storyboard.generation_mode}</span>
                {storyboard.has_provisional_timings ? (
                  <span className="badge badge-warn">
                    Provisional Timings (Generate audio in Voiceover Studio for exact timings)
                  </span>
                ) : (
                  <span className="badge badge-ok">Synced to Voiceover Audio</span>
                )}
              </div>
            </div>
          </div>

          <div className="grid-2" style={{ alignItems: 'start' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {storyboard.shots.map((shot, idx) => {
                const authMeta = AUTHENTICITY_LABELS[shot.visual_authenticity] ?? {
                  label: formatLabel(shot.visual_authenticity),
                  cls: 'badge-neutral',
                };
                const isSelected = shot.id === selectedShotId;
                return (
                  <div
                    key={shot.id}
                    className="card"
                    onClick={() => setSelectedShotId(shot.id)}
                    style={{
                      cursor: 'pointer',
                      borderColor: isSelected ? '#f97316' : undefined,
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center' }}>
                      <div>
                        <strong>
                          #{shot.shot_order} · Scene {shot.scene_number}: {shot.scene_title}
                        </strong>
                        <div className="stat-meta">
                          {shot.start_seconds.toFixed(1)}s – {(shot.start_seconds + shot.duration_seconds).toFixed(1)}s (
                          {shot.duration_seconds.toFixed(1)}s) · {shot.speaker_name}
                          {shot.is_provisional_timing ? ' · Provisional' : ' · Audio-synced'}
                        </div>
                      </div>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                        <span className="badge badge-neutral">{formatLabel(shot.visual_type)}</span>
                        <span className={`badge ${authMeta.cls}`}>{authMeta.label}</span>
                        {shot.is_locked && <span className="badge badge-warn">Locked</span>}
                      </div>
                    </div>

                    <p style={{ margin: '8px 0', fontSize: '0.9rem', opacity: 0.9 }}>
                      {shot.narration_text || '(No narration text)'}
                    </p>
                    <div className="stat-meta" style={{ marginBottom: 8 }}>
                      Visual: {shot.visual_description}
                    </div>

                    <div
                      style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}
                      onClick={(e) => e.stopPropagation()}
                    >
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => void handleToggleLock(shot)}
                      >
                        {shot.is_locked ? 'Unlock' : 'Lock'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={idx === 0}
                        onClick={() => void handleMove(idx, -1)}
                      >
                        Up
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={idx === storyboard.shots.length - 1}
                        onClick={() => void handleMove(idx, 1)}
                      >
                        Down
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => void handleDuplicate(shot.id)}
                      >
                        Duplicate
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => void handleGenerate(shot.scene_number)}
                      >
                        Regen Scene
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={shot.is_locked}
                        title={shot.is_locked ? 'Unlock shot before deleting' : 'Delete shot'}
                        onClick={() => void handleDelete(shot.id)}
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            {draftShot && (
              <div className="card">
                <div className="card-header">
                  <h2 className="card-title">Edit Shot #{draftShot.shot_order}</h2>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    disabled={savingShot}
                    onClick={() => void handleSaveShot()}
                  >
                    {savingShot ? 'Saving...' : 'Save Shot'}
                  </button>
                </div>

                <div className="form-group">
                  <label>Scene Title</label>
                  <input
                    type="text"
                    value={draftShot.scene_title}
                    onChange={(e) => setDraftShot({ ...draftShot, scene_title: e.target.value })}
                  />
                </div>

                <div className="grid-2" style={{ gap: 10 }}>
                  <div className="form-group">
                    <label>Duration (seconds)</label>
                    <input
                      type="number"
                      min={0.5}
                      step={0.5}
                      value={draftShot.duration_seconds}
                      onChange={(e) =>
                        setDraftShot({ ...draftShot, duration_seconds: Number(e.target.value) })
                      }
                    />
                  </div>
                  <div className="form-group">
                    <label>Speaker</label>
                    <input
                      type="text"
                      value={draftShot.speaker_name}
                      onChange={(e) => setDraftShot({ ...draftShot, speaker_name: e.target.value })}
                    />
                  </div>
                </div>

                <div className="grid-2" style={{ gap: 10 }}>
                  <div className="form-group">
                    <label>Visual Type</label>
                    <select
                      value={draftShot.visual_type}
                      onChange={(e) => setDraftShot({ ...draftShot, visual_type: e.target.value })}
                    >
                      {VISUAL_TYPE_OPTIONS.map((vt) => (
                        <option key={vt} value={vt}>
                          {formatLabel(vt)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label>Visual Authenticity</label>
                    <select
                      value={draftShot.visual_authenticity}
                      onChange={(e) =>
                        setDraftShot({ ...draftShot, visual_authenticity: e.target.value })
                      }
                    >
                      {AUTHENTICITY_OPTIONS.map((va) => (
                        <option key={va} value={va}>
                          {formatLabel(va)}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="form-group">
                  <label>Narration Text</label>
                  <textarea
                    rows={2}
                    value={draftShot.narration_text}
                    onChange={(e) => setDraftShot({ ...draftShot, narration_text: e.target.value })}
                  />
                </div>

                <div className="form-group">
                  <label>Visual Description</label>
                  <textarea
                    rows={2}
                    value={draftShot.visual_description}
                    onChange={(e) =>
                      setDraftShot({ ...draftShot, visual_description: e.target.value })
                    }
                  />
                </div>

                <div className="form-group">
                  <label>Stock Media Search Query</label>
                  <input
                    type="text"
                    value={draftShot.stock_query}
                    onChange={(e) => setDraftShot({ ...draftShot, stock_query: e.target.value })}
                  />
                </div>

                <div className="form-group">
                  <label>Image Generation Prompt (Optional)</label>
                  <textarea
                    rows={2}
                    value={draftShot.image_prompt}
                    onChange={(e) => setDraftShot({ ...draftShot, image_prompt: e.target.value })}
                  />
                </div>

                <div className="form-group">
                  <label>Video Generation Prompt (Optional)</label>
                  <textarea
                    rows={2}
                    value={draftShot.video_prompt}
                    onChange={(e) => setDraftShot({ ...draftShot, video_prompt: e.target.value })}
                  />
                </div>

                <div className="grid-2" style={{ gap: 10 }}>
                  <div className="form-group">
                    <label>Camera Movement</label>
                    <input
                      type="text"
                      value={draftShot.camera_movement}
                      onChange={(e) =>
                        setDraftShot({ ...draftShot, camera_movement: e.target.value })
                      }
                    />
                  </div>
                  <div className="form-group">
                    <label>Transition</label>
                    <input
                      type="text"
                      value={draftShot.transition}
                      onChange={(e) => setDraftShot({ ...draftShot, transition: e.target.value })}
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label>Text Overlay</label>
                  <input
                    type="text"
                    value={draftShot.text_overlay}
                    onChange={(e) => setDraftShot({ ...draftShot, text_overlay: e.target.value })}
                  />
                </div>

                <div className="grid-2" style={{ gap: 10 }}>
                  <div className="form-group">
                    <label>Music Suggestion</label>
                    <input
                      type="text"
                      value={draftShot.music_suggestion}
                      onChange={(e) =>
                        setDraftShot({ ...draftShot, music_suggestion: e.target.value })
                      }
                    />
                  </div>
                  <div className="form-group">
                    <label>SFX Suggestion</label>
                    <input
                      type="text"
                      value={draftShot.sfx_suggestion}
                      onChange={(e) => setDraftShot({ ...draftShot, sfx_suggestion: e.target.value })}
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label>Source References</label>
                  {draftShot.source_references.length === 0 ? (
                    <div className="stat-meta">
                      No verified source references attached. Keep authenticity as stock, procedural,
                      or illustrative unless backed by a real source.
                    </div>
                  ) : (
                    <ul style={{ margin: '4px 0', paddingLeft: 18 }}>
                      {draftShot.source_references.map((src, i) => (
                        <li key={i} style={{ fontSize: '0.85rem' }}>
                          {src.title || 'Source'}{' '}
                          {src.url && (
                            <a href={src.url} target="_blank" rel="noreferrer">
                              ({src.url})
                            </a>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
