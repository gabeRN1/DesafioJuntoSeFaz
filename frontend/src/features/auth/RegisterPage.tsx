import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { errorFieldMap, errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth/AuthContext";
import { Input } from "../../shared/ui/Input";
import { Button } from "../../shared/ui/Button";
import styles from "./AuthPage.module.css";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PASSWORD_MIN = 8;

export function RegisterPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { register } = useAuth();
  const from = (location.state as { from?: string } | null)?.from;

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError(null);

    const nextErrors: Record<string, string> = {};
    if (name.trim().length < 2) {
      nextErrors.name = "Escreva seu nome completo.";
    }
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
      await register({ name: name.trim(), email: email.trim(), password });
      navigate(from && from.startsWith("/") ? from : "/", { replace: true });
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
      <h1 className={styles.title}>Criar conta.</h1>

      {formError && (
        <p className={styles.formError} role="alert">
          {formError}
        </p>
      )}

      <form onSubmit={handleSubmit} noValidate className={styles.form}>
        <Input
          label="Nome"
          id="name"
          type="text"
          autoComplete="name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          error={fieldErrors.name}
        />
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
            autoComplete="new-password"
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
          {busy ? "Criando…" : "Criar conta"}
        </Button>
      </form>

      <p className={styles.foot}>
        Já tem conta? <Link to="/entrar">Entrar</Link>
      </p>
    </div>
  );
}
