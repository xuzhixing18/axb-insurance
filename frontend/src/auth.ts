import type { UserSummary } from './types';

const TOKEN_KEY = 'insurance-mall-token-v1';
const USER_KEY = 'insurance-mall-user-v1';

/** 读取 JWT access token；未登录返回 null */
export function readToken(): string | null {
  return window.localStorage.getItem(TOKEN_KEY);
}

export function saveToken(token: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
}

/** 读取本地缓存的用户信息（用于启动时快速渲染，随后由 /auth/me 校验刷新） */
export function readCachedUser(): UserSummary | null {
  try {
    const value = window.localStorage.getItem(USER_KEY);
    return value ? (JSON.parse(value) as UserSummary) : null;
  } catch {
    window.localStorage.removeItem(USER_KEY);
    return null;
  }
}

export function saveCachedUser(user: UserSummary): void {
  window.localStorage.setItem(USER_KEY, JSON.stringify(user));
}

/** 清除登录状态（token + 用户缓存） */
export function clearSession(): void {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}
