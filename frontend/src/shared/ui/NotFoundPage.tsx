import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div style={{ textAlign: "center", padding: "var(--sp-8) var(--sp-4)" }}>
      <h1
        style={{
          fontFamily: "var(--font-display)",
          fontWeight: 900,
          fontSize: "3rem",
          marginBottom: "var(--sp-2)",
        }}
      >
        404
      </h1>
      <p style={{ fontSize: "1.125rem", marginBottom: "var(--sp-4)" }}>Essa página não existe.</p>
      <Link
        to="/"
        style={{
          display: "inline-block",
          fontFamily: "var(--font-mono)",
          background: "var(--ink)",
          color: "var(--paper)",
          border: "1.5px solid var(--ink)",
          borderRadius: "var(--radius)",
          padding: "var(--sp-2) var(--sp-4)",
        }}
      >
        Voltar ao catálogo
      </Link>
    </div>
  );
}