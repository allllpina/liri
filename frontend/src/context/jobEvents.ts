import { createContext, useContext, useEffect, useRef } from "react";
import type { JobUpdatedMessage } from "../api/socket";

type Handler = (event: JobUpdatedMessage) => void;

export interface JobEvents {
  /** Registers a handler; returns the function that removes it. */
  subscribe: (handler: Handler) => () => void;
}

export const JobEventsContext = createContext<JobEvents | undefined>(undefined);

/** Calls `handler` for every job update of the signed-in user. */
export function useJobEvents(handler: Handler): void {
  const events = useContext(JobEventsContext);
  if (!events)
    throw new Error("useJobEvents must be used within JobEventsProvider");

  // The latest handler is called without re-subscribing on every render.
  const latest = useRef(handler);
  useEffect(() => {
    latest.current = handler;
  });

  useEffect(() => events.subscribe((event) => latest.current(event)), [events]);
}
