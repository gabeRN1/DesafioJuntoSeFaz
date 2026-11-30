import { getToken, notifyUnauthorized } from "../auth/session";
import { ApiError } from "./errors";
import type {
  AuthOut,
  ErrorBody,
  PaymentCreate,
  PaymentDetail,
  PaymentList,
  Product,
  User,
} from "./types";

const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

interface RequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  idempotencyKey?: string;
  signal?: AbortSignal;
  /** false = não mandar Authorization mesmo havendo token (login/cadastro). */
  authorized?: boolean;
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  const token = options.authorized === false ? null : getToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (options.idempotencyKey) {
    headers["Idempotency-Key"] = options.idempotencyKey;
  }

  let response: Response;
  try {
    response = await fetch(API_URL + path, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (error) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new ApiError("network_error", 0);
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as ErrorBody | null;
    const code = body?.error?.code ?? "internal_error";
    const fields = body?.error?.fields;
    if (response.status === 401 && token && code === "invalid_token") {
      notifyUnauthorized();
    }
    throw new ApiError(code, response.status, fields);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  getProducts: (signal?: AbortSignal) => request<Product[]>("/products", { signal }),
  getProduct: (id: string, signal?: AbortSignal) =>
    request<Product>(`/products/${encodeURIComponent(id)}`, { signal }),
  register: (data: { name: string; email: string; password: string }) =>
    request<AuthOut>("/auth/register", {
      method: "POST",
      body: data,
      authorized: false,
    }),
  login: (data: { email: string; password: string }) =>
    request<AuthOut>("/auth/login", { method: "POST", body: data, authorized: false }),
  getMe: () => request<User>("/auth/me"),
  createPayment: (data: PaymentCreate, idempotencyKey: string) =>
    request<PaymentDetail>("/payments", {
      method: "POST",
      body: data,
      idempotencyKey,
    }),
  listPayments: (page: number, pageSize: number, signal?: AbortSignal) =>
    request<PaymentList>(`/payments?page=${page}&page_size=${pageSize}`, { signal }),
  getPayment: (id: string, signal?: AbortSignal) =>
    request<PaymentDetail>(`/payments/${encodeURIComponent(id)}`, { signal }),
  listAllPayments: (page: number, pageSize: number, signal?: AbortSignal) =>
    request<PaymentList>(`/admin/payments?page=${page}&page_size=${pageSize}`, { signal }),
  approvePayment: (id: string) =>
    request<PaymentDetail>(`/payments/${encodeURIComponent(id)}/approve`, { method: "POST" }),
  cancelPayment: (id: string) =>
    request<PaymentDetail>(`/payments/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
  refundPayment: (id: string) =>
    request<PaymentDetail>(`/payments/${encodeURIComponent(id)}/refund`, { method: "POST" }),
} satisfies {
  getProducts: (signal?: AbortSignal) => Promise<Product[]>;
  getProduct: (id: string, signal?: AbortSignal) => Promise<Product>;
  register: (data: { name: string; email: string; password: string }) => Promise<AuthOut>;
  login: (data: { email: string; password: string }) => Promise<AuthOut>;
  getMe: () => Promise<User>;
  createPayment: (data: PaymentCreate, key: string) => Promise<PaymentDetail>;
  listPayments: (page: number, pageSize: number, signal?: AbortSignal) => Promise<PaymentList>;
  getPayment: (id: string, signal?: AbortSignal) => Promise<PaymentDetail>;
  listAllPayments: (page: number, pageSize: number, signal?: AbortSignal) => Promise<PaymentList>;
  approvePayment: (id: string) => Promise<PaymentDetail>;
  cancelPayment: (id: string) => Promise<PaymentDetail>;
  refundPayment: (id: string) => Promise<PaymentDetail>;
};

export { API_URL };