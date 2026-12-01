import type {
  AppSettings,
  CreatorProfile,
  CreatorProfileInput,
  HealthStatus,
  Project,
  ProjectInput,
} from '../types';

const API_BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers ?? {}),
    },
    ...options,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (body?.detail) {
        message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<HealthStatus>('/health'),

  listProjects: () => request<Project[]>('/projects'),
  createProject: (data: ProjectInput) =>
    request<Project>('/projects', { method: 'POST', body: JSON.stringify(data) }),
  updateProject: (id: number, data: Partial<ProjectInput>) =>
    request<Project>(`/projects/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteProject: (id: number) =>
    request<void>(`/projects/${id}`, { method: 'DELETE' }),

  listProfiles: () => request<CreatorProfile[]>('/profiles'),
  createProfile: (data: CreatorProfileInput) =>
    request<CreatorProfile>('/profiles', { method: 'POST', body: JSON.stringify(data) }),
  updateProfile: (id: number, data: Partial<CreatorProfileInput>) =>
    request<CreatorProfile>(`/profiles/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteProfile: (id: number) =>
    request<void>(`/profiles/${id}`, { method: 'DELETE' }),

  getSettings: () => request<AppSettings>('/settings'),
  updateSettings: (data: Partial<Omit<AppSettings, 'id' | 'updated_at'>>) =>
    request<AppSettings>('/settings', { method: 'PUT', body: JSON.stringify(data) }),
};
