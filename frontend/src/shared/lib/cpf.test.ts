import { describe, expect, it } from "vitest";
import { formatCpf, onlyDigits, parseCpf, validateCpfDigits } from "./cpf";

describe("onlyDigits", () => {
  it("mantém só os números", () => {
    expect(onlyDigits("123.456.789-09")).toBe("12345678909");
    expect(onlyDigits("abc-123")).toBe("123");
  });
});

describe("formatCpf", () => {
  it("aplica a máscara enquanto o usuário digita", () => {
    expect(formatCpf("1")).toBe("1");
    expect(formatCpf("123")).toBe("123");
    expect(formatCpf("1234")).toBe("123.4");
    expect(formatCpf("123456")).toBe("123.456");
    expect(formatCpf("123456789")).toBe("123.456.789");
    expect(formatCpf("1234567890")).toBe("123.456.789-0");
    expect(formatCpf("12345678901")).toBe("123.456.789-01");
  });

  it("ignora o que não é dígito", () => {
    expect(formatCpf("123.456.789-09")).toBe("123.456.789-09");
    expect(formatCpf("abc")).toBe("");
  });

  it("não deixa passar mais de 11 dígitos", () => {
    expect(formatCpf("123456789012345")).toBe("123.456.789-01");
  });
});

describe("parseCpf", () => {
  it("devolve só os dígitos", () => {
    expect(parseCpf("123.456.789-09")).toBe("12345678909");
    expect(parseCpf("12345678909")).toBe("12345678909");
  });

  it("corta o que passar de 11 dígitos", () => {
    expect(parseCpf("123456789012345")).toBe("12345678901");
  });
});

describe("validateCpfDigits", () => {
  it("aceita CPFs com os dígitos verificadores certos", () => {
    expect(validateCpfDigits("11144477735")).toBe(true);
    expect(validateCpfDigits("52998224725")).toBe(true);
  });

  it("recusa dígito verificador errado", () => {
    expect(validateCpfDigits("11144477734")).toBe(false);
    expect(validateCpfDigits("52998224724")).toBe(false);
  });

  it("recusa CPF com todos os dígitos iguais", () => {
    expect(validateCpfDigits("11111111111")).toBe(false);
    expect(validateCpfDigits("00000000000")).toBe(false);
  });

  it("recusa tamanho errado ou letras", () => {
    expect(validateCpfDigits("1114447773")).toBe(false);
    expect(validateCpfDigits("111444777355")).toBe(false);
    expect(validateCpfDigits("abcdefghijk")).toBe(false);
  });
});
