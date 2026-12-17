import type {
  ChatHistory,
  ChatThread,
  InsuranceCategory,
  LoginResponse,
  PlanInterrupt,
  Product,
  UserSummary,
} from './types';
import { readToken } from './auth';

export const API_BASE = '/api/v1';

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

/** 已登录时返回 Authorization 头；未登录返回空对象（由后端返回 401） */
function authHeaders(): Record<string, string> {
  const token = readToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new ApiError(error?.message ?? '请求失败，请稍后重试', response.status);
  }
  return response.json() as Promise<T>;
}

async function authorizedBusinessRequest<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders(),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new ApiError(error?.message ?? '请求失败，请稍后重试', response.status);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

async function agentRequest<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders(),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new ApiError(error?.detail ?? error?.message ?? '请求失败，请稍后重试', response.status);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

interface ProductPayload {
  id: number;
  name: string;
  clause_name: string;
  category: number | string;
  insurer: string;
  image_url: string | null;
  description: string | null;
  min_premium: number | string | null;
  max_premium: number | string | null;
  target_group: string | null;
  highlights: string[] | null;
  status: number;
}

function toAmount(value: number | string | null | undefined): number | null {
  if (value === null || value === undefined || value === '') return null;
  const amount = typeof value === 'number' ? value : Number(value);
  return Number.isFinite(amount) ? amount : null;
}

/** 后端 Decimal 字段在 JSON 中为字符串、部分字段可为 null，统一转换成前端使用的形态 */
function normalizeProduct(payload: ProductPayload): Product {
  return {
    id: payload.id,
    name: payload.name,
    clause_name: payload.clause_name,
    category: Number(payload.category) as InsuranceCategory,
    insurer: payload.insurer,
    image_url: payload.image_url,
    description: payload.description,
    min_premium: toAmount(payload.min_premium),
    max_premium: toAmount(payload.max_premium),
    target_group: payload.target_group,
    highlights: payload.highlights ?? [],
    status: payload.status,
  };
}

interface UserPayload {
  id: number;
  username: string;
  email: string;
  display_name: string | null;
}

/** 后端返回 snake_case 的 display_name，统一转换成前端 camelCase 的 displayName */
function normalizeUser(payload: UserPayload): UserSummary {
  return {
    id: payload.id,
    username: payload.username,
    email: payload.email,
    displayName: payload.display_name,
  };
}

interface LoginResponsePayload {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserPayload;
}

export async function login(username: string, password: string): Promise<LoginResponse> {
  const result = await request<LoginResponsePayload>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });
  return { ...result, user: normalizeUser(result.user) };
}

export async function register(payload: {
  username: string;
  email: string;
  password: string;
  display_name?: string;
}): Promise<LoginResponse> {
  const result = await request<LoginResponsePayload>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  return { ...result, user: normalizeUser(result.user) };
}

export async function fetchMe(): Promise<UserSummary> {
  const user = await request<UserPayload>('/auth/me', { headers: authHeaders() });
  return normalizeUser(user);
}

export async function listProducts(
  category: InsuranceCategory | 'all',
  signal?: AbortSignal,
): Promise<Product[]> {
  const params = new URLSearchParams();
  if (category !== 'all') {
    // 后端 category 为 SMALLINT 编码，只接受整数
    params.set('category', String(category));
  }
  const query = params.toString();
  const products = await request<ProductPayload[]>(`/products${query ? `?${query}` : ''}`, { signal });
  return Array.isArray(products) ? products.map(normalizeProduct) : [];
}

export function markPlanItemInsured(planId: string, itemId: string): Promise<unknown> {
  return authorizedBusinessRequest<unknown>(
    `/insurance-plans/${encodeURIComponent(planId)}/items/${encodeURIComponent(itemId)}/insured`,
    { method: 'PATCH' },
  );
}

export function getInsurancePlan(planId: string): Promise<unknown> {
  return authorizedBusinessRequest<unknown>(
    `/insurance-plans/${encodeURIComponent(planId)}`,
  );
}

