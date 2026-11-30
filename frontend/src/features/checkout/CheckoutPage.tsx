import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../shared/api/client";
import { errorFieldMap, errorMessage, isApiError } from "../../shared/api/errors";
import type { PaymentCreate, PaymentMethod } from "../../shared/api/types";
import { useAuth } from "../../shared/auth/AuthContext";
import { currency } from "../../shared/lib/format";
import { formatCpf, parseCpf, validateCpfDigits } from "../../shared/lib/cpf";
import { Cover } from "../../shared/ui/Cover";
import { ErrorState } from "../../shared/ui/Skeletons";
import { clearCheckoutKey, ensureCheckoutKey } from "./idempotency";
import styles from "./CheckoutPage.module.css";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const METHODS: { value: PaymentMethod; label: string; hint: string }[] = [
  { value: "pix", label: "Pix", hint: "QR Code na hora, confirmação em segundos." },
  { value: "boleto", label: "Boleto", hint: "Compensação em até 3 dias úteis." },
];

/** billingType é como o gateway nomeia o método (PIX/BOLETO). */
const BILLING_TYPE: Record<PaymentMethod, "PIX" | "BOLETO"> = {
  pix: "PIX",
  boleto: "BOLETO",
};

function CheckoutSkeleton() {
  return (
    <div className={styles.page} aria-busy="true" aria-label="Carregando checkout">
      <div className={styles.receipt}>
        <div className={styles.skeletonLine} style={{ width: "40%" }} />
        <div className={styles.skeletonBlock} style={{ height: "5rem" }} />
        <div className={styles.skeletonLine} style={{ width: "70%" }} />
        <div className={styles.skeletonLine} style={{ width: "55%" }} />
        <div className={styles.skeletonLine} style={{ width: "65%" }} />
        <div className={styles.skeletonBlock} style={{ height: "3rem", marginTop: "var(--sp-4)" }} />
      </div>
    </div>
  );
}

