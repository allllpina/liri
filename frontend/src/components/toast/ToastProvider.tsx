import { useCallback, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { errorMessage } from "../../api/errors";
import { ToastContext } from "./notify";
import type { Notify } from "./notify";

type Kind = "success" | "error";
interface Toast {
  id: number;
  kind: Kind;
  message: string;
}

const DISMISS_AFTER_MS = 5000;
const MAX_VISIBLE = 4;

export default function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(0);

  const dismiss = useCallback((id: number) => {
    setToasts((all) => all.filter((toast) => toast.id !== id));
  }, []);

  const push = useCallback(
    (kind: Kind, message: string) => {
      const id = nextId.current++;
      setToasts((all) => [
        ...all.slice(-(MAX_VISIBLE - 1)),
        { id, kind, message },
      ]);
      window.setTimeout(() => dismiss(id), DISMISS_AFTER_MS);
    },
    [dismiss],
  );

  const notify = useMemo<Notify>(
    () => ({
      success: (message) => push("success", message),
      error: (message) => push("error", message),
      fromError: (error, fallback) => {
        console.error(error);
        push("error", errorMessage(error, fallback));
      },
    }),
    [push],
  );

  return (
    <ToastContext.Provider value={notify}>
      {children}
      <div
        className="fixed bottom-4 right-4 z-[60] flex flex-col gap-2"
        aria-live="polite"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className={`flex items-start gap-3 rounded-lg px-4 py-3 text-sm shadow-lg max-w-sm ${
              toast.kind === "error"
                ? "bg-red-50 text-red-700 border border-red-200"
                : "bg-green-50 text-green-700 border border-green-200"
            }`}
          >
            <span className="flex-1">{toast.message}</span>
            <button
              type="button"
              aria-label="Dismiss"
              onClick={() => dismiss(toast.id)}
              className="opacity-60 hover:opacity-100"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
