import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { errorMessage } from "../../shared/api/errors";
import type { PaymentDetail } from "../../shared/api/types";
import { useAuth } from "../../shared/auth/AuthContext";
import { currency, dateTimeIso } from "../../shared/lib/format";
import { ErrorState } from "../../shared/ui/Skeletons";
import { StatusBadge } from "../../shared/ui/StatusBadge";
import { AdminActions } from "../admin/AdminActions";
import { usePayment } from "./usePayment";
import styles from "./PaymentPage.module.css";

const METHOD_LABEL: Record<PaymentDetail["method"], string> = {
  pix: "Pix",
  boleto: "Boleto",
};

function PaymentSkeleton() {
  return (
    <div className={styles.page} aria-busy="true" aria-label="Carregando pedido">
      <div className={styles.receipt}>
        <div className={styles.skeletonLine} style={{ width: "35%" }} />
        <div className={styles.skeletonBlock} style={{ height: "10rem" }} />
        <div className={styles.skeletonLine} style={{ width: "60%" }} />
        <div className={styles.skeletonLine} style={{ width: "45%" }} />
      </div>
    </div>
  );
}

function FinalState({ payment }: { payment: PaymentDetail }) {
  const navigate = useNavigate();

  if (payment.status === "approved") {
    return (
      <div className={styles.final}>
        <p className={styles.finalTitle}>Pagamento aprovado</p>
        <p className={styles.finalText}>O jogo é seu. A chave já está com você.</p>
        <div className={styles.actions}>
          <Link to="/pedidos" className={styles.actionPrimary}>
            Meus pedidos
          </Link>
          <Link to="/" className={styles.actionSecondary}>
            Voltar ao catálogo
          </Link>
        </div>
      </div>
    );
  }

  if (payment.status === "expired") {
    return (
      <div className={styles.final}>
        <p className={styles.finalTitle}>O pedido expirou</p>
        <p className={styles.finalText}>O prazo acabou antes da confirmação. Nada foi cobrado.</p>
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.actionPrimary}
            onClick={() => navigate(`/comprar/${payment.product_id}`)}
          >
            Gerar novo pagamento
          </button>
          <Link to="/pedidos" className={styles.actionSecondary}>
            Meus pedidos
          </Link>
        </div>
      </div>
    );
  }

  if (payment.status === "declined") {
    return (
      <div className={styles.final}>
        <p className={styles.finalTitle}>O pagamento foi recusado</p>
        <p className={styles.finalText}>A cobrança não passou. Tente de novo com outro método.</p>
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.actionPrimary}
            onClick={() => navigate(`/comprar/${payment.product_id}`)}
          >
            Tentar de novo
          </button>
          <Link to="/pedidos" className={styles.actionSecondary}>
            Meus pedidos
          </Link>
        </div>
      </div>
    );
  }

  if (payment.status === "refunded") {
    return (
      <div className={styles.final}>
        <p className={styles.finalTitle}>Pagamento estornado</p>
        <p className={styles.finalText}>O valor saiu de volta para a mesma origem.</p>
      </div>
    );
  }

  return (
    <div className={styles.final}>
      <p className={styles.finalTitle}>
        {payment.status === "canceled" ? "Pedido cancelado" : "A cobrança falhou"}
      </p>
      <p className={styles.finalText}>Nada foi descontado. Dá para tentar outra vez.</p>
      <div className={styles.actions}>
        <button
          type="button"
          className={styles.actionPrimary}
          onClick={() => navigate(`/comprar/${payment.product_id}`)}
        >
          Tentar de novo
        </button>
        <Link to="/pedidos" className={styles.actionSecondary}>
          Meus pedidos
        </Link>
      </div>
    </div>
  );
}

