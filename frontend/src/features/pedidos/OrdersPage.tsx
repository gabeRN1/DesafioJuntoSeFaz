import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../shared/api/client";
import { errorMessage } from "../../shared/api/errors";
import type { PaymentMethod } from "../../shared/api/types";
import { currency, dateIso } from "../../shared/lib/format";
import { EmptyState, ErrorState } from "../../shared/ui/Skeletons";
import { StatusBadge } from "../../shared/ui/StatusBadge";
import styles from "./OrdersPage.module.css";

const PAGE_SIZE = 10;
const POLL_INTERVAL_MS = 5000;

const METHOD_LABEL: Record<PaymentMethod, string> = {
  pix: "Pix",
  boleto: "Boleto",
};

function OrdersSkeleton() {
  return (
    <ul className={styles.list} aria-hidden="true">
      {[...Array(4)].map((_, index) => (
        <li key={index} className={styles.row}>
          <div className={styles.skeletonLine} style={{ width: "6rem" }} />
          <div className={styles.skeletonLine} style={{ width: "40%" }} />
          <div className={styles.skeletonLine} style={{ width: "5rem" }} />
          <div className={styles.skeletonLine} style={{ width: "5rem" }} />
          <div className={styles.skeletonLine} style={{ width: "7rem" }} />
        </li>
      ))}
    </ul>
  );
}

export function OrdersPage() {
  const [page, setPage] = useState(1);

  const paymentsQuery = useQuery({
    queryKey: ["payments", page],
    queryFn: ({ signal }) => api.listPayments(page, PAGE_SIZE, signal),
    placeholderData: (previous) => previous,
    // Enquanto houver pedido pendente na lista, ela continua se atualizando sozinha
    // (é o que mostra o Pix como pago logo depois da confirmação).
    refetchInterval: (query) => {
      const data = query.state.data;
      const hasPending = data?.items.some((item) => item.status === "pending") ?? false;
      return hasPending ? POLL_INTERVAL_MS : false;
    },
  });

  const payments = paymentsQuery.data;
  const totalPages = payments ? Math.max(1, Math.ceil(payments.total / PAGE_SIZE)) : 1;

  return (
    <div className={styles.page}>
      <header className={styles.head}>
        <div>
          <p className={styles.kicker}>Histórico</p>
          <h1 className={styles.title}>Meus pedidos</h1>
        </div>
        {payments && (
          <p className={styles.count}>
            {payments.total} {payments.total === 1 ? "pedido" : "pedidos"}
          </p>
        )}
      </header>

      {paymentsQuery.isLoading && <OrdersSkeleton />}

      {paymentsQuery.isError && (
        <ErrorState
          message={errorMessage(paymentsQuery.error)}
          onRetry={() => void paymentsQuery.refetch()}
        />
      )}

      {payments && payments.items.length === 0 && (
        <EmptyState
          message="Você ainda não comprou nada."
          action={
            <Link to="/" className={styles.action}>
              Ver o catálogo
            </Link>
          }
        />
      )}

      {payments && payments.items.length > 0 && (
        <ul className={styles.list}>
          {payments.items.map((item) => (
            <li key={item.id}>
              <Link to={`/pedido/${item.id}`} className={styles.row}>
                <span className={styles.rowNumber}>Nº {item.id.slice(0, 8)}</span>
                <span className={styles.rowTitle}>{item.description}</span>
                <span className={styles.rowDate}>{dateIso(item.created_at)}</span>
                <span className={styles.rowAmount}>{currency(item.amount)}</span>
                <span className={styles.rowMethod}>{METHOD_LABEL[item.method]}</span>
                <StatusBadge status={item.status} compact />
              </Link>
            </li>
          ))}
        </ul>
      )}

      {payments && totalPages > 1 && (
        <nav className={styles.pagination} aria-label="Paginação dos pedidos">
          <button
            type="button"
            className={styles.pageButton}
            onClick={() => setPage((current) => Math.max(1, current - 1))}
            disabled={page === 1}
          >
            ← Anterior
          </button>
          <span className={styles.pageInfo}>
            Página {page} de {totalPages}
          </span>
          <button
            type="button"
            className={styles.pageButton}
            onClick={() => setPage((current) => Math.min(totalPages, current + 1))}
            disabled={page === totalPages}
          >
            Próxima →
          </button>
        </nav>
      )}
    </div>
  );
}
