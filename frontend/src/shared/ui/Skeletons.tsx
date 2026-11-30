import type { ReactNode } from "react";
import styles from "./Skeletons.module.css";

export function PageSkeleton() {
  return (
    <div className={styles.catalog} aria-hidden="true">
      {[...Array(6)].map((_, index) => (
        <div key={index} className={styles.card}>
          <div className={styles.coverBlock} />
          <div className={styles.line} style={{ width: "40%" }} />
          <div className={styles.line} style={{ width: "80%" }} />
          <div className={styles.lineShort} />
        </div>
      ))}
    </div>
  );
}

export function GameSkeleton() {
  return (
    <div className={styles.game} aria-hidden="true">
      <div className={styles.gameCover} />
      <div className={styles.gameBody}>
        <div className={styles.line} style={{ width: "35%" }} />
        <div className={styles.lineTitle} />
        <div className={styles.line} style={{ width: "90%" }} />
        <div className={styles.line} style={{ width: "75%" }} />
        <div className={styles.gamePrice} />
      </div>
    </div>
  );
}

export function PaymentSkeleton() {
  return (
    <div className={styles.receipt} aria-hidden="true">
      <div className={styles.line} style={{ width: "35%" }} />
      <div className={styles.receiptBlock} />
      <div className={styles.line} style={{ width: "60%" }} />
      <div className={styles.line} style={{ width: "45%" }} />
    </div>
  );
}

export function OrderRowSkeleton() {
  return (
    <ul className={styles.orderList} aria-hidden="true">
      {[...Array(4)].map((_, index) => (
        <li key={index} className={styles.orderRow}>
          <div className={styles.line} style={{ width: "6rem" }} />
          <div className={styles.line} style={{ width: "40%" }} />
          <div className={styles.line} style={{ width: "5rem" }} />
          <div className={styles.line} style={{ width: "5rem" }} />
          <div className={styles.line} style={{ width: "7rem" }} />
        </li>
      ))}
    </ul>
  );
}

interface StateProps {
  message: string;
  action?: ReactNode;
}

export function EmptyState({ message, action }: StateProps) {
  return (
    <div className={styles.empty}>
      <p className={styles.emptyText}>{message}</p>
      {action && <div className={styles.emptyAction}>{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className={styles.error}>
      <p className={styles.errorText}>{message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className={styles.retry}>
          Tentar de novo
        </button>
      )}
    </div>
  );
}
