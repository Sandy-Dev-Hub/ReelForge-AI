import { useEffect, useState, type FormEvent } from 'react';
import { scriptApi } from '../services/api';
import type {
  AIProviderView,
  AspectRatioType,
  CreatorProfile,
  DetailLevelType,
  Project,
  ProviderStatus,
  ResearchModeType,
  SavedIdea,
  Script,
  TopicAnalysis,
  VideoFormatType,
} from '../types';

interface ScriptwriterPageProps {
  profiles: CreatorProfile[];
  projects: Project[];
  savedIdeas: SavedIdea[];
  aiProviders: AIProviderView[];
  initialTopic?: string;
  initialSources?: Array<Record<string, unknown>>;
  onOpenAIProviders: () => void;
  onScriptCreated: (script: Script) => void;
}

const SHORT_PRESETS = [
  { label: '15s', seconds: 15 },
  { label: '30s', seconds: 30 },
  { label: '45s', seconds: 45 },
  { label: '60s', seconds: 60 },
  { label: '90s', seconds: 90 },
  { label: '2m', seconds: 120 },
  { label: '3m', seconds: 180 },
];

const LONG_PRESETS = [
  { label: '1m', seconds: 60 },
  { label: '3m', seconds: 180 },
  { label: '5m', seconds: 300 },
  { label: '10m', seconds: 600 },
  { label: '15m', seconds: 900 },
  { label: '30m', seconds: 1800 },
  { label: '60m', seconds: 3600 },
];

const CUSTOM_PRESETS = [
  { label: '30s', seconds: 30 },
  { label: '60s', seconds: 60 },
  { label: '90s', seconds: 90 },
  { label: '2m', seconds: 120 },
  { label: '3m', seconds: 180 },
  { label: '5m', seconds: 300 },
  { label: '15m', seconds: 900 },
];

const SHORT_STRUCTURE = [
  'Hook',
  'Context',
  'Main revelation or development',
  'Interesting supporting detail',
  'Ending or audience question',
];

const LONG_STRUCTURE = [
  'Opening hook',
  'Introduction',
  'Background and context',
  'Main narrative sections',
  'Evidence and supporting details',
  'Important discoveries',
  'Analysis and unanswered questions',
  'Conclusion',
  'Optional audience engagement',
];

