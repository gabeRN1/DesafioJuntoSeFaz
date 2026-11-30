export interface Product {
  id: string;
  name: string;
  description: string;
  amount: number;
  currency: string;
  genre: string;
  platform: string;
  release_year: number | null;
  cover_url: string | null;
}

export interface User {
  id: string;
  name: string;
  email: string;
  created_at: string;
  /** Conta de operação. Vem do servidor; o front só usa para mostrar as ações. */
  is_admin: boolean;
}

export interface AuthOut {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export type PaymentMethod = "pix" | "boleto";

export type PaymentStatus =
  | "pending"
  | "approved"
  | "declined"
  | "expired"
  | "refunded"
  | "canceled"
  | "failed";

export interface Payment {
  id: string;
  product_id: string;
  description: string;
  amount: number;
  currency: string;
  customer_name: string;
  customer_email: string;
  method: PaymentMethod;
  status: PaymentStatus;
  created_at: string;
  updated_at: string;
}

export interface Pix {
  image_base64: string;
  copy_paste: string;
  expiration_date: string | null;
}

export interface PaymentDetail extends Payment {
  pix: Pix | null;
}

export interface PaymentList {
  items: Payment[];
  total: number;
  page: number;
  page_size: number;
}

export interface PaymentCreate {
  product_id: string;
  customer_name: string;
  customer_email: string;
  customer_cpf: string;
  /** Método no vocabulário da loja. */
  method: PaymentMethod;
  /** Mesmo método no vocabulário do gateway (PIX/BOLETO). */
  billingType?: "PIX" | "BOLETO";
}

export interface FieldError {
  field: string;
  message: string;
}

export interface ErrorBody {
  error: {
    code: string;
    message: string;
    fields?: FieldError[];
  };
}
