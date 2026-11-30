import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export function Header() {
  const { user, isAdmin, logout } = useAuth();

  return (
    <header>
      <div
        style={{
          maxWidth: "var(--page-max)",
          margin: "0 auto",
          padding: "var(--sp-4) var(--sp-4) var(--sp-3)",
          borderBottom: "1.5px solid var(--ink)",
          display: "flex",
          alignItems: "baseline",
          gap: "var(--sp-6)",
          flexWrap: "wrap",
        }}
      >
        <Link to="/" style={{ textDecoration: "none" }}>
          <span
            style={{
              fontFamily: "var(--font-display)",
              fontWeight: 900,
              fontSize: "1.6rem",
              letterSpacing: "-0.03em",
              textTransform: "uppercase",
            }}
          >
            Cart<span style={{ color: "var(--accent)" }}>ucho</span>
          </span>
        </Link>
        <nav aria-label="Navegação principal" style={{ display: "flex", gap: "var(--sp-4)" }}>
          <Link
            to="/"
            style={{ fontFamily: "var(--font-mono)", fontSize: "0.8125rem", color: "var(--ink)" }}
          >
            Catálogo
          </Link>
          {user ? (
            <Link
              to="/pedidos"
              style={{ fontFamily: "var(--font-mono)", fontSize: "0.8125rem", color: "var(--ink)" }}
            >
              Meus pedidos
            </Link>
          ) : null}
          {isAdmin ? (
            <Link
              to="/operacao"
              style={{ fontFamily: "var(--font-mono)", fontSize: "0.8125rem", color: "var(--ink)" }}
            >
              Operação
            </Link>
          ) : null}
        </nav>
        <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: "var(--sp-4)" }}>
          {user ? (
            <>
              <span
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.8125rem",
                  color: "var(--ink-soft)",
                }}
              >
                {user.name.split(" ")[0]}
              </span>
              <button
                type="button"
                onClick={logout}
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.8125rem",
                  backgroundColor: "transparent",
                  border: "1.5px solid var(--ink)",
                  borderRadius: "var(--radius)",
                  padding: "var(--sp-1) var(--sp-3)",
                  color: "var(--ink)",
                }}
              >
                Sair
              </button>
            </>
          ) : (
            <Link to="/entrar" style={{ fontFamily: "var(--font-mono)", fontSize: "0.8125rem" }}>
              Entrar
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}