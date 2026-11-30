const STORAGE_KEY = "cartucho:checkout:key";

interface StoredKey {
  key: string;
  fingerprint: string;
}

function storage(): Storage | null {
  try {
    return typeof sessionStorage === "undefined" ? null : sessionStorage;
  } catch {
    return null;
  }
}

function fingerprint(value: string): string {
  let hash = 0x811c9dc5;
  for (let i = 0; i < value.length; i++) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash.toString(16);
}

function uuid(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

function read(): StoredKey | null {
  const store = storage();
  if (!store) return null;
  try {
    const raw = store.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredKey>;
    if (typeof parsed.key !== "string" || typeof parsed.fingerprint !== "string") return null;
    return { key: parsed.key, fingerprint: parsed.fingerprint };
  } catch {
    return null;
  }
}

export function ensureCheckoutKey(signature: string, forceNew = false): string {
  const print = fingerprint(signature);
  const stored = read();
  if (!forceNew && stored && stored.fingerprint === print) {
    return stored.key;
  }
  const key = uuid();
  const store = storage();
  if (store) {
    try {
      store.setItem(STORAGE_KEY, JSON.stringify({ key, fingerprint: print }));
    } catch {
      /* storage cheio ou bloqueado: a chave vale só para esta requisição */
    }
  }
  return key;
}

export function clearCheckoutKey(): void {
  const store = storage();
  if (!store) return;
  try {
    store.removeItem(STORAGE_KEY);
  } catch {
    /* nada a fazer */
  }
}
