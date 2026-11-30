import { beforeEach, describe, expect, it } from "vitest";
import type { AuthOut } from "../api/types";

/** sessionStorage mínimo: o teste roda em node, sem navegador. */
class FakeStorage {
  private data = new Map<string, string>();

  getItem(key: string): string | null {
    return this.data.get(key) ?? null;
  }

  setItem(key: string, value: string): void {
    this.data.set(key, value);
  }

  removeItem(key: string): void {
    this.data.delete(key);
  }

  clear(): void {
    this.data.clear();
  }
}

const storage = new FakeStorage();
Object.defineProperty(globalThis, "sessionStorage", {
  value: storage,
  configurable: true,
  writable: true,
});

const { clearSession, getSession, getToken, setSession } = await import("./session");

const auth: AuthOut = {
  access_token: "token-123",
  token_type: "bearer",
  expires_in: 3600,
  user: {
    id: "u1",
    name: "Ana",
    email: "ana@example.com",
    created_at: "2026-01-01T00:00:00Z",
    is_admin: true,
  },
};

describe("sessão", () => {
  beforeEach(() => {
    storage.clear();
    clearSession();
  });

  it("guarda só o token e o prazo: a conta fica no servidor", () => {
    setSession(auth);

    const raw = storage.getItem("cartucho:session") ?? "";
    expect(raw).toContain("token-123");
    expect(raw).not.toContain("ana@example.com");
    expect(raw).not.toContain("is_admin");
  });

  it("devolve o token da sessão", () => {
    setSession(auth);

    expect(getToken()).toBe("token-123");
    expect(getSession()?.expiresAt).toBeGreaterThan(Date.now());
  });

  it("apaga a sessão", () => {
    setSession(auth);
    clearSession();

    expect(getToken()).toBeNull();
    expect(getSession()).toBeNull();
  });

  it("ignora sessão vencida", () => {
    storage.setItem(
      "cartucho:session",
      JSON.stringify({ token: "velho", expiresAt: Date.now() - 1000 })
    );
    clearSession();

    expect(getToken()).toBeNull();
  });
});
