import type { ReactNode } from "react";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../api/client";
import {
  clearSession,
  getSession,
  registerUnauthorizedHandler,
  setSession,
} from "./session";
import type { User } from "../api/types";

const AuthContext = createContext<AuthContextValue | null>(null);

export interface AuthContextValue {
  user: User | null;
  isReady: boolean;
  sessionExpired: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: { name: string; email: string; password: string }) => Promise<void>;
  logout: () => void;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth deve ser usado dentro de AuthProvider");
  }
  return ctx;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isReady, setIsReady] = useState(false);
  const [sessionExpired, setSessionExpired] = useState(false);

  useEffect(() => {
    const session = getSession();
    if (session) {
      setUser(session.user);
    }
    setIsReady(true);
  }, []);

  useEffect(() => {
    return registerUnauthorizedHandler(() => {
      setSessionExpired(true);
      setUser(null);
    });
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const response = await api.login({ email, password });
    setSession(response);
    setUser(response.user);
    setSessionExpired(false);
  }, []);

  const register = useCallback(async (data: { name: string; email: string; password: string }) => {
    const response = await api.register(data);
    setSession(response);
    setUser(response.user);
    setSessionExpired(false);
  }, []);

  const logout = useCallback(() => {
    clearSession();
    setUser(null);
    setSessionExpired(false);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, isReady, sessionExpired, login, register, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}
