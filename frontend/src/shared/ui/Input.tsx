import type { InputHTMLAttributes } from "react";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
  hint?: string;
}

export function Input({
  label,
  error,
  hint,
  id,
  className = "",
  style,
  ...props
}: InputProps) {
  const inputId = id ?? label.toLowerCase().replace(/\s+/g, "-");
  const errorId = error ? `${inputId}-error` : undefined;
  const hintId = hint ? `${inputId}-hint` : undefined;

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        gap: "var(--sp-1)",
      }}
    >
      <label
        htmlFor={inputId}
        style={{
          fontFamily: "var(--font-mono)",
          fontSize: "0.75rem",
          textTransform: "uppercase",
          letterSpacing: "0.05em",
          color: "var(--ink-soft)",
        }}
      >
        {label}
      </label>
      <input
        id={inputId}
        className={className}
        style={{
          border: "var(--line-w) solid var(--ink)",
          borderRadius: "var(--radius)",
          padding: "var(--sp-2) var(--sp-3)",
          fontFamily: "var(--font-body)",
          fontSize: "1rem",
          backgroundColor: "var(--paper)",
          color: "var(--ink)",
          outline: "none",
          ...style,
        }}
        aria-invalid={error ? "true" : "false"}
        aria-describedby={error ? errorId : hint ? hintId : undefined}
        {...props}
      />
      {error && (
        <span
          id={errorId}
          role="alert"
          style={{
            fontFamily: "var(--font-mono)",
            fontSize: "0.75rem",
            color: "var(--state-failed)",
          }}
        >
          {error}
        </span>
      )}
      {hint && !error && (
        <span
          id={hintId}
          style={{
            fontFamily: "var(--font-mono)",
            fontSize: "0.75rem",
            color: "var(--ink-soft)",
          }}
        >
          {hint}
        </span>
      )}
    </div>
  );
}