export function ScriptwriterPage({
  profiles,
  projects,
  savedIdeas,
  aiProviders,
  initialTopic = '',
  initialSources = [],
  onOpenAIProviders,
  onScriptCreated,
}: ScriptwriterPageProps) {
  const activeProvider = aiProviders.find((p) => p.is_active && p.available);

  const [savedIdeaId, setSavedIdeaId] = useState<string>('');
  const [projectId, setProjectId] = useState<string>('');
  const [profileId, setProfileId] = useState<string>('');
  const [topic, setTopic] = useState(initialTopic);
  const [videoFormat, setVideoFormat] = useState<VideoFormatType>('short_form');
  const [aspectRatio, setAspectRatio] = useState<AspectRatioType>('9:16');
  const [targetDuration, setTargetDuration] = useState(45);
  const [durationUnit, setDurationUnit] = useState<'seconds' | 'minutes'>('seconds');
  const [wpmRate, setWpmRate] = useState(145);

  const [language, setLanguage] = useState('en');
  const [tone, setTone] = useState('Conversational and informative');
  const [audience, setAudience] = useState('Curious general audience');
  const [style, setStyle] = useState('Documentary');
  const [detailLevel, setDetailLevel] = useState<DetailLevelType>('balanced');
  const [numScenes, setNumScenes] = useState(5);
  const [structureText, setStructureText] = useState(SHORT_STRUCTURE.join('\n'));

  const [sources, setSources] = useState<Array<Record<string, unknown> & { selected: boolean }>>(
    initialSources.map((s) => ({ ...s, selected: true }))
  );
  const [autoResearchEnabled, setAutoResearchEnabled] = useState(true);
  const [researchMode, setResearchMode] = useState<ResearchModeType>('standard');
  const [autoProviders, setAutoProviders] = useState<ProviderStatus[]>([]);
  const [researching, setResearching] = useState(false);
  const [researchConflicts, setResearchConflicts] = useState<
    Array<{ type: string; description: string; source_url: string }>
  >([]);
  const [researchGaps, setResearchGaps] = useState<string[]>([]);
  const [researchCached, setResearchCached] = useState(false);

  const [manualSourceName, setManualSourceName] = useState('');
  const [manualSourceUrl, setManualSourceUrl] = useState('');
  const [manualSourceExcerpt, setManualSourceExcerpt] = useState('');

  const [analysis, setAnalysis] = useState<TopicAnalysis | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void scriptApi
      .listAutoResearchProviders()
      .then(setAutoProviders)
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (initialTopic) setTopic(initialTopic);
    if (initialSources.length > 0) {
      setSources(initialSources.map((s) => ({ ...s, selected: true })));
    }
  }, [initialTopic, initialSources]);

  const handleFormatChange = (fmt: VideoFormatType) => {
    setVideoFormat(fmt);
    if (fmt === 'short_form') {
      setAspectRatio('9:16');
      setTargetDuration(45);
      setDurationUnit('seconds');
      setWpmRate(145);
      setNumScenes(5);
      setStructureText(SHORT_STRUCTURE.join('\n'));
    } else if (fmt === 'long_form') {
      setAspectRatio('16:9');
      setTargetDuration(300);
      setDurationUnit('minutes');
      setWpmRate(135);
      setNumScenes(10);
      setStructureText(LONG_STRUCTURE.join('\n'));
    } else {
      setWpmRate(140);
      setNumScenes(6);
    }
  };

  const handlePresetClick = (seconds: number) => {
    setTargetDuration(seconds);
    if (seconds >= 120 && seconds % 60 === 0) {
      setDurationUnit('minutes');
    } else {
      setDurationUnit('seconds');
    }
  };

  const displayedDurationValue =
    durationUnit === 'minutes'
      ? Math.max(1, Math.round((targetDuration / 60) * 10) / 10)
      : targetDuration;

  const handleCustomDurationInput = (rawVal: number) => {
    const secs = durationUnit === 'minutes' ? Math.round(rawVal * 60) : Math.round(rawVal);
    setTargetDuration(Math.max(15, Math.min(3600, secs || 15)));
  };

  const presets =
    videoFormat === 'short_form'
      ? SHORT_PRESETS
      : videoFormat === 'long_form'
        ? LONG_PRESETS
        : CUSTOM_PRESETS;

  const estimatedWords = Math.max(1, Math.round((targetDuration / 60) * wpmRate));

  const compatibilityWarning =
    videoFormat === 'short_form' && targetDuration > 60
      ? `Platform note: ${targetDuration}s exceeds the classic 60s limit on some feeds. YouTube Shorts supports up to 3 minutes; TikTok and Instagram Reels limits vary by account/region.`
      : null;

  const handleSelectSavedIdea = (idStr: string) => {
    setSavedIdeaId(idStr);
    const idea = savedIdeas.find((i) => String(i.id) === idStr);
    if (idea) {
      setTopic(idea.title);
      const ideaSources = (idea.sources || []).map((s) => ({
        name: s.name,
        url: s.url,
        summary: idea.summary,
        selected: true,
      }));
      setSources(ideaSources);
    }
  };

  const handleSelectProfile = (idStr: string) => {
    setProfileId(idStr);
    const prof = profiles.find((p) => String(p.id) === idStr);
    if (prof) {
      setLanguage(prof.default_language);
      setTone(prof.preferred_tone);
    }
  };

  const addManualSource = () => {
    if (!manualSourceName.trim() || !manualSourceUrl.trim()) return;
    setSources((prev) => [
      ...prev,
      {
        name: manualSourceName.trim(),
        url: manualSourceUrl.trim(),
        excerpt: manualSourceExcerpt.trim(),
        selected: true,
      },
    ]);
    setManualSourceName('');
    setManualSourceUrl('');
    setManualSourceExcerpt('');
  };

  const selectedSources = sources
    .filter((s) => s.selected)
    .map(({ selected: _omit, ...rest }) => rest);

  const handleRunAutoResearch = async () => {
    if (!topic.trim()) {
      setError('Enter a topic first to run automated research.');
      return;
    }
    setResearching(true);
    setError(null);
    try {
      const nicheVal = profiles.find((p) => String(p.id) === profileId)?.niche ?? '';
      const res = await scriptApi.runAutoResearch({
        topic: topic.trim(),
        mode: researchMode,
        niche: nicheVal,
      });
      const collected = res.sources.map((s) => ({ ...s, name: s.title, selected: true }));
      setSources(collected);
      setResearchConflicts(res.conflicts);
      setResearchGaps(res.knowledge_gaps);
      setResearchCached(res.cached);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Automated research failed');
    } finally {
      setResearching(false);
    }
  };

  const handleAnalyzeTopic = async () => {
    if (!topic.trim()) {
      setError('Enter a topic first.');
      return;
    }
    setAnalyzing(true);
    setError(null);
    try {
      const res = await scriptApi.analyzeTopic({
        topic: topic.trim(),
        niche: profiles.find((p) => String(p.id) === profileId)?.niche ?? '',
        sources: selectedSources,
        auto_research: autoResearchEnabled,
        research_mode: researchMode,
      });
      setAnalysis(res);
      if (selectedSources.length === 0 && res.sources_used.length > 0) {
        setSources(
          res.sources_used.map((s) => ({
            ...s,
            name: s.title ?? s.name ?? 'Source',
            selected: true,
          }))
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Topic analysis failed');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    if (generating) {
      return;
    }
    if (!topic.trim()) {
      setError('Topic is required.');
      return;
    }
    setGenerating(true);
    setError(null);
    try {
      const sections = structureText
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);
      const script = await scriptApi.generateScript({
        topic: topic.trim(),
        video_format: videoFormat,
        aspect_ratio: aspectRatio,
        target_duration_seconds: Number(targetDuration),
        language: language.trim() || 'en',
        tone: tone.trim() || 'Conversational',
        audience: audience.trim() || 'General audience',
        storytelling_style: style,
        structure_sections: sections,
        num_scenes: Number(numScenes) || 5,
        detail_level: detailLevel,
        wpm_rate: Number(wpmRate) || 140,
        profile_id: profileId ? Number(profileId) : null,
        project_id: projectId ? Number(projectId) : null,
        saved_idea_id: savedIdeaId ? Number(savedIdeaId) : null,
        selected_sources: selectedSources,
      });
      onScriptCreated(script);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate script');
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Scriptwriter</h1>
          <p className="page-subtitle">
            Analyze topics, select verified sources, and generate original short-form, long-form, or custom scripts.
          </p>
        </div>
        {activeProvider ? (
          <span className="badge badge-ok">
            Active: {activeProvider.name} ({activeProvider.selected_model})
          </span>
        ) : (
          <button type="button" className="btn btn-primary" onClick={onOpenAIProviders}>
            Configure AI Provider
          </button>
        )}
      </div>

      {!activeProvider && (
        <div className="alert-banner alert-error">
          No active AI provider is configured. Configure Google Gemini (free tier), Ollama (optional local), or an OpenAI-compatible provider in{' '}
          <strong>AI Provider Manager</strong> before generating scripts.
        </div>
      )}

      {error && <div className="alert-banner alert-error">{error}</div>}
      {generating && activeProvider && (
        <div className="alert-banner alert-success" role="status">
          Generating script with <strong>{activeProvider.name}</strong> ({activeProvider.selected_model})...
          If the API returns temporary high-demand 503 overload, ReelForge AI automatically retries up to 3 times with exponential backoff. Your inputs are preserved if generation fails.
        </div>
      )}

      <div className="grid-2">
        <form className="card" onSubmit={handleGenerate}>
          <div className="card-header">
            <h2 className="card-title">Script Configuration</h2>
          </div>

          <div className="form-grid">
            <div className="form-field">
              <label className="form-label" htmlFor="sw-saved-idea">
                From Saved Idea (Optional)
              </label>
              <select
                id="sw-saved-idea"
                className="select"
                value={savedIdeaId}
                onChange={(e) => handleSelectSavedIdea(e.target.value)}
              >
                <option value="">Custom Topic</option>
                {savedIdeas.map((idea) => (
                  <option key={idea.id} value={String(idea.id)}>
                    {idea.title}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="sw-project">
                Link to Project (Optional)
              </label>
              <select
                id="sw-project"
                className="select"
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
              >
                <option value="">None</option>
                {projects.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="sw-topic">
              Topic
            </label>
            <input
              id="sw-topic"
              className="input"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g., Why Deep-Sea Creatures Produce Light"
              required
            />
          </div>

          <div className="form-grid">
            <div className="form-field">
              <label className="form-label" htmlFor="sw-format">
                Video Format
              </label>
              <select
                id="sw-format"
                className="select"
                value={videoFormat}
                onChange={(e) => handleFormatChange(e.target.value as VideoFormatType)}
              >
                <option value="short_form">Short-Form (9:16 · 15–180s)</option>
                <option value="long_form">Long-Form (16:9 · 1–60 min)</option>
                <option value="custom">Custom Format (15s–60 min)</option>
              </select>
            </div>

            {videoFormat === 'custom' && (
              <div className="form-field">
                <label className="form-label" htmlFor="sw-aspect">
                  Aspect Ratio
                </label>
                <select
                  id="sw-aspect"
                  className="select"
                  value={aspectRatio}
                  onChange={(e) => setAspectRatio(e.target.value as AspectRatioType)}
                >
                  <option value="9:16">9:16 (Vertical)</option>
                  <option value="16:9">16:9 (Landscape)</option>
                  <option value="1:1">1:1 (Square)</option>
                </select>
              </div>
            )}

            <div className="form-field">
              <label className="form-label" htmlFor="sw-wpm">
                Speaking Speed (WPM)
              </label>
              <input
                id="sw-wpm"
                type="number"
                min={100}
                max={180}
                className="input"
                value={wpmRate}
                onChange={(e) => setWpmRate(Number(e.target.value) || 140)}
              />
            </div>
          </div>

          {/* Duration Presets & Custom Unit Input */}
          <div className="form-field">
            <span className="form-label">Duration Presets</span>
            <div className="actions-row" style={{ flexWrap: 'wrap', marginBottom: 8 }}>
              {presets.map((p) => (
                <button
                  key={p.seconds}
                  type="button"
                  className={`btn btn-sm ${
                    targetDuration === p.seconds ? 'btn-primary' : 'btn-secondary'
                  }`}
                  onClick={() => handlePresetClick(p.seconds)}
                >
                  {p.label}
                </button>
              ))}
            </div>

            <div className="form-grid">
              <div className="form-field" style={{ marginBottom: 0 }}>
                <label className="form-label" htmlFor="sw-duration">
                  Custom Duration ({durationUnit})
                </label>
                <input
                  id="sw-duration"
                  type="number"
                  min={durationUnit === 'minutes' ? 1 : 15}
                  max={durationUnit === 'minutes' ? 60 : 3600}
                  step={durationUnit === 'minutes' ? 0.5 : 5}
                  className="input"
                  value={displayedDurationValue}
                  onChange={(e) => handleCustomDurationInput(Number(e.target.value))}
                />
              </div>
              <div className="form-field" style={{ marginBottom: 0 }}>
                <label className="form-label" htmlFor="sw-duration-unit">
                  Unit
                </label>
                <select
                  id="sw-duration-unit"
                  className="select"
                  value={durationUnit}
                  onChange={(e) =>
                    setDurationUnit(e.target.value as 'seconds' | 'minutes')
                  }
                >
                  <option value="seconds">Seconds</option>
                  <option value="minutes">Minutes</option>
                </select>
              </div>
            </div>

            <div className="stat-meta" style={{ marginTop: 6 }}>
              Target: <strong>{targetDuration}s</strong> · Estimated narration:{' '}
              <strong>~{estimatedWords} words</strong> at {wpmRate} WPM
            </div>

            {compatibilityWarning && (
              <div
                className="stat-meta"
                style={{ color: 'var(--warning)', marginTop: 6 }}
                role="note"
              >
                {compatibilityWarning}
              </div>
            )}
          </div>

          <div className="form-grid">
            <div className="form-field">
              <label className="form-label" htmlFor="sw-profile">
                Creator Profile
              </label>
              <select
                id="sw-profile"
                className="select"
                value={profileId}
                onChange={(e) => handleSelectProfile(e.target.value)}
              >
                <option value="">Generic / None</option>
                {profiles.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.channel_name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="sw-language">
                Language
              </label>
              <input
                id="sw-language"
                className="input"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="sw-style">
                Storytelling Style
              </label>
              <select
                id="sw-style"
                className="select"
                value={style}
                onChange={(e) => setStyle(e.target.value)}
              >
                <option value="Documentary">Documentary</option>
                <option value="Mystery">Mystery</option>
                <option value="Investigative">Investigative</option>
                <option value="Educational">Educational</option>
                <option value="Storytelling">Storytelling</option>
                <option value="Suspense">Suspense</option>
                <option value="Conversational">Conversational</option>
              </select>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="sw-detail">
                Detail Level
              </label>
              <select
                id="sw-detail"
                className="select"
                value={detailLevel}
                onChange={(e) => setDetailLevel(e.target.value as DetailLevelType)}
              >
                <option value="concise">Concise</option>
                <option value="balanced">Balanced</option>
                <option value="detailed">Detailed</option>
              </select>
            </div>
          </div>

          <div className="form-grid">
            <div className="form-field">
              <label className="form-label" htmlFor="sw-tone">
                Tone
              </label>
              <input
                id="sw-tone"
                className="input"
                value={tone}
                onChange={(e) => setTone(e.target.value)}
              />
            </div>
            <div className="form-field">
              <label className="form-label" htmlFor="sw-audience">
                Target Audience
              </label>
              <input
                id="sw-audience"
                className="input"
                value={audience}
                onChange={(e) => setAudience(e.target.value)}
              />
            </div>
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="sw-structure">
              Custom Structure Sections (one per line)
            </label>
            <textarea
              id="sw-structure"
              className="textarea"
              rows={4}
              value={structureText}
              onChange={(e) => setStructureText(e.target.value)}
            />
          </div>

          <div className="actions-row" style={{ justifyContent: 'space-between', marginTop: 12 }}>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={analyzing}
              onClick={() => void handleAnalyzeTopic()}
            >
              {analyzing ? 'Analyzing...' : 'Analyze Topic'}
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={generating || !activeProvider}
            >
              {generating ? 'Generating Script...' : 'Generate Script'}
            </button>
          </div>
        </form>

        <div>
          <div className="card" style={{ marginBottom: 16 }}>
            <div className="card-header">
              <h2 className="card-title">Automated Research ({selectedSources.length} selected)</h2>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={researching || !autoResearchEnabled}
                onClick={() => void handleRunAutoResearch()}
              >
                {researching ? 'Researching...' : 'Start Research'}
              </button>
            </div>

            <div className="form-grid" style={{ marginBottom: 10 }}>
              <label className="checkbox-row" style={{ padding: '4px 0' }}>
                <input
                  type="checkbox"
                  checked={autoResearchEnabled}
                  onChange={(e) => setAutoResearchEnabled(e.target.checked)}
                />
                <span>
                  <strong>Automatic Research</strong>
                  <div className="stat-meta">Auto-collect credible sources on topic analysis.</div>
                </span>
              </label>

              <div className="form-field" style={{ marginBottom: 0 }}>
                <label className="form-label" htmlFor="sw-research-mode">
                  Research Mode
                </label>
                <select
                  id="sw-research-mode"
                  className="select"
                  value={researchMode}
                  onChange={(e) => setResearchMode(e.target.value as ResearchModeType)}
                >
                  <option value="quick">Quick Research (3–5 sources)</option>
                  <option value="standard">Standard Research (5–10 sources)</option>
                  <option value="deep">Deep Research (15–20 sources)</option>
                </select>
              </div>
            </div>

            {autoProviders.length > 0 && (
              <div className="workflow-chips" style={{ marginBottom: 10 }}>
                {autoProviders.map((p) => (
                  <span key={p.id} className="workflow-chip" title={p.reason}>
                    <span
                      className={`badge ${p.available ? 'badge-ok' : 'badge-neutral'}`}
                      style={{ marginRight: 5 }}
                    >
                      {p.available ? 'Ready' : 'Off'}
                    </span>
                    {p.name}
                  </span>
                ))}
              </div>
            )}

            {researching && (
              <div className="alert-banner alert-success" role="status">
                Collecting sources across Wikipedia, OpenAlex, Crossref, and configured web grounding...
              </div>
            )}

            {researchCached && sources.length > 0 && (
              <div className="stat-meta" style={{ marginBottom: 8 }}>
                Loaded from SQLite research cache.
              </div>
            )}

            {sources.length === 0 ? (
              <p className="stat-meta">
                No research sources selected yet. Click <strong>Start Research</strong> or{' '}
                <strong>Analyze Topic</strong> to collect sources automatically, or add a manual source below.
              </p>
            ) : (
              sources.map((src, idx) => (
                <div
                  key={idx}
                  style={{
                    padding: '10px 0',
                    borderBottom: '1px solid var(--border-subtle)',
                  }}
                >
                  <div className="actions-row" style={{ justifyContent: 'space-between' }}>
                    <label className="checkbox-row" style={{ padding: 0 }}>
                      <input
                        type="checkbox"
                        checked={src.selected}
                        onChange={(e) =>
                          setSources((prev) =>
                            prev.map((item, i) =>
                              i === idx ? { ...item, selected: e.target.checked } : item
                            )
                          )
                        }
                      />
                      <span>
                        <strong>{String(src.title ?? src.name ?? 'Source')}</strong>
                      </span>
                    </label>
                    {Boolean(src.url) && (
                      <a
                        href={String(src.url)}
                        target="_blank"
                        rel="noreferrer"
                        className="btn btn-secondary btn-sm"
                      >
                        Open Source
                      </a>
                    )}
                  </div>
                  <div className="stat-meta" style={{ marginTop: 4 }}>
                    <span className="badge badge-neutral" style={{ marginRight: 6 }}>
                      {String(src.source_type ?? 'secondary')}
                    </span>
                    {Boolean(src.author_or_org) && `${String(src.author_or_org)} · `}
                    {Boolean(src.published_at) && `${String(src.published_at)} · `}
                    {Boolean(src.quality_note) && String(src.quality_note)}
                  </div>
                  {Boolean(src.excerpt) && (
                    <div className="stat-meta" style={{ marginTop: 4, color: 'var(--text-secondary)' }}>
                      "{String(src.excerpt)}"
                    </div>
                  )}
                </div>
              ))
            )}

            {researchConflicts.length > 0 && (
              <div style={{ marginTop: 10 }}>
                <div className="stat-label" style={{ color: 'var(--warning)' }}>
                  Conflicting Information / Uncertainty ({researchConflicts.length})
                </div>
                {researchConflicts.map((c, i) => (
                  <div key={i} className="stat-meta" style={{ color: 'var(--warning)' }}>
                    • {c.description}
                  </div>
                ))}
              </div>
            )}

            {researchGaps.length > 0 && (
              <div style={{ marginTop: 10 }}>
                <div className="stat-label">Knowledge Gaps</div>
                {researchGaps.map((g, i) => (
                  <div key={i} className="stat-meta">
                    • {g}
                  </div>
                ))}
              </div>
            )}

            {selectedSources.length === 0 && (
              <div className="stat-meta" style={{ color: 'var(--warning)', marginTop: 10 }}>
                Warning: Generating without selected research sources may produce unverified claims.
              </div>
            )}

            <div className="form-grid" style={{ marginTop: 10 }}>
              <input
                className="input"
                placeholder="Manual source title"
                value={manualSourceName}
                onChange={(e) => setManualSourceName(e.target.value)}
              />
              <input
                className="input"
                placeholder="https://..."
                value={manualSourceUrl}
                onChange={(e) => setManualSourceUrl(e.target.value)}
              />
            </div>
            <div className="form-field" style={{ marginTop: 8 }}>
              <input
                className="input"
                placeholder="Relevant excerpt or fact from this source (optional)"
                value={manualSourceExcerpt}
                onChange={(e) => setManualSourceExcerpt(e.target.value)}
              />
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={addManualSource}>
              + Add Research Source
            </button>
          </div>

          {analysis && (
            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Topic Analysis</h2>
              </div>
              <div className="stat-label">Sourced Facts ({analysis.sourced_facts.length})</div>
              {analysis.sourced_facts.length === 0 ? (
                <p className="stat-meta">No excerpts found in selected sources.</p>
              ) : (
                analysis.sourced_facts.map((f, i) => (
                  <div key={i} className="stat-meta" style={{ marginBottom: 6 }}>
                    • {f.statement} <em>({f.source_name})</em>
                  </div>
                ))
              )}

              <div className="stat-label" style={{ marginTop: 10 }}>
                AI / Analytical Interpretations
              </div>
              {analysis.ai_interpretations.map((note, i) => (
                <div key={i} className="stat-meta">
                  • {note}
                </div>
              ))}

              {analysis.knowledge_gaps.length > 0 && (
                <>
                  <div className="stat-label" style={{ marginTop: 10 }}>
                    Knowledge Gaps
                  </div>
                  {analysis.knowledge_gaps.map((g, i) => (
                    <div key={i} className="stat-meta" style={{ color: 'var(--warning)' }}>
                      • {g}
                    </div>
                  ))}
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
