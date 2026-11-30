import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearCheckoutKey, ensureCheckoutKey } from "./idempotency";

function createStorage() {
  const data = new Map<string, string>();
  return {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => {
      data.set(key, value);
    },
    removeItem: (key: string) => {
      data.delete(key);
    },
    clear: () => data.clear(),
    key: (index: number) => Array.from(data.keys())[index] ?? null,
    get length() {
      return data.size;
    },
    dump: () => JSON.stringify(Object.fromEntries(data.entries())),
  };
}

let storage: ReturnType<typeof createStorage>;

beforeEach(() => {
  storage = createStorage();
  vi.stubGlobal("sessionStorage", storage as unknown as Storage);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ensureCheckoutKey", () => {
  it("reaproveita a mesma chave quando os dados não mudam", () => {
    const first = ensureCheckoutKey("jogo|nome|e-mail|pix");
    const second = ensureCheckoutKey("jogo|nome|e-mail|pix");
    expect(second).toBe(first);
  });

  it("gera uma chave nova quando o jogo ou os dados mudam", () => {
    const first = ensureCheckoutKey("jogo-a|nome|e-mail|pix");
    const second = ensureCheckoutKey("jogo-b|nome|e-mail|pix");
    expect(second).not.toBe(first);
  });

  it("gera uma chave nova quando pedido para recomeçar", () => {
    const first = ensureCheckoutKey("jogo|nome|e-mail|pix");
    const second = ensureCheckoutKey("jogo|nome|e-mail|pix", true);
    expect(second).not.toBe(first);
  });

  it("não guarda os dados do formulário em texto puro", () => {
    ensureCheckoutKey("hades|Maria Silva|maria@exemplo.com|pix");
    const dump = storage.dump();
    expect(dump).not.toContain("Maria Silva");
    expect(dump).not.toContain("maria@exemplo.com");
  });
});

describe("clearCheckoutKey", () => {
  it("apaga a chave guardada", () => {
    ensureCheckoutKey("jogo|nome|e-mail|pix");
    clearCheckoutKey();
    expect(storage.length).toBe(0);
  });
});
