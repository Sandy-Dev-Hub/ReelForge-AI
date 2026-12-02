import { useState } from 'react';
import { scriptApi } from '../services/api';
import type { AIProviderView } from '../types';

interface AIProvidersPageProps {
  providers: AIProviderView[];
  onRefresh: (updated: AIProviderView[]) => void;
}

const TIER_LABELS: Record<string, string> = {
  free_tier: 'Free Tier Eligible',
  local_optional: 'Optional Local (8 GB RAM Note)',
  paid: 'Optional Paid API',
};

export function AIProvidersPage({ providers, onRefresh }: AIProvidersPageProps) {
  const [apiKeys, setApiKeys] = useState<Record<string, string>>({});
  const [models, setModels] = useState<Record<string, string>>({});
  const [fallbackModels, setFallbackModels] = useState<Record<string, string>>({});
  const [allowFallbackMap, setAllowFallbackMap] = useState<Record<string, boolean>>({});
  const [baseUrls, setBaseUrls] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [refreshingModels, setRefreshingModels] = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const storageNote = providers[0]?.storage_note ?? '';

  const handleRefreshModels = async () => {
    setRefreshingModels(true);
    setError(null);
    try {
      const updated = await scriptApi.listAIProviders(true);
      onRefresh(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refresh models');
    } finally {
      setRefreshingModels(false);
    }
  };

  const handleSave = async (provider: AIProviderView, makeActive: boolean) => {
    setBusyId(provider.id);
    setError(null);
    setTestResult(null);
    try {
      const updated = await scriptApi.updateAIProvider(provider.id, {
        is_active: makeActive,
        enabled: true,
        selected_model: models[provider.id] ?? provider.selected_model,
        fallback_model: fallbackModels[provider.id] ?? provider.fallback_model ?? '',
        allow_fallback: allowFallbackMap[provider.id] ?? provider.allow_fallback ?? false,
        base_url: baseUrls[provider.id] ?? provider.base_url,
        ...(apiKeys[provider.id]?.trim() ? { api_key: apiKeys[provider.id].trim() } : {}),
      });
      setApiKeys((prev) => ({ ...prev, [provider.id]: '' }));
      onRefresh(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update provider');
    } finally {
      setBusyId(null);
    }
  };

  const handleRemoveKey = async (providerId: string) => {
    setBusyId(providerId);
    setError(null);
    setTestResult(null);
    try {
      const updated = await scriptApi.removeAIProviderKey(providerId);
      onRefresh(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to remove key');
    } finally {
      setBusyId(null);
    }
  };

  const handleTest = async (providerId: string) => {
    setBusyId(providerId);
    setError(null);
    try {
      const res = await scriptApi.testAIProvider(providerId);
      setTestResult({ ok: res.ok, message: `[${res.provider}] ${res.message}` });
    } catch (err) {
      setTestResult({
        ok: false,
        message: err instanceof Error ? err.message : 'Connection test failed',
      });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Provider Manager</h1>
          <p className="page-subtitle">
            Configure free-first or optional paid AI providers. Keys are never stored in SQLite or exposed to the frontend.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          disabled={refreshingModels}
          onClick={() => void handleRefreshModels()}
        >
          {refreshingModels ? 'Refreshing Models...' : 'Refresh Models'}
        </button>
      </div>

      {storageNote && (
        <div className="card" style={{ marginBottom: 16 }}>
          <div className="stat-label">Credential Storage Security</div>
          <div className="stat-meta">{storageNote}</div>
        </div>
      )}

      {error && <div className="alert-banner alert-error">{error}</div>}
      {testResult && (
        <div className={`alert-banner ${testResult.ok ? 'alert-success' : 'alert-error'}`}>
          {testResult.message}
        </div>
      )}

      <div className="grid-2">
        {providers.map((p) => (
          <div key={p.id} className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">{p.name}</h2>
                <div className="stat-meta">{TIER_LABELS[p.tier] ?? p.tier}</div>
              </div>
              <div className="actions-row">
                {p.is_active && <span className="badge badge-accent">Active</span>}
                <span className={`badge ${p.available ? 'badge-ok' : 'badge-neutral'}`}>
                  {p.available ? 'Ready' : 'Not Configured'}
                </span>
              </div>
            </div>

            <p className="stat-meta" style={{ marginBottom: 12 }}>
              {p.reason} {p.limitations}
            </p>

            <div className="form-field">
              <label className="form-label" htmlFor={`model-${p.id}`}>
                Model
              </label>
              <select
                id={`model-${p.id}`}
                className="select"
                value={models[p.id] ?? p.selected_model}
                onChange={(e) => setModels({ ...models, [p.id]: e.target.value })}
              >
                {p.available_models.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>

            {p.id === 'gemini' && (
              <>
                <div className="form-field">
                  <label className="form-label" htmlFor="fallback-gemini">
                    Optional Fallback Model (User-Approved)
                  </label>
                  <select
                    id="fallback-gemini"
                    className="select"
                    value={fallbackModels[p.id] ?? p.fallback_model ?? ''}
                    onChange={(e) =>
                      setFallbackModels({ ...fallbackModels, [p.id]: e.target.value })
                    }
                  >
                    <option value="">None (No automatic fallback)</option>
                    {p.available_models.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </div>

                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={allowFallbackMap[p.id] ?? p.allow_fallback ?? false}
                    onChange={(e) =>
                      setAllowFallbackMap({ ...allowFallbackMap, [p.id]: e.target.checked })
                    }
                  />
                  <span>
                    <strong>Allow fallback on temporary 503 overload</strong>
                    <div className="stat-meta">
                      Only uses the model you approve above; never auto-switches to paid providers.
                    </div>
                  </span>
                </label>
              </>
            )}

            {(p.id === 'ollama' || p.id === 'openai_compatible') && (
              <div className="form-field">
                <label className="form-label" htmlFor={`url-${p.id}`}>
                  Base URL
                </label>
                <input
                  id={`url-${p.id}`}
                  className="input"
                  value={baseUrls[p.id] ?? p.base_url}
                  onChange={(e) => setBaseUrls({ ...baseUrls, [p.id]: e.target.value })}
                />
              </div>
            )}

            {p.requires_api_key && (
              <div className="form-field">
                <label className="form-label" htmlFor={`key-${p.id}`}>
                  API Key {p.has_api_key ? '(Stored securely — enter new key to replace)' : ''}
                </label>
                <input
                  id={`key-${p.id}`}
                  type="password"
                  className="input"
                  value={apiKeys[p.id] ?? ''}
                  onChange={(e) => setApiKeys({ ...apiKeys, [p.id]: e.target.value })}
                  placeholder={p.has_api_key ? '••••••••••••' : 'Paste API key...'}
                  autoComplete="off"
                />
              </div>
            )}

            <div className="actions-row" style={{ flexWrap: 'wrap', marginTop: 12 }}>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={busyId === p.id}
                onClick={() => void handleSave(p, true)}
              >
                {p.is_active ? 'Save & Keep Active' : 'Save & Set Active'}
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={busyId === p.id}
                onClick={() => void handleTest(p.id)}
              >
                Test Connection
              </button>
              {p.requires_api_key && p.has_api_key && (
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  disabled={busyId === p.id}
                  onClick={() => void handleRemoveKey(p.id)}
                >
                  Remove Key
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
