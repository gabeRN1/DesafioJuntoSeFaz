import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../shared/api/client";
import { errorMessage } from "../../shared/api/errors";
import { currency } from "../../shared/lib/format";
import { Cover } from "../../shared/ui/Cover";
import { ErrorState, GameSkeleton } from "../../shared/ui/Skeletons";
import styles from "./GamePage.module.css";

export function GamePage() {
  const { id } = useParams<{ id: string }>();

  const productQuery = useQuery({
    queryKey: ["product", id],
    queryFn: ({ signal }) =>
      id ? api.getProduct(id, signal) : Promise.reject(new Error("Jogo sem identificador")),
    enabled: Boolean(id),
  });

  if (productQuery.isLoading) {
    return <GameSkeleton />;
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

  return (
    <div className={styles.page}>
      <Link to="/" className={styles.back}>
        ← Catálogo
      </Link>

      <div className={styles.grid}>
        <div className={styles.cover}>
          <Cover
            name={product.name}
            genre={product.genre}
            coverUrl={product.cover_url}
            className={styles.coverInner}
            eager
          />
        </div>

        <div className={styles.body}>
          <div className={styles.metaTop}>
            <span>Nº {product.id}</span>
            <span>{product.genre}</span>
            <span>{product.platform}</span>
            {product.release_year !== null && <span>{product.release_year}</span>}
          </div>

          <h1 className={styles.title}>{product.name}</h1>

          <p className={styles.desc}>{product.description}</p>

          <div className={styles.specs}>
            <div className={styles.spec}>
              <span className={styles.specLabel}>Gênero</span>
              <span className={styles.specValue}>{product.genre}</span>
            </div>
            <div className={styles.spec}>
              <span className={styles.specLabel}>Plataforma</span>
              <span className={styles.specValue}>{product.platform}</span>
            </div>
            <div className={styles.spec}>
              <span className={styles.specLabel}>Ano</span>
              <span className={styles.specValue}>{product.release_year ?? "—"}</span>
            </div>
            <div className={styles.spec}>
              <span className={styles.specLabel}>Moeda</span>
              <span className={styles.specValue}>BRL</span>
            </div>
          </div>

          <div className={styles.priceRow}>
            <span className={styles.price}>{currency(product.amount)}</span>
            <Link to={`/comprar/${product.id}`} className={styles.buyBtn}>
              Comprar por {currency(product.amount)}
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
