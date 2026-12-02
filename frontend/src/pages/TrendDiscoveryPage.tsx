import { useState, type FormEvent } from 'react';
import { api } from '../services/api';
import type {
  CreatorProfile,
  OpportunityResponse,
  ProjectInput,
  ProviderStatus,
  ResearchPlatformType,
  TimeRangeType,
  TrendItem,
} from '../types';

interface TrendDiscoveryPageProps {
  profiles: CreatorProfile[];
  providers: ProviderStatus[];
  onSaveIdea: (trend: TrendItem, niche: string, profileId: number | null) => Promise<void>;
  onAddToProject: (prefill: Partial<ProjectInput>) => void;
  onGenerateScript: (trend: TrendItem) => void;
}

function mapPlatformToProject(platform: string): ProjectInput['platform'] {
  if (platform === 'instagram') return 'instagram_reels';
  if (platform === 'tiktok') return 'tiktok';
  return 'youtube_shorts';
}

export function TrendDiscoveryPage({
  profiles,
  providers,
  onSaveIdea,
  onAddToProject,
  onGenerateScript,
}: TrendDiscoveryPageProps) {
  const [keyword, setKeyword] = useState('');
  const [profileId, setProfileId] = useState<string>('');
  const [niche, setNiche] = useState('');
  const [platform, setPlatform] = useState<ResearchPlatformType>('all');
  const [region, setRegion] = useState('US');
  const [language, setLanguage] = useState('en');
  const [timeRange, setTimeRange] = useState<TimeRangeType>('7d');

  const [searching, setSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [trends, setTrends] = useState<TrendItem[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [cached, setCached] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [detailTrend, setDetailTrend] = useState<TrendItem | null>(null);
  const [opportunities, setOpportunities] = useState<OpportunityResponse | null>(null);
  const [loadingAngles, setLoadingAngles] = useState(false);

  const handleProfileChange = (selected: string) => {
    setProfileId(selected);
    const prof = profiles.find((p) => String(p.id) === selected);
    if (prof) {
      if (!niche.trim()) setNiche(prof.niche);
      setLanguage(prof.default_language);
    }
  };

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    if (!keyword.trim() && !niche.trim()) {
      setError('Enter a keyword/topic or a niche to discover trends.');
      return;
    }

    setSearching(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.searchTrends({
        keyword: keyword.trim(),
        niche: niche.trim(),
        platform,
        region: region.trim() || 'US',
        language: language.trim() || 'en',
        time_range: timeRange,
        profile_id: profileId ? Number(profileId) : null,
      });
      setTrends(res.trends);
      setWarnings(res.warnings);
      setCached(res.cached);
      setHasSearched(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to run trend search');
    } finally {
      setSearching(false);
    }
  };

  const handleViewResearch = async (trend: TrendItem) => {
    setDetailTrend(trend);
    setOpportunities(null);
    setLoadingAngles(true);
    try {
      const opp = await api.getOpportunities({
        topic: trend.title,
        niche: niche.trim(),
        keywords: trend.keywords,
      });
      setOpportunities(opp);
    } catch {
      setOpportunities(null);
    } finally {
      setLoadingAngles(false);
    }
  };

  const handleSave = async (trend: TrendItem) => {
    setNotice(null);
    await onSaveIdea(trend, niche.trim(), profileId ? Number(profileId) : null);
    setNotice(`Saved "${trend.title}" to Saved Ideas.`);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Trend Discovery</h1>
          <p className="page-subtitle">
            Research real content opportunities across configured public sources without fabricated metrics.
          </p>
        </div>
      </div>

      {/* Provider Status Strip */}
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="stat-label">Research Providers</div>
        <div className="workflow-chips">
          {providers.map((p) => (
            <div key={p.id} className="workflow-chip" title={`${p.reason} ${p.limitations}`}>
              <span
                className={`badge ${p.available ? 'badge-ok' : 'badge-neutral'}`}
                style={{ marginRight: 6 }}
              >
                {p.available ? 'Active' : 'Inactive'}
              </span>
              <strong>{p.name}</strong> — <span className="stat-meta">{p.reason}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Search Form */}
      <form className="card" style={{ marginBottom: 20 }} onSubmit={handleSearch}>
        <div className="form-grid">
          <div className="form-field">
            <label className="form-label" htmlFor="td-keyword">
              Keyword or Topic
            </label>
            <input
              id="td-keyword"
              className="input"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              placeholder="e.g., James Webb telescope, deep sea"
            />
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="td-profile">
              Creator Profile
            </label>
            <select
              id="td-profile"
              className="select"
              value={profileId}
              onChange={(e) => handleProfileChange(e.target.value)}
            >
              <option value="">Any / Custom</option>
              {profiles.map((p) => (
                <option key={p.id} value={String(p.id)}>
                  {p.channel_name} {p.is_example ? '(Example)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="td-niche">
              Niche
            </label>
            <input
              id="td-niche"
              className="input"
              value={niche}
              onChange={(e) => setNiche(e.target.value)}
              placeholder="e.g., Science, History, Tech"
            />
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="td-platform">
              Platform
            </label>
            <select
              id="td-platform"
              className="select"
              value={platform}
              onChange={(e) => setPlatform(e.target.value as ResearchPlatformType)}
            >
              <option value="all">All Platforms</option>
              <option value="youtube">YouTube</option>
              <option value="instagram">Instagram</option>
              <option value="tiktok">TikTok</option>
            </select>
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="td-region">
              Country / Region
            </label>
            <input
              id="td-region"
              className="input"
              value={region}
              onChange={(e) => setRegion(e.target.value)}
              placeholder="US"
              maxLength={8}
            />
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="td-language">
              Language
            </label>
            <input
              id="td-language"
              className="input"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              placeholder="en"
              maxLength={12}
            />
          </div>

          <div className="form-field">
            <label className="form-label" htmlFor="td-timerange">
              Time Range
            </label>
            <select
              id="td-timerange"
              className="select"
              value={timeRange}
              onChange={(e) => setTimeRange(e.target.value as TimeRangeType)}
            >
              <option value="24h">24 hours</option>
              <option value="7d">7 days</option>
              <option value="30d">30 days</option>
              <option value="90d">90 days</option>
            </select>
          </div>
        </div>

        <div className="actions-row" style={{ justifyContent: 'space-between', marginTop: 8 }}>
          <span className="stat-meta">
            {cached ? 'Served from SQLite cache.' : 'Live query against active providers.'}
          </span>
          <button type="submit" className="btn btn-primary" disabled={searching}>
            {searching ? 'Researching...' : 'Discover Trends'}
          </button>
        </div>
      </form>

      {error && <div className="alert-banner alert-error">{error}</div>}
      {notice && <div className="alert-banner alert-success">{notice}</div>}
      {warnings.map((w, idx) => (
        <div key={idx} className="alert-banner alert-error">
          {w}
        </div>
      ))}

      {/* Results */}
      {hasSearched && trends.length === 0 && !searching && (
        <div className="card">
          <p className="page-subtitle">
            No trends matched your filters. Try broadening your keyword, niche, or time range.
          </p>
        </div>
      )}

      <div className="grid-2">
        {trends.map((trend) => (
          <div key={trend.trend_id} className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">{trend.title}</h3>
                <div className="stat-meta">
                  {trend.platform.toUpperCase()} · {trend.providers.join(', ')} ·{' '}
                  {trend.published_at
                    ? new Date(trend.published_at).toLocaleDateString()
                    : `Observed ${new Date(trend.observed_at).toLocaleDateString()}`}
                </div>
              </div>
              <span
                className={`badge ${
                  trend.trend_score !== null ? 'badge-accent' : 'badge-neutral'
                }`}
              >
                {trend.trend_score !== null
                  ? `Score: ${trend.trend_score}/100`
                  : trend.score_status}
              </span>
            </div>

            <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', marginTop: 0 }}>
              {trend.summary}
            </p>

            <div className="stat-meta" style={{ marginBottom: 8 }}>
              <strong>Why interesting:</strong> {trend.why_interesting} ·{' '}
              <strong>Confidence:</strong> {trend.data_confidence}
            </div>

            {trend.keywords.length > 0 && (
              <div className="workflow-chips" style={{ marginBottom: 10 }}>
                {trend.keywords.slice(0, 6).map((kw) => (
                  <span key={kw} className="workflow-chip">
                    #{kw}
                  </span>
                ))}
              </div>
            )}

            <div className="stat-meta" style={{ marginBottom: 10 }}>
              <strong>Observed metrics:</strong>{' '}
              {Object.keys(trend.observed_metrics).length > 0
                ? Object.entries(trend.observed_metrics)
                    .map(([k, v]) => `${k}: ${String(v)}`)
                    .join(' · ')
                : 'None'}{' '}
              {trend.unavailable_metrics.length > 0 && (
                <span>
                  | <strong>Unavailable:</strong> {trend.unavailable_metrics.join(', ')}
                </span>
              )}
            </div>

            <div className="stat-meta" style={{ marginBottom: 12 }}>
              <strong>Sources:</strong>{' '}
              {trend.sources.map((s, i) => (
                <span key={s.url + i}>
                  {i > 0 && ' · '}
                  <a
                    href={s.url}
                    target="_blank"
                    rel="noreferrer"
                    style={{ color: 'var(--accent)' }}
                  >
                    {s.name}
                  </a>
                </span>
              ))}
            </div>

            <div className="actions-row" style={{ flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => void handleViewResearch(trend)}
              >
                View Research
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => void handleSave(trend)}
              >
                Save Idea
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() =>
                  onAddToProject({
                    name: trend.title.slice(0, 140),
                    description: `${trend.summary}\n\nWhy interesting: ${trend.why_interesting}`,
                    niche: niche.trim(),
                    platform: mapPlatformToProject(trend.platform),
                    language: language.trim() || 'en',
                    profile_id: profileId ? Number(profileId) : null,
                  })
                }
              >
                Add to Project
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => onGenerateScript(trend)}
              >
                Generate Script
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Research Detail & Opportunity Angles Modal */}
      {detailTrend && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Research Details">
          <div className="modal-panel" style={{ maxWidth: 720 }}>
            <div className="card-header">
              <h2 className="card-title">{detailTrend.title}</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setDetailTrend(null)}
              >
                Close
              </button>
            </div>

            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
              {detailTrend.summary}
            </p>

            <div className="card" style={{ marginBottom: 14 }}>
              <div className="stat-label">Transparent Score Breakdown</div>
              <div className="stat-value" style={{ marginBottom: 6 }}>
                {detailTrend.trend_score !== null
                  ? `${detailTrend.trend_score} / 100`
                  : detailTrend.score_status}
              </div>
              {detailTrend.score_factors.length === 0 ? (
                <div className="stat-meta">
                  Insufficient independent signals to compute a score without inventing metrics.
                </div>
              ) : (
                detailTrend.score_factors.map((f) => (
                  <div key={f.name} className="stat-meta">
                    <strong>{f.name}</strong> ({f.points}/{f.max_points}): {f.detail}
                  </div>
                ))
              )}
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Topic Opportunity Angles</h3>
                {opportunities && (
                  <span className="badge badge-neutral">{opportunities.generation_mode}</span>
                )}
              </div>

              {loadingAngles ? (
                <p className="stat-meta">Analyzing topic angles...</p>
              ) : opportunities ? (
                opportunities.angles.map((angle) => (
                  <div
                    key={angle.angle_type}
                    style={{ padding: '10px 0', borderBottom: '1px solid var(--border-subtle)' }}
                  >
                    <div style={{ fontWeight: 600, fontSize: '0.88rem', color: 'var(--accent)' }}>
                      {angle.angle_type}
                    </div>
                    <div style={{ fontWeight: 600, fontSize: '0.92rem' }}>{angle.headline}</div>
                    <div className="stat-meta">Hook: {angle.hook_idea}</div>
                    <div className="stat-meta">{angle.notes}</div>
                  </div>
                ))
              ) : (
                <p className="stat-meta">Unable to load opportunity angles.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
