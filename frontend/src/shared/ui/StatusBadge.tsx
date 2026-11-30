import type { ReactNode } from "react";
import type { PaymentStatus } from "../api/types";
import styles from "./StatusBadge.module.css";

type Tone = "pending" | "approved" | "failed" | "neutral";

const ICONS: Record<PaymentStatus, ReactNode> = {
  pending: (
    <>
      <circle cx="8" cy="8" r="6" />
      <path d="M8 4.5V8l2.5 1.5" />
    </>
  ),
  approved: <path d="M3 8.5l3.5 3.5L13 4.5" />,
  declined: (
    <>
      <circle cx="8" cy="8" r="6" />
      <path d="M5.5 5.5l5 5" />
    </>
  ),
  expired: (
    <>
      <path d="M4 3h8M4 13h8" />
      <path d="M6 3c0 2.6 4 3 4 5s-4 2.4-4 5M10 3c0 2.6-4 3-4 5s4 2.4 4 5" />
    </>
  ),
  refunded: (
    <>
      <path d="M3.5 8a4.5 4.5 0 1 0 1.4-3.2" />
      <path d="M3 3v3h3" />
    </>
  ),
  canceled: (
    <>
      <circle cx="8" cy="8" r="6" />
      <path d="M4 12L12 4" />
    </>
  ),
  failed: (
    <>
      <path d="M8 3.5v5" />
      <path d="M8 11v.5" />
    </>
  ),
};

const STATUS_META: Record<PaymentStatus, { label: string; tone: Tone }> = {
  pending: { label: "Aguardando pagamento", tone: "pending" },
  approved: { label: "Aprovado", tone: "approved" },
  declined: { label: "Recusado", tone: "failed" },
  expired: { label: "Expirado", tone: "failed" },
  refunded: { label: "Estornado", tone: "neutral" },
  canceled: { label: "Cancelado", tone: "neutral" },
  failed: { label: "Falhou", tone: "failed" },
};

interface StatusBadgeProps {
  status: PaymentStatus;
  compact?: boolean;
}

export function StatusBadge({ status, compact = false }: StatusBadgeProps) {
  const meta = STATUS_META[status];

  return (
    <span className={`${styles.badge} ${styles[meta.tone]} ${compact ? styles.compact : ""}`}>
      <svg
        className={styles.icon}
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="square"
        aria-hidden="true"
        focusable="false"
      >
        {ICONS[status]}
      </svg>
      <span className={styles.label}>{meta.label}</span>
    </span>
  );
}
