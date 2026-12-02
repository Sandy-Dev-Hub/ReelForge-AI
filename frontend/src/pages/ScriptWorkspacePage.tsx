import { useEffect, useState } from 'react';
import { scriptApi } from '../services/api';
import type { HookItem, Script, ScriptClaim, ScriptVersion } from '../types';

interface ScriptWorkspacePageProps {
  scripts: Script[];
  selectedScriptId: number | null;
  onSelectScript: (id: number) => void;
  onScriptUpdated: (updated: Script) => void;
  onScriptDeleted: (id: number) => void;
  onOpenVoiceoverStudio?: (script: Script) => void;
}

type WorkspaceTab = 'editor' | 'fact_check' | 'storyboard' | 'versions';

const CLAIM_BADGE: Record<string, string> = {
  Supported: 'badge-ok',
  'Partially supported': 'badge-warn',
  Contradicted: 'badge-danger',
  Unverified: 'badge-neutral',
  'Opinion or interpretation': 'badge-accent',
};

export function ScriptWorkspacePage({
  scripts,
  selectedScriptId,
  onSelectScript,
  onScriptUpdated,
  onScriptDeleted,
  onOpenVoiceoverStudio,
}: ScriptWorkspacePageProps) {
  const activeScript =
    scripts.find((s) => s.id === selectedScriptId) ?? scripts[0] ?? null;

  const [tab, setTab] = useState<WorkspaceTab>('editor');
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [tone, setTone] = useState('');
  const [targetDuration, setTargetDuration] = useState(45);
  const [actualDuration, setActualDuration] = useState<string>('');
  const [changeNote, setChangeNote] = useState('Edited draft');

  const [hooks, setHooks] = useState<HookItem[]>([]);
  const [claims, setClaims] = useState<ScriptClaim[]>([]);
  const [versions, setVersions] = useState<ScriptVersion[]>([]);

  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (activeScript) {
      setTitle(activeScript.title);
      setContent(activeScript.current_content);
      setTone(activeScript.tone);
      setTargetDuration(activeScript.target_duration_seconds);
      setActualDuration(
        activeScript.actual_duration_seconds != null
          ? String(activeScript.actual_duration_seconds)
          : ''
      );
      setHooks(activeScript.hooks ?? []);
      setClaims(activeScript.claims ?? []);
    }
  }, [activeScript]);

  useEffect(() => {
    if (activeScript && tab === 'versions') {
      void scriptApi.listScriptVersions(activeScript.id).then(setVersions).catch(() => {});
    }
  }, [activeScript, tab]);

  if (!activeScript) {
    return (
      <div className="card">
        <h1 className="page-title">Script Workspace</h1>
        <p className="page-subtitle">
          No scripts generated yet. Open <strong>AI Scriptwriter</strong> to create your first draft.
        </p>
      </div>
    );
  }

  const handleSave = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await scriptApi.updateScript(activeScript.id, {
        title: title.trim() || activeScript.title,
        current_content: content,
        tone,
        target_duration_seconds: Number(targetDuration),
        actual_duration_seconds: actualDuration ? Number(actualDuration) : null,
        change_note: changeNote.trim() || 'Saved revision',
        save_version: true,
      });
      onScriptUpdated(updated);
      setNotice(`Saved as version v${updated.current_version}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save script');
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateHooks = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await scriptApi.generateHooks(activeScript.id);
      setHooks(res.hooks);
      setNotice('Generated 5 alternative opening hooks.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate hooks');
    } finally {
      setBusy(false);
    }
  };

  const handleInsertHook = (hookText: string) => {
    const lines = content.split('\n');
    if (lines.length > 0) {
      lines[0] = hookText;
      setContent(lines.join('\n'));
      setNotice('Inserted selected hook into draft (click Save Revision to persist).');
    }
  };

  const handleRunFactCheck = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await scriptApi.factCheckScript(activeScript.id);
      setClaims(res);
      setNotice(`Analyzed ${res.length} claim(s) against selected sources.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Fact-check failed');
    } finally {
      setBusy(false);
    }
  };

  const handleReviewClaim = async (claim: ScriptClaim, approved: boolean) => {
    if (!claim.id) return;
    try {
      const updated = await scriptApi.reviewClaim(activeScript.id, claim.id, true, approved);
      setClaims((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update claim review');
    }
  };

  const handleRestoreVersion = async (versionId: number) => {
    setBusy(true);
    setError(null);
    try {
      const restored = await scriptApi.restoreScriptVersion(activeScript.id, versionId);
      onScriptUpdated(restored);
      const vList = await scriptApi.listScriptVersions(activeScript.id);
      setVersions(vList);
      setNotice(`Restored content into new revision v${restored.current_version}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Restore failed');
    } finally {
      setBusy(false);
    }
  };

  const handleCopyNarration = async () => {
    try {
      await navigator.clipboard.writeText(activeScript.narration_text);
      setNotice('TTS-ready narration copied to clipboard.');
    } catch {
      setError('Clipboard access unavailable in this browser context.');
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Script Workspace</h1>
          <p className="page-subtitle">
            {activeScript.video_format === 'short_form'
              ? 'Short-Form (9:16)'
              : activeScript.video_format === 'long_form'
                ? 'Long-Form (16:9)'
                : `Custom (${activeScript.aspect_ratio})`}{' '}
            · Version v{activeScript.current_version} · {activeScript.word_count} words · Est.{' '}
            {activeScript.estimated_duration_seconds}s
            {activeScript.actual_duration_seconds != null &&
              ` · Actual: ${activeScript.actual_duration_seconds}s`}
          </p>
        </div>

        <div className="actions-row">
          <select
            aria-label="Select script"
            className="select"
            style={{ width: 240 }}
            value={String(activeScript.id)}
            onChange={(e) => onSelectScript(Number(e.target.value))}
          >
            {scripts.map((s) => (
              <option key={s.id} value={String(s.id)}>
                {s.title} (v{s.current_version})
              </option>
            ))}
          </select>
          {onOpenVoiceoverStudio && (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => onOpenVoiceoverStudio(activeScript)}
            >
              Open in Voiceover Studio
            </button>
          )}
          <button
            type="button"
            className="btn btn-danger btn-sm"
            onClick={() => void onScriptDeleted(activeScript.id)}
          >
            Delete
          </button>
        </div>
      </div>

      {/* Sub-navigation tabs */}
      <div className="actions-row" style={{ marginBottom: 16, flexWrap: 'wrap' }}>
        <button
          type="button"
          className={`btn btn-sm ${tab === 'editor' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setTab('editor')}
        >
          Editor & Hooks
        </button>
        <button
          type="button"
          className={`btn btn-sm ${tab === 'fact_check' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setTab('fact_check')}
        >
          Fact-Check ({claims.length})
        </button>
        <button
          type="button"
          className={`btn btn-sm ${tab === 'storyboard' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setTab('storyboard')}
        >
          Storyboard ({activeScript.scenes.length} scenes)
        </button>
        <button
          type="button"
          className={`btn btn-sm ${tab === 'versions' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setTab('versions')}
        >
          Versions & Export
        </button>
      </div>

      {notice && <div className="alert-banner alert-success">{notice}</div>}
      {error && <div className="alert-banner alert-error">{error}</div>}

      {tab === 'editor' && (
        <div className="grid-2">
          <div className="card">
            <div className="form-field">
              <label className="form-label" htmlFor="ws-title">
                Script Title
              </label>
              <input
                id="ws-title"
                className="input"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="ws-tone">
                  Tone
                </label>
                <input
                  id="ws-tone"
                  className="input"
                  value={tone}
                  onChange={(e) => setTone(e.target.value)}
                />
              </div>
              <div className="form-field">
                <label className="form-label" htmlFor="ws-target-dur">
                  Target Duration (s)
                </label>
                <input
                  id="ws-target-dur"
                  type="number"
                  min={15}
                  max={3600}
                  className="input"
                  value={targetDuration}
                  onChange={(e) => setTargetDuration(Number(e.target.value))}
                />
              </div>
              <div className="form-field">
                <label className="form-label" htmlFor="ws-actual-dur">
                  Actual Recorded Duration (s)
                </label>
                <input
                  id="ws-actual-dur"
                  type="number"
                  className="input"
                  value={actualDuration}
                  onChange={(e) => setActualDuration(e.target.value)}
                  placeholder="Optional"
                />
              </div>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="ws-content">
                Script Content
              </label>
              <textarea
                id="ws-content"
                className="textarea"
                rows={13}
                value={content}
                onChange={(e) => setContent(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="ws-note">
                Revision Note
              </label>
              <input
                id="ws-note"
                className="input"
                value={changeNote}
                onChange={(e) => setChangeNote(e.target.value)}
              />
            </div>

            <button
              type="button"
              className="btn btn-primary"
              disabled={busy}
              onClick={() => void handleSave()}
            >
              {busy ? 'Saving...' : 'Save Revision'}
            </button>
          </div>

          <div>
            <div className="card" style={{ marginBottom: 16 }}>
              <div className="card-header">
                <h2 className="card-title">Hook Alternatives</h2>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={busy}
                  onClick={() => void handleGenerateHooks()}
                >
                  Generate Hooks
                </button>
              </div>
              {hooks.length === 0 ? (
                <p className="stat-meta">
                  Generate 5 alternative opening hooks (curiosity, mystery, surprising fact, question, documentary).
                </p>
              ) : (
                hooks.map((h, i) => (
                  <div
                    key={i}
                    style={{ padding: '8px 0', borderBottom: '1px solid var(--border-subtle)' }}
                  >
                    <div className="actions-row" style={{ justifyContent: 'space-between' }}>
                      <strong style={{ color: 'var(--accent)', fontSize: '0.82rem' }}>
                        {h.hook_type}
                      </strong>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleInsertHook(h.text)}
                      >
                        Insert Hook
                      </button>
                    </div>
                    <div style={{ fontSize: '0.88rem', marginTop: 4 }}>{h.text}</div>
                  </div>
                ))
              )}
            </div>

            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Narration & Usage Metadata</h2>
              </div>
              <div className="stat-meta">
                <strong>AI Provider:</strong> {activeScript.ai_provider_used || 'N/A'} ·{' '}
                <strong>Model:</strong> {activeScript.ai_model_used || 'N/A'}
              </div>
              <div className="stat-meta" style={{ marginTop: 6 }}>
                <strong>Estimated Duration:</strong> {activeScript.estimated_duration_seconds}s at{' '}
                {activeScript.wpm_rate} WPM (separate from actual recorded duration)
              </div>
              <div className="stat-label" style={{ marginTop: 12 }}>
                Spoken Narration (TTS-Ready Preview)
              </div>
              <pre
                style={{
                  whiteSpace: 'pre-wrap',
                  fontFamily: 'inherit',
                  fontSize: '0.85rem',
                  color: 'var(--text-secondary)',
                  backgroundColor: 'var(--bg-input)',
                  padding: 10,
                  borderRadius: 6,
                }}
              >
                {activeScript.narration_text}
              </pre>
            </div>
          </div>
        </div>
      )}

      {tab === 'fact_check' && (
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Research-Based Fact-Check</h2>
              <div className="stat-meta">
                Compares claims strictly against your selected sources. Automated checks do not guarantee truth.
              </div>
            </div>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={busy}
              onClick={() => void handleRunFactCheck()}
            >
              {busy ? 'Checking...' : 'Run Fact-Check'}
            </button>
          </div>

          {claims.length === 0 ? (
            <p className="stat-meta">Click Run Fact-Check to analyze claims in the current draft.</p>
          ) : (
            claims.map((claim, idx) => (
              <div
                key={claim.id ?? idx}
                style={{ padding: '12px 0', borderBottom: '1px solid var(--border-subtle)' }}
              >
                <div className="card-header" style={{ marginBottom: 6 }}>
                  <span className={`badge ${CLAIM_BADGE[claim.status] ?? 'badge-neutral'}`}>
                    {claim.status}
                  </span>
                  <span className="stat-meta">Confidence: {claim.confidence}</span>
                </div>
                <div style={{ fontWeight: 500, marginBottom: 6 }}>{claim.claim_text}</div>
                <div className="stat-meta">{claim.explanation}</div>
                {claim.suggested_correction && (
                  <div className="stat-meta" style={{ color: 'var(--warning)', marginTop: 4 }}>
                    Suggestion: {claim.suggested_correction}
                  </div>
                )}
                {claim.evidences.map((ev, eIdx) => (
                  <div key={eIdx} className="stat-meta" style={{ marginTop: 4 }}>
                    Source ({ev.source_type}):{' '}
                    <a
                      href={ev.source_url}
                      target="_blank"
                      rel="noreferrer"
                      style={{ color: 'var(--accent)' }}
                    >
                      {ev.source_name}
                    </a>{' '}
                    {ev.is_outdated && <span className="badge badge-warn">Outdated</span>}
                  </div>
                ))}
                <div className="actions-row" style={{ marginTop: 8 }}>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => void handleReviewClaim(claim, true)}
                  >
                    {claim.approved ? 'Approved ✓' : 'Approve Claim'}
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => void handleReviewClaim(claim, false)}
                  >
                    {claim.user_reviewed && !claim.approved ? 'Flagged for Edit' : 'Mark Needs Edit'}
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === 'storyboard' && (
        <div className="grid-2">
          {activeScript.scenes.map((scene) => (
            <div key={scene.scene_number} className="card">
              <div className="card-header">
                <h3 className="card-title">Scene {scene.scene_number}</h3>
                <span className="badge badge-neutral">
                  {scene.estimated_start_seconds}s –{' '}
                  {scene.estimated_start_seconds + scene.estimated_duration_seconds}s (
                  {scene.estimated_duration_seconds}s)
                </span>
              </div>
              <p style={{ fontSize: '0.88rem' }}>{scene.narration}</p>
              <div className="stat-meta">
                <strong>Visual:</strong> {scene.visual_description}
              </div>
              <div className="stat-meta">
                <strong>On-screen:</strong> {scene.on_screen_text}
              </div>
              <div className="stat-meta">
                <strong>Camera / Transition:</strong> {scene.camera_movement} · {scene.transition}
              </div>
              <div className="stat-meta">
                <strong>Audio:</strong> SFX: {scene.sfx_suggestion} · Music: {scene.music_mood}
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === 'versions' && (
        <div className="grid-2">
          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Version History</h2>
            </div>
            {versions.map((v) => (
              <div
                key={v.id}
                style={{ padding: '10px 0', borderBottom: '1px solid var(--border-subtle)' }}
              >
                <div className="card-header" style={{ marginBottom: 4 }}>
                  <strong>
                    v{v.version_number} — {v.change_note}
                  </strong>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={busy}
                    onClick={() => void handleRestoreVersion(v.id)}
                  >
                    Restore
                  </button>
                </div>
                <div className="stat-meta">
                  {v.word_count} words · Est. {v.estimated_duration_seconds}s ·{' '}
                  {new Date(v.created_at).toLocaleString()}
                </div>
              </div>
            ))}
          </div>

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Export Script & Narration</h2>
            </div>
            <div className="actions-row" style={{ flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => void handleCopyNarration()}
              >
                Copy Narration
              </button>
              <a
                className="btn btn-secondary"
                href={scriptApi.exportScriptUrl(activeScript.id, 'txt')}
                download={`${activeScript.title.replace(/\s+/g, '_')}.txt`}
              >
                Export TXT (TTS)
              </a>
              <a
                className="btn btn-secondary"
                href={scriptApi.exportScriptUrl(activeScript.id, 'md')}
                download={`${activeScript.title.replace(/\s+/g, '_')}.md`}
              >
                Export Markdown
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
