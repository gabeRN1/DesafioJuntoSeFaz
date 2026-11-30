import { describe, expect, it } from "vitest";
import { currency, dateIso } from "./format";

function normalize(value: string): string {
  return value.replace(/\u00a0/g, " ");
}

describe("currency", () => {
  it("converte centavos em reais", () => {
    expect(normalize(currency(5990))).toBe("R$ 59,90");
    expect(normalize(currency(0))).toBe("R$ 0,00");
    expect(normalize(currency(123456))).toBe("R$ 1.234,56");
  });

  it("mantém duas casas", () => {
    expect(normalize(currency(5))).toBe("R$ 0,05");
    expect(normalize(currency(100))).toBe("R$ 1,00");
  });
});

describe("dateIso", () => {
  it("formata a data em pt-BR", () => {
    expect(dateIso("2026-11-29T12:00:00Z")).toContain("2026");
    expect(dateIso("2026-11-29T12:00:00Z")).toContain("29");
  });
});
