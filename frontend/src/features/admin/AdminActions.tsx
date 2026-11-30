import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../shared/api/client";
import { errorMessage } from "../../shared/api/errors";
import type { PaymentDetail, PaymentMethod, PaymentStatus } from "../../shared/api/types";
import { Button } from "../../shared/ui/Button";
import styles from "./AdminActions.module.css";

type Action = "approve" | "cancel" | "refund";

interface ActionSpec {
  label: string;
  confirmLabel: string;
  variant: "primary" | "secondary" | "ghost";
  run: (id: string) => Promise<PaymentDetail>;
  question: string;
}

const ACTIONS: Record<Action, ActionSpec> = {
  approve: {
    label: "Aprovar",
    confirmLabel: "Confirmar aprovação",
    variant: "primary",
    run: api.approvePayment,
    question: "Baixar este pedido como recebido?",
  },
  cancel: {
    label: "Cancelar",
    confirmLabel: "Confirmar cancelamento",
    variant: "ghost",
    run: api.cancelPayment,
    question: "Cancelar esta cobrança no gateway?",
  },
  refund: {
    label: "Estornar",
    confirmLabel: "Confirmar estorno",
    variant: "secondary",
    run: api.refundPayment,
    question: "Devolver o valor ao cliente?",
  },
};

/** No Pix, a baixa manual é a simulação do pagamento pago (o gateway não processa o Pix
 *  no sandbox). O rótulo deixa isso explícito sem inventar ambiente. */
const APPROVE_BY_METHOD: Record<PaymentMethod, { label: string; confirmLabel: string; question: string }> = {
  pix: {
    label: "Simular Pix pago",
    confirmLabel: "Confirmar Pix pago",
    question: "Confirmar que o Pix foi pago?",
  },
  boleto: {
    label: "Confirmar boleto pago",
    confirmLabel: "Confirmar pagamento",
    question: "Confirmar que o boleto foi pago?",
  },
};

function actionsFor(status: PaymentStatus): Action[] {
  if (status === "pending") return ["approve", "cancel"];
  if (status === "approved") return ["refund"];
  return [];
}

interface AdminActionsProps {
  paymentId: string;
  status: PaymentStatus;
  method?: PaymentMethod;
}

/**
 * Ações de operação sobre uma cobrança. O botão é o pedido: quem autoriza é o servidor,
 * que recusa a operação se a conta não for de operação.
 */
export function AdminActions({ paymentId, status, method }: AdminActionsProps) {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState<Action | null>(null);

  const mutation = useMutation({
    mutationFn: ({ action }: { action: Action }) => ACTIONS[action].run(paymentId),
    onSuccess: () => {
      setConfirming(null);
      void queryClient.invalidateQueries({ queryKey: ["payment", paymentId] });
      void queryClient.invalidateQueries({ queryKey: ["admin-payments"] });
      void queryClient.invalidateQueries({ queryKey: ["payments"] });
    },
    onError: () => setConfirming(null),
  });

  const actions = actionsFor(status);

  if (actions.length === 0) {
    return <span className={styles.nothing}>Sem ação disponível</span>;
  }

  const labelFor = (action: Action): ActionSpec => {
    const spec = ACTIONS[action];
    if (action !== "approve" || !method) return spec;
    const byMethod = APPROVE_BY_METHOD[method];
    return { ...spec, ...byMethod };
  };

  return (
    <div className={styles.actions}>
      <p className={styles.question}>
        {confirming ? labelFor(confirming).question : "Operação"}
      </p>
      <div className={styles.buttons}>
        {actions.map((action) => {
          const spec = labelFor(action);
          const isConfirming = confirming === action;
          return (
            <Button
              key={action}
              size="sm"
              variant={spec.variant}
              disabled={mutation.isPending}
              onClick={() => {
                if (!isConfirming) {
                  setConfirming(action);
                  return;
                }
                mutation.mutate({ action });
              }}
            >
              {mutation.isPending && isConfirming
                ? "Working..."
                : isConfirming
                  ? spec.confirmLabel
                  : spec.label}
            </Button>
          );
        })}
      </div>
      {mutation.isError && (
        <p className={styles.error} role="alert">
          {errorMessage(mutation.error)}
        </p>
      )}
    </div>
  );
}
