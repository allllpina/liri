import { createContext, useContext } from "react";

export interface Notify {
  success: (message: string) => void;
  error: (message: string) => void;
  /** Show the user-facing message of a failed request (and log the details). */
  fromError: (error: unknown, fallback: string) => void;
}

export const ToastContext = createContext<Notify | undefined>(undefined);

export function useNotify(): Notify {
  const notify = useContext(ToastContext);
  if (!notify) throw new Error("useNotify must be used within ToastProvider");
  return notify;
}