export function CheckoutPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();

  const productQuery = useQuery({
    queryKey: ["product", id],
    queryFn: ({ signal }) =>
      id ? api.getProduct(id, signal) : Promise.reject(new Error("Jogo sem identificador")),
    enabled: Boolean(id),
  });

  const [name, setName] = useState(user?.name ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [cpf, setCpf] = useState("");
  const [method, setMethod] = useState<PaymentMethod>("pix");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!user) return;
    setName((current) => current || user.name);
    setEmail((current) => current || user.email);
  }, [user]);

  if (productQuery.isLoading) {
    return <CheckoutSkeleton />;
  }

  if (productQuery.isError) {
    return (
      <div className={styles.page}>
        <ErrorState
          message={errorMessage(productQuery.error)}
          onRetry={() => void productQuery.refetch()}
        />
      </div>
    );
  }

  const product = productQuery.data;

  if (!product) {
    return null;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const cleanName = name.trim();
    const cleanEmail = email.trim();
    const cpfDigits = parseCpf(cpf);

    const nextErrors: Record<string, string> = {};
    if (cleanName.length < 2) {
      nextErrors.customer_name = "Escreva seu nome completo.";
    }
    if (!EMAIL_RE.test(cleanEmail)) {
      nextErrors.customer_email = "Informe um e-mail válido.";
    }
    if (!validateCpfDigits(cpfDigits)) {
      nextErrors.customer_cpf = "CPF inválido. Confira os números.";
    }
    setFieldErrors(nextErrors);
    setFormError(null);

    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    const payload: PaymentCreate = {
      product_id: product.id,
      customer_name: cleanName,
      customer_email: cleanEmail,
      customer_cpf: cpfDigits,
      method,
      billingType: BILLING_TYPE[method],
    };

    // A assinatura muda quando o jogo ou os dados mudam: aí nasce outra chave.
    // O CPF fica de fora de propósito: ele não vai para storage nem para URL.
    const signature = `${product.id}|${cleanName}|${cleanEmail}|${method}`;

    setSubmitting(true);
    try {
      const payment = await api.createPayment(payload, ensureCheckoutKey(signature));
      clearCheckoutKey();
      navigate(`/pedido/${payment.id}`, { replace: true });
    } catch (error) {
      if (isApiError(error) && error.code === "idempotency_conflict") {
        try {
          const payment = await api.createPayment(payload, ensureCheckoutKey(signature, true));
          clearCheckoutKey();
          navigate(`/pedido/${payment.id}`, { replace: true });
          return;
        } catch (retryError) {
          setFormError(errorMessage(retryError));
          setFieldErrors(errorFieldMap(retryError));
        }
      } else {
        setFormError(errorMessage(error));
        setFieldErrors(errorFieldMap(error));
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className={styles.page}>
      <Link to={`/jogo/${product.id}`} className={styles.back}>
        ← {product.name}
      </Link>

      <article className={styles.receipt}>
        <header className={styles.receiptHead}>
          <div>
            <p className={styles.kicker}>Cartucho · Recibo de compra</p>
            <h1 className={styles.title}>Checkout</h1>
          </div>
          <p className={styles.receiptMeta}>1 jogo · 1 pagamento</p>
        </header>

        <section className={styles.summary}>
          <Cover
            name={product.name}
            genre={product.genre}
            coverUrl={product.cover_url}
            className={styles.summaryCover}
          />
          <div className={styles.summaryInfo}>
            <p className={styles.kicker}>
              {product.genre} · {product.platform}
              {product.release_year !== null ? ` · ${product.release_year}` : ""}
            </p>
            <h2 className={styles.summaryTitle}>{product.name}</h2>
            <p className={styles.summaryPrice}>{currency(product.amount)}</p>
          </div>
        </section>

        <form onSubmit={handleSubmit} noValidate className={styles.form}>
          <h2 className={styles.sectionTitle}>Seus dados</h2>

          <div className={styles.field}>
            <label className={styles.label} htmlFor="customer_name">
              Nome
            </label>
            <input
              id="customer_name"
              className={`${styles.input} ${fieldErrors.customer_name ? styles.inputError : ""}`}
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoComplete="name"
              maxLength={120}
              aria-invalid={Boolean(fieldErrors.customer_name)}
              aria-describedby={fieldErrors.customer_name ? "customer_name-error" : undefined}
            />
            {fieldErrors.customer_name && (
              <span id="customer_name-error" className={styles.errorText} role="alert">
                {fieldErrors.customer_name}
              </span>
            )}
          </div>

          <div className={styles.field}>
            <label className={styles.label} htmlFor="customer_email">
              E-mail
            </label>
            <input
              id="customer_email"
              type="email"
              className={`${styles.input} ${fieldErrors.customer_email ? styles.inputError : ""}`}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              maxLength={254}
              aria-invalid={Boolean(fieldErrors.customer_email)}
              aria-describedby={fieldErrors.customer_email ? "customer_email-error" : undefined}
            />
            {fieldErrors.customer_email && (
              <span id="customer_email-error" className={styles.errorText} role="alert">
                {fieldErrors.customer_email}
              </span>
            )}
          </div>

          <div className={styles.field}>
            <label className={styles.label} htmlFor="customer_cpf">
              CPF
            </label>
            <input
              id="customer_cpf"
              className={`${styles.input} ${styles.inputMono} ${
                fieldErrors.customer_cpf ? styles.inputError : ""
              }`}
              value={cpf}
              onChange={(e) => setCpf(formatCpf(e.target.value))}
              inputMode="numeric"
              autoComplete="off"
              placeholder="000.000.000-00"
              maxLength={14}
              aria-invalid={Boolean(fieldErrors.customer_cpf)}
              aria-describedby={fieldErrors.customer_cpf ? "customer_cpf-error" : "customer_cpf-hint"}
            />
            {fieldErrors.customer_cpf ? (
              <span id="customer_cpf-error" className={styles.errorText} role="alert">
                {fieldErrors.customer_cpf}
              </span>
            ) : (
              <span id="customer_cpf-hint" className={styles.hint}>
                Só os dígitos verificadores. Não guardamos esse número.
              </span>
            )}
          </div>

          <h2 className={styles.sectionTitle}>Como você quer pagar</h2>
          <fieldset className={styles.methods}>
            <legend className={styles.visuallyHidden}>Forma de pagamento</legend>
            {METHODS.map((option) => (
              <label key={option.value} className={styles.method}>
                <input
                  type="radio"
                  name="method"
                  value={option.value}
                  checked={method === option.value}
                  onChange={() => setMethod(option.value)}
                  className={styles.methodInput}
                />
                <span className={styles.methodText}>
                  <span className={styles.methodLabel}>{option.label}</span>
                  <span className={styles.methodHint}>{option.hint}</span>
                </span>
              </label>
            ))}
          </fieldset>

          <div className={styles.totals}>
            <div className={styles.totalRow}>
              <span>Total</span>
              <span className={styles.totalFinal}>{currency(product.amount)}</span>
            </div>
          </div>

          {formError && (
            <p className={styles.formError} role="alert">
              {formError}
            </p>
          )}

          <button type="submit" className={styles.submit} disabled={submitting}>
            {submitting ? "Enviando…" : `Pagar ${currency(product.amount)}`}
          </button>
        </form>

        <div className={styles.edge} aria-hidden="true" />
      </article>
    </div>
  );
}
