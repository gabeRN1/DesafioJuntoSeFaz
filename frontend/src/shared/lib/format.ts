const BRL = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export function currency(cents: number): string {
  return BRL.format(cents / 100);
}

export function dateIso(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleDateString("pt-BR", { day: "2-digit", month: "short", year: "numeric" });
}

export function dateTimeIso(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
