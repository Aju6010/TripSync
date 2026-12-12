import { Platform } from 'react-native';

const DEFAULT_BASE =
  Platform.OS === 'android' ? 'http://10.0.2.2:8000' : 'http://127.0.0.1:8000';

export const BFF_BASE_URL = process.env.EXPO_PUBLIC_BFF_URL || DEFAULT_BASE;

export interface AgentTrace {
  agent: string;
  role: string;
  status: string;
  duration_ms: number;
  summary: string;
}

export interface PlaceRecommendationResponse {
  run_id: string;
  mode: string;
  provider: string;
  scoring_provider?: string;
  explanation: string;
  cache_hit: boolean;
  cache_backend: string;
  agent_traces: AgentTrace[];
  recommendations: Array<{
    recommendation_id: string;
    recommendation_type: string;
    name: string;
    destination?: string;
    state?: string;
    match_score?: number | null;
    match_reasons?: string[];
    description?: string;
  }>;
  curated_places: Array<{
    name: string;
    destination: string;
    best_window: string;
    vibe: string;
    match_score: number | null;
    description: string;
  }>;
  day_plan: Array<{
    day: number;
    base_stay: string;
    stops: Array<{
      slot: string;
      place_name: string;
      recommended_window: string;
      match_score: number | null;
    }>;
  }>;
}

class BffClient {
  private token = '';

  setToken(token: string) {
    this.token = token;
  }

  getToken(): string {
    return this.token;
  }

  async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    if (typeof init.body === 'string' && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    if (this.token) {
      headers.set('Authorization', `Bearer ${this.token}`);
    }
    const response = await fetch(`${BFF_BASE_URL}${path}`, { ...init, headers });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(typeof data?.detail === 'string' ? data.detail : `BFF error ${response.status}`);
    }
    return data as T;
  }

  async login(email: string, password: string) {
    const res = await this.request<{ access_token: string; user: { id: number; name: string; role: string } }>(
      '/api/v1/auth/login',
      { method: 'POST', body: JSON.stringify({ email, password }) }
    );
    this.token = res.access_token;
    return res;
  }

  async graphql<T>(query: string, variables: Record<string, unknown> = {}): Promise<T> {
    const res = await this.request<{ data: T; errors?: Array<{ message: string }> }>('/graphql', {
      method: 'POST',
      body: JSON.stringify({ query, variables }),
    });
    if (res.errors?.length) {
      throw new Error(res.errors[0].message);
    }
    return res.data;
  }

  runPlaceAgents(message: string) {
    return this.request<PlaceRecommendationResponse>('/api/v1/ai/agents/place-recommendations', {
      method: 'POST',
      body: JSON.stringify({ message }),
    });
  }

  send<T>(path: string, data: object, method = 'POST') {
    return this.request<T>(path, { method, body: JSON.stringify(data) });
  }
}

export const bffClient = new BffClient();
