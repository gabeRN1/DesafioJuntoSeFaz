import { useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../shared/api/client";

const POLL_INTERVAL_MS = 5000;

export function usePayment(id: string | undefined) {
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ["payment", id],
    queryFn: ({ signal }) =>
      id ? api.getPayment(id, signal) : Promise.reject(new Error("Pedido sem identificador")),
    enabled: Boolean(id),
  });

  const pending = query.data?.status === "pending";
  const status = query.data?.status;
  const lastStatus = useRef(status);

  // Quando o status do pedido muda, o histórico também precisa mudar: a lista de
  // "Meus pedidos" é invalidada para não mostrar o estado velho.
  useEffect(() => {
    if (!status || status === lastStatus.current) return;
    lastStatus.current = status;
    void queryClient.invalidateQueries({ queryKey: ["payments"] });
  }, [status, queryClient]);

  useEffect(() => {
    if (!id || !pending) return;

    let timer: number | undefined;

    const schedule = () => {
      window.clearTimeout(timer);
      if (document.visibilityState !== "visible") return;
      timer = window.setTimeout(() => {
        void queryClient.invalidateQueries({ queryKey: ["payment", id] }).finally(schedule);
      }, POLL_INTERVAL_MS);
    };

    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") schedule();
    };

    schedule();
    document.addEventListener("visibilitychange", onVisibilityChange);

    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [id, pending, queryClient]);

  return query;
}
