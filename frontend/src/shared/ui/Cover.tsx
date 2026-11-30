import { useState } from "react";
import styles from "./Cover.module.css";

interface CoverProps {
  name: string;
  genre: string;
  coverUrl: string | null;
  className?: string;
  eager?: boolean;
}

export function Cover({ name, genre, coverUrl, className = "", eager = false }: CoverProps) {
  const [failed, setFailed] = useState(false);
  const showFallback = failed || !coverUrl;

  return (
    <div className={`${styles.cover} ${className}`}>
      {showFallback ? (
        <div className={styles.fallback}>
          <span className={styles.fallbackTitle}>{name}</span>
          <span className={styles.fallbackGenre}>{genre}</span>
        </div>
      ) : (
        <img
          src={coverUrl}
          alt={`Capa de ${name}`}
          className={styles.image}
          loading={eager ? "eager" : "lazy"}
          decoding="async"
          onError={() => setFailed(true)}
        />
      )}
    </div>
  );
}