export function listChatThreads(): Promise<ChatThread[]> {
  return agentRequest<ChatThread[]>('/chat-threads');
}

export function createChatThread(title = '保险咨询'): Promise<ChatThread> {
  return agentRequest<ChatThread>('/chat-threads', {
    method: 'POST',
    body: JSON.stringify({ title }),
  });
}

export function getChatHistory(threadId: string): Promise<ChatHistory> {
  return agentRequest<ChatHistory>(`/chat-threads/${threadId}/messages`);
}

export function renameChatThread(threadId: string, title: string): Promise<ChatThread> {
  return agentRequest<ChatThread>(`/chat-threads/${threadId}`, {
    method: 'PATCH',
    body: JSON.stringify({ title }),
  });
}

export async function deleteChatThread(threadId: string): Promise<void> {
  await agentRequest<void>(`/chat-threads/${threadId}`, {
    method: 'DELETE',
  });
}

export async function streamChat(
  threadId: string,
  input: { message?: string; decision?: Record<string, unknown> },
  handlers: {
    onMessage: (chunk: string) => void;
    onAdditionalInfo?: (info: unknown) => void;
    onInterrupt?: (interrupt: PlanInterrupt) => void;
  },
): Promise<void> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders(),
    },
    body: JSON.stringify({ thread_id: threadId, ...input }),
  });
  if (!response.ok || !response.body) {
    const error = await response.json().catch(() => null);
    throw new ApiError(error?.detail ?? error?.message ?? '消息发送失败，请稍后重试', response.status);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split(/\r?\n\r?\n/);
      buffer = parts.pop() ?? '';
      parts.forEach((eventText) => handleSseEvent(eventText, handlers));
    }
    if (buffer.trim()) {
      handleSseEvent(buffer, handlers);
    }
  } catch (error) {
    // 解析到 error 事件或调用方主动 abort 时，取消读取以释放后端流连接
    await reader.cancel();
    throw error;
  }
}

function handleSseEvent(
  eventText: string,
  handlers: {
    onMessage: (chunk: string) => void;
    onAdditionalInfo?: (info: unknown) => void;
    onInterrupt?: (interrupt: PlanInterrupt) => void;
  },
) {
  const lines = eventText.split(/\r?\n/);
  const event = lines.find((line) => line.startsWith('event:'))?.slice(6).trim();
  const data = lines
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trimStart())
    .join('\n');
  if (!data) return;
  if (event === 'message') {
    handlers.onMessage(parseSseMessage(data));
    return;
  }
  if (event === 'interrupt') {
    const interrupt = parseInterrupt(data);
    if (interrupt) handlers.onInterrupt?.(interrupt);
    return;
  }
  if (event === 'error') {
    const payload = parseJsonLike(data) as { message?: string } | null;
    throw new ApiError(payload?.message ?? '生成回答失败，请稍后重试', 502);
  }
  if (event === 'additional_info') {
    handlers.onAdditionalInfo?.(parseJsonLike(data) ?? data);
  }
}

function parseSseMessage(data: string): string {
  try {
    const value = JSON.parse(data) as unknown;
    return typeof value === 'string' ? value : JSON.stringify(value);
  } catch {
    return data;
  }
}

function parseInterrupt(data: string): PlanInterrupt | null {
  const parsed = parseJsonLike(data);
  const value = Array.isArray(parsed) ? parsed[0] : parsed;
  if (!value || typeof value !== 'object') return null;
  const candidate = value as Partial<PlanInterrupt>;
  if (!('plan' in candidate) || typeof candidate.confirm_info !== 'string') return null;
  return {
    plan: candidate.plan,
    confirm_info: candidate.confirm_info,
    action: Array.isArray(candidate.action)
      ? candidate.action.filter((item): item is 'approve' | 'reject' =>
          item === 'approve' || item === 'reject',
        )
      : ['approve', 'reject'],
  };
}

function parseJsonLike(data: string): unknown {
  try {
    return JSON.parse(data);
  } catch {
    return null;
  }
}
