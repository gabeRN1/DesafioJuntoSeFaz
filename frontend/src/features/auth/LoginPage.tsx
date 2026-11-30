import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { errorFieldMap, errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth/AuthContext";
import { Input } from "../../shared/ui/Input";
import { Button } from "../../shared/ui/Button";
import styles from "./AuthPage.module.css";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PASSWORD_MIN = 8;

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, isReady, login } = useAuth();
  const from = (location.state as { from?: string } | null)?.from;
  const expired = Boolean((location.state as { expired?: boolean } | null)?.expired);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (isReady && user) {
      navigate(from && from.startsWith("/") ? from : "/", { replace: true });
    }
  }, [isReady, user, from, navigate]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError(null);

    const nextErrors: Record<string, string> = {};
    if (!EMAIL_RE.test(email.trim())) {
      nextErrors.email = "Informe um e-mail válido.";
    }
    if (password.length < PASSWORD_MIN) {
      nextErrors.password = `Use pelo menos ${PASSWORD_MIN} caracteres.`;
    }
    setFieldErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    setBusy(true);
    try {
      await login(email.trim(), password);
    } catch (error) {
      setFormError(errorMessage(error));
      setFieldErrors(errorFieldMap(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={styles.page}>
      <p className={styles.kicker}>Cartucho · Conta</p>
      <h1 className={styles.title}>Entrar.</h1>

      {expired && (
        <p className={styles.notice} role="status">
          Sua sessão expirou. Entre de novo para continuar.
        </p>
      )}

      {formError && (
        <p className={styles.formError} role="alert">
          {formError}
        </p>
      )}

      <form onSubmit={handleSubmit} noValidate className={styles.form}>
        <Input
          label="E-mail"
          id="email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={fieldErrors.email}
        />

        <div className={styles.field}>
          <label className={styles.label} htmlFor="password">
            Senha
          </label>
          <input
            id="password"
            type={showPassword ? "text" : "password"}
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={`${styles.input} ${fieldErrors.password ? styles.inputError : ""}`}
            aria-invalid={Boolean(fieldErrors.password)}
            aria-describedby={fieldErrors.password ? "password-error" : undefined}
          />
          {fieldErrors.password && (
            <span id="password-error" className={styles.errorText} role="alert">
              {fieldErrors.password}
            </span>
          )}
          <button
            type="button"
            onClick={() => setShowPassword((value) => !value)}
            aria-pressed={showPassword}
            className={styles.toggle}
          >
            {showPassword ? "Ocultar senha" : "Mostrar senha"}
          </button>
        </div>

        <Button type="submit" disabled={busy} size="lg">
          {busy ? "Entrando…" : "Entrar"}
        </Button>
      </form>

      <p className={styles.foot}>
        Sem conta? <Link to="/criar-conta">Criar conta</Link>
      </p>
    </div>
  );
}
