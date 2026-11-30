import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../shared/api/client";
import { errorMessage } from "../../shared/api/errors";
import type { PaymentMethod } from "../../shared/api/types";
import { currency, dateIso } from "../../shared/lib/format";
import { EmptyState, ErrorState } from "../../shared/ui/Skeletons";
import { StatusBadge } from "../../shared/ui/StatusBadge";
import { AdminActions } from "./AdminActions";
import styles from "./AdminPage.module.css";

const PAGE_SIZE = 20;

const METHOD_LABEL: Record<PaymentMethod, string> = {
  pix: "Pix",
  boleto: "Boleto",
};

function AdminSkeleton() {
  return (
    <ul className={styles.list} aria-hidden="true">
      {[...Array(4)].map((_, index) => (
        <li key={index} className={styles.row}>
          <div className={styles.skeletonLine} style={{ width: "6rem" }} />
          <div className={styles.skeletonLine} style={{ width: "35%" }} />
          <div className={styles.skeletonLine} style={{ width: "5rem" }} />
          <div className={styles.skeletonLine} style={{ width: "7rem" }} />
        </li>
      ))}
    </ul>
  );
}

export function AdminPage() {
  const [page, setPage] = useState(1);

  const paymentsQuery = useQuery({
    queryKey: ["admin-payments", page],
    queryFn: ({ signal }) => api.listAllPayments(page, PAGE_SIZE, signal),
    placeholderData: (previous) => previous,
  });

  const payments = paymentsQuery.data;
  const totalPages = payments ? Math.max(1, Math.ceil(payments.total / PAGE_SIZE)) : 1;

  return (
    <div className={styles.page}>
      <header className={styles.head}>
        <div>
          <p className={styles.kicker}>Operação</p>
          <h1 className={styles.title}>Cobranças</h1>
        </div>
        {payments && (
          <p className={styles.count}>
            {payments.total} {payments.total === 1 ? "cobrança" : "cobranças"}
          </p>
        )}
      </header>

      <p className={styles.note}>
        Baixar, cancelar e estornar acontecem no gateway (Asaas). O webhook do gateway é quem
        confirma o estado final; a ação aqui adianta a fila de trabalho.
      </p>

      {paymentsQuery.isLoading && <AdminSkeleton />}

      {paymentsQuery.isError && (
        <ErrorState
          message={errorMessage(paymentsQuery.error)}
          onRetry={() => void paymentsQuery.refetch()}
        />
      )}

      {payments && payments.items.length === 0 && (
        <EmptyState message="Nenhuma cobrança por aqui ainda." />
      )}

      {payments && payments.items.length > 0 && (
        <ul className={styles.list}>
          {payments.items.map((item) => (
            <li key={item.id} className={styles.row}>
              <div className={styles.who}>
                <Link to={`/pedido/${item.id}`} className={styles.rowTitle}>
                  {item.description}
                </Link>
                <span className={styles.rowCustomer}>
                  {item.customer_name} · {item.customer_email}
                </span>
                <span className={styles.rowMeta}>
                  Nº {item.id.slice(0, 8)} · {dateIso(item.created_at)} ·{" "}
                  {METHOD_LABEL[item.method]}
                </span>
              </div>
              <div className={styles.how}>
                <span className={styles.rowAmount}>{currency(item.amount)}</span>
                <StatusBadge status={item.status} compact />
              </div>
              <AdminActions paymentId={item.id} status={item.status} method={item.method} />
            </li>
          ))}
        </ul>
      )}

      {payments && totalPages > 1 && (
        <nav className={styles.pagination} aria-label="Paginação das cobranças">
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
