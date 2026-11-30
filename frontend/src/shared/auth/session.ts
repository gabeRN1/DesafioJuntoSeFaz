import type { AuthOut, User } from "../api/types";

/**
 * A sessão guarda só o token e o prazo dele. A conta (nome, e-mail, permissão) não fica
 * guardada aqui: quem responde quem é o usuário é o servidor, via GET /auth/me.
 */
interface SessionState {
  token: string;
  expiresAt: number;
  user: User;
}

const STORAGE_KEY = "cartucho:session";

let current: SessionState | null = null;

function read(): SessionState | null {
  if (current) {
    if (current.expiresAt <= Date.now()) {
      current = null;
      sessionStorage.removeItem(STORAGE_KEY);
      return null;
    }
    return current;
  }
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SessionState>;
    if (
      typeof parsed.token !== "string" ||
      typeof parsed.expiresAt !== "number" ||
      parsed.user === undefined
    ) {
      return null;
    }
    if (parsed.expiresAt <= Date.now()) {
      sessionStorage.removeItem(STORAGE_KEY);
      return null;
    }
    current = { token: parsed.token, expiresAt: parsed.expiresAt, user: parsed.user };
    return current;
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  return read()?.token ?? null;
}

export function getSession(): SessionState | null {
  return read();
}

export function setSession(auth: AuthOut) {
  current = {
    token: auth.access_token,
    expiresAt: Date.now() + auth.expires_in * 1000,
    user: auth.user,
  };
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify(current));
}

export function clearSession() {
  current = null;
  sessionStorage.removeItem(STORAGE_KEY);
}

type UnauthorizedHandler = () => void;

const unauthorizedHandlers = new Set<UnauthorizedHandler>();

export function registerUnauthorizedHandler(handler: UnauthorizedHandler): () => void {
  unauthorizedHandlers.add(handler);
  return () => {
    unauthorizedHandlers.delete(handler);
  };
}

export function notifyUnauthorized() {
  clearSession();
  for (const handler of unauthorizedHandlers) {
    try {
      handler();
    } catch {
      /* um handler com erro não pode travar os outros */
    }
  }
}