export function PaymentPage() {
  const { id } = useParams<{ id: string }>();
  const query = usePayment(id);
  const { isAdmin } = useAuth();
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);

  if (query.isLoading) {
    return <PaymentSkeleton />;
  }

  if (query.isError) {
    return (
      <div className={styles.page}>
        <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
      </div>
    );
  }

  const payment = query.data;

  if (!payment) {
    return null;
  }

  const pending = payment.status === "pending";

  const handleCopy = async () => {
    if (!payment.pix) return;
    setCopyError(null);
    try {
      await navigator.clipboard.writeText(payment.pix.copy_paste);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 4000);
    } catch {
      setCopyError("O navegador bloqueou a cópia. Selecione o código e copie à mão.");
    }
  };

  return (
    <div className={styles.page}>
      <Link to="/pedidos" className={styles.back}>
        ← Meus pedidos
      </Link>

      <article className={styles.receipt}>
        <header className={styles.receiptHead}>
          <div>
            <p className={styles.kicker}>Cartucho · Recibo</p>
            <h1 className={styles.title}>
              {payment.status === "approved" ? "Quitado." : "Pedido"}
            </h1>
          </div>
          <div className={styles.receiptMeta}>
            <span className={styles.orderNumber}>Nº {payment.id}</span>
            <StatusBadge status={payment.status} />
          </div>
        </header>

        <dl className={styles.lines}>
          <div className={styles.line}>
            <dt className={styles.lineLabel}>Jogo</dt>
            <dd className={styles.lineValue}>{payment.description}</dd>
          </div>
          <div className={styles.line}>
            <dt className={styles.lineLabel}>Cliente</dt>
            <dd className={styles.lineValue}>{payment.customer_name}</dd>
          </div>
          <div className={styles.line}>
            <dt className={styles.lineLabel}>E-mail</dt>
            <dd className={styles.lineValue}>{payment.customer_email}</dd>
          </div>
          <div className={styles.line}>
            <dt className={styles.lineLabel}>Método</dt>
            <dd className={styles.lineValue}>{METHOD_LABEL[payment.method]}</dd>
          </div>
          <div className={styles.line}>
            <dt className={styles.lineLabel}>Data</dt>
            <dd className={styles.lineValue}>{dateTimeIso(payment.created_at)}</dd>
          </div>
        </dl>

        {pending && payment.method === "pix" && payment.pix && (
          <section className={styles.pixBlock}>
            <div className={styles.stamp}>
              <img
                src={`data:image/png;base64,${payment.pix.image_base64}`}
                alt="QR Code do Pix para este pedido"
                className={styles.qr}
                width={220}
                height={220}
              />
              <span className={styles.stampCaption}>Pague por Pix</span>
            </div>
            <div className={styles.pixInfo}>
              <p className={styles.pixLead}>
                Ainda esperando o Pix. Pode fechar a aba, o pedido fica aqui.
              </p>
              {payment.pix.expiration_date && (
                <p className={styles.pixMeta}>
                  Expira em {dateTimeIso(payment.pix.expiration_date)}
                </p>
              )}
              <button type="button" className={styles.copyButton} onClick={() => void handleCopy()}>
                {copied ? "Pix copiado." : "Copiar código"}
              </button>
              {copyError && (
                <p className={styles.copyError} role="alert">
                  {copyError}
                </p>
              )}
              <code className={styles.copyCode}>{payment.pix.copy_paste}</code>
            </div>
          </section>
        )}

        {pending && payment.method === "pix" && !payment.pix && (
          <section className={styles.pixBlock}>
            <p className={styles.pixLead}>
              O QR Code ainda não chegou do gateway. Estamos tentando de novo.
            </p>
            <button
              type="button"
              className={styles.copyButton}
              onClick={() => void query.refetch()}
              disabled={query.isFetching}
            >
              {query.isFetching ? "Procurando..." : "Tentar de novo"}
            </button>
          </section>
        )}

        {pending && payment.method === "boleto" && (
          <section className={styles.boletoBlock}>
            <p className={styles.pixLead}>O boleto foi gerado. O status muda sozinho.</p>
            <p className={styles.pixMeta}>
              A confirmação costuma sair em até 3 dias úteis, depois do pagamento.
            </p>
            {/* TODO(backend): o link e o código de barras do boleto ainda não vêm na API.
                Quando o backend passar a devolver, o botão de abrir o boleto entra aqui. */}
          </section>
        )}

        {pending && payment.method === "pix" && isAdmin && (
          <p className={styles.adminHint}>
            Para simular o Pix pago (ou confirmar o recebimento), use a ação de operação
            abaixo. A tela continua consultando o gateway sozinha.
          </p>
        )}

        {!pending && <FinalState payment={payment} />}

        {isAdmin && (
          <section className={styles.adminBlock}>
            <AdminActions
              paymentId={payment.id}
              status={payment.status}
              method={payment.method}
            />
          </section>
        )}

        <div className={styles.totals}>
          <div className={styles.totalRow}>
            <span>Total</span>
            <span className={styles.totalFinal}>{currency(payment.amount)}</span>
          </div>
        </div>

        <div className={styles.edge} aria-hidden="true" />
      </article>
    </div>
  );
}
