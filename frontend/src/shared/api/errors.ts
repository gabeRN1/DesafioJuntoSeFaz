import type { FieldError } from "./types";

const CODE_MESSAGES: Record<string, string> = {
  invalid_credentials: "E-mail ou senha não conferem.",
  invalid_token: "Sua sessão expirou. Entre de novo para continuar.",
  email_already_registered: "Já existe uma conta com esse e-mail.",
  validation_error: "Confira os campos destacados.",
  product_not_found: "Esse jogo saiu de linha.",
  payment_not_found: "Não achamos esse pedido.",
  idempotency_conflict: "Esse pedido já foi registrado de outro jeito. Recomece o checkout.",
  rate_limited: "Muitas tentativas em pouco tempo. Espere um minuto e tente de novo.",
  forbidden: "Esta conta não pode fazer essa operação.",
  refund_not_allowed:
    "O gateway não permite estornar esta cobrança: ela foi baixada manualmente.",
  gateway_error: "O pagamento não passou agora. Tente outra vez em instantes.",
  network_error: "Não conseguimos falar com o servidor. Confira sua conexão e tente de novo.",
  internal_error: "Algo travou do nosso lado. Tente de novo.",
};

const FALLBACK_MESSAGE = "Não deu para concluir agora. Tente de novo.";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly fields: FieldError[];

  constructor(code: string, status: number, fields: FieldError[] = []) {
    super(CODE_MESSAGES[code] ?? FALLBACK_MESSAGE);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.fields = fields;
  }
}

export function isApiError(value: unknown): value is ApiError {
  return value instanceof ApiError;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error && error.name === "AbortError") {
    return FALLBACK_MESSAGE;
  }
  return FALLBACK_MESSAGE;
}

export function translateFieldMessage(message: string): string {
  const lower = message.toLowerCase();
  const atLeast = /at least (\d+) character/.exec(lower);
  if (atLeast) {
    return `Use pelo menos ${atLeast[1]} caracteres.`;
  }
  const atMost = /at most (\d+) character/.exec(lower);
  if (atMost) {
    return `Use no máximo ${atMost[1]} caracteres.`;
  }
  if (lower.includes("valid email")) {
    return "Informe um e-mail válido.";
  }
  if (lower.includes("field required")) {
    return "Preencha este campo.";
  }
  if (/[a-z]/.test(message) && !/[áàâãéêíóôõúç]/i.test(message)) {
    return "Valor inválido.";
  }
  return message;
}

export function fieldsToMap(fields: FieldError[] | undefined): Record<string, string> {
  if (!fields) {
    return {};
  }
  const map: Record<string, string> = {};
  for (const field of fields) {
    map[field.field] = translateFieldMessage(field.message);
  }
  return map;
}

export function errorFieldMap(error: unknown): Record<string, string> {
  return error instanceof ApiError ? fieldsToMap(error.fields) : {};
}
