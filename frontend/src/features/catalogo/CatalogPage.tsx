import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../shared/api/client";
import { errorMessage } from "../../shared/api/errors";
import { currency } from "../../shared/lib/format";
import { Cover } from "../../shared/ui/Cover";
import { Select } from "../../shared/ui/Select";
import { EmptyState, ErrorState, PageSkeleton } from "../../shared/ui/Skeletons";
import styles from "./CatalogPage.module.css";

type Order = "nome" | "menor-preco" | "maior-preco" | "mais-novo";

const ORDER_OPTIONS: { value: Order; label: string }[] = [
  { value: "nome", label: "Nome (A–Z)" },
  { value: "menor-preco", label: "Menor preço" },
  { value: "maior-preco", label: "Maior preço" },
  { value: "mais-novo", label: "Mais novo" },
];

const ORDER_SET = new Set<string>(ORDER_OPTIONS.map((o) => o.value));


export function CatalogPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const q = searchParams.get("q") ?? "";
  const genero = searchParams.get("genero") ?? "";
  const ordemParam = searchParams.get("ordem") ?? "nome";
  const ordem: Order = ORDER_SET.has(ordemParam) ? (ordemParam as Order) : "nome";

  const productsQuery = useQuery({
    queryKey: ["products"],
    queryFn: ({ signal }) => api.getProducts(signal),
  });

  const updateParam = (key: string, value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) {
      next.set(key, value);
    } else {
      next.delete(key);
    }
    setSearchParams(next, { replace: true });
  };

  const products = productsQuery.data ?? [];
  const genres = [...new Set(products.map((p) => p.genre))].sort((a, b) => a.localeCompare(b, "pt-BR"));

  const filtered = products
    .filter((p) => (!q || p.name.toLowerCase().includes(q.toLowerCase())) && (!genero || p.genre === genero))
    .sort((a, b) => {
      switch (ordem) {
        case "menor-preco":
          return a.amount - b.amount;
        case "maior-preco":
          return b.amount - a.amount;
        case "mais-novo":
          return (b.release_year ?? 0) - (a.release_year ?? 0);
        default:
          return a.name.localeCompare(b.name, "pt-BR");
      }
    });

  const featured = filtered[0];
  const rest = filtered.slice(1);
  const hasFilters = Boolean(q || genero);

  const content = () => {
    if (productsQuery.isLoading) {
      return <PageSkeleton />;
    }
    if (productsQuery.isError) {
      return <ErrorState message={errorMessage(productsQuery.error)} onRetry={() => void productsQuery.refetch()} />;
    }
    if (filtered.length === 0) {
      return (
        <EmptyState
          message={hasFilters ? "Nenhum jogo com esse filtro. Tente outro." : "O catálogo está vazio por enquanto."}
          action={
            hasFilters ? (
              <button
                type="button"
                onClick={() => setSearchParams(new URLSearchParams(), { replace: true })}
                style={{
                  fontFamily: "var(--font-mono)",
                  background: "var(--ink)",
                  color: "var(--paper)",
                  border: "1.5px solid var(--ink)",
                  borderRadius: "var(--radius)",
                  padding: "var(--sp-2) var(--sp-4)",
                }}
              >
                Limpar filtros
              </button>
            ) : undefined
          }
        />
      );
    }
    return (
      <>
        {featured && (
          <article className={styles.featured}>
            <Link to={`/jogo/${featured.id}`} aria-label={`Abrir ${featured.name}`} style={{ display: "block", color: "inherit", textDecoration: "none" }}>
              <Cover
                name={featured.name}
                genre={featured.genre}
                coverUrl={featured.cover_url}
                className={styles.cover}
                eager
              />
            </Link>
            <div className={styles.featuredBody}>
              <div>
                <div className={styles.kicker}>Nº {String(1).padStart(3, "0")} · em destaque</div>
                <h2 className={styles.featuredTitle}>{featured.name}</h2>
              </div>
              <p className={styles.featuredDesc}>{featured.description}</p>
              <div className={styles.meta}>
                <span>{featured.genre}</span>
                <span>{featured.platform}</span>
                {featured.release_year !== null && <span>{featured.release_year}</span>}
              </div>
              <div className={styles.price}>{currency(featured.amount)}</div>
              <Link to={`/jogo/${featured.id}`} className={styles.cta}>
                Ver jogo
              </Link>
            </div>
          </article>
        )}
        {rest.length > 0 && (
          <div className={styles.grid}>
            {rest.map((product, i) => (
              <article
                key={product.id}
                className={styles.card}
                style={{ animationDelay: `${i * 40}ms` }}
              >
                <Link to={`/jogo/${product.id}`} aria-label={`Abrir ${product.name}`} style={{ display: "block", color: "inherit", textDecoration: "none" }}>
                  <Cover
                    name={product.name}
                    genre={product.genre}
                    coverUrl={product.cover_url}
                    className={styles.cover}
                  />
                </Link>
                <div className={styles.cardHead}>
                  <span>Nº {String(i + 2).padStart(3, "0")}</span>
                  <span>{product.genre}</span>
                </div>
                <h3 className={styles.cardTitle}>{product.name}</h3>
                <p className={styles.cardDesc}>{product.description}</p>
                <div className={styles.cardFoot}>
                  <span className={styles.cardPrice}>{currency(product.amount)}</span>
                  <Link to={`/jogo/${product.id}`} className={styles.cardLink}>
                    Ver jogo
                  </Link>
                </div>
              </article>
            ))}
          </div>
        )}
      </>
    );
  };

  return (
    <div className={styles.page}>
      <div className={styles.titleRow}>
        <div>
          <div className={styles.kicker}>Catálogo de jogos para PC</div>
          <h1 className={styles.title}>Jogos no cartucho.</h1>
        </div>
        <span className={styles.count}>
          {filtered.length} {filtered.length === 1 ? "jogo" : "jogos"}
          {hasFilters ? " encontrados" : ""}
        </span>
      </div>

      <div className={styles.filters}>
        <div className={styles.search}>
          <label className={styles.fieldLabel} htmlFor="q">
            Buscar por nome
          </label>
          <input
            id="q"
            className={styles.searchInput}
            value={q}
            onChange={(e) => updateParam("q", e.target.value)}
            placeholder="Digite o nome do jogo"
            type="search"
          />
        </div>
        <div className={styles.filterGroup}>
          <Select
            label="Gênero"
            id="genero"
            value={genero}
            onChange={(e) => updateParam("genero", e.target.value)}
            options={[
              { value: "", label: "Todos" },
              ...genres.map((genre) => ({ value: genre, label: genre })),
            ]}
          />
          <Select
            label="Ordenar"
            id="ordem"
            value={ordem}
            onChange={(e) => updateParam("ordem", e.target.value)}
            options={ORDER_OPTIONS.map((option) => ({ value: option.value, label: option.label }))}
          />
        </div>
      </div>

      {content()}
    </div>
  );
}