import { useCallback, useEffect, useMemo, useRef, type ReactNode } from "react";
import { userSocket, type JobUpdatedMessage } from "../api/socket";
import { JobEventsContext } from "./jobEvents";

/** One user socket for the whole signed-in area. Mount it only while the user is
 *  signed in: leaving (logout) closes the connection. */
export function JobEventsProvider({ children }: { children: ReactNode }) {
  const handlers = useRef(new Set<(event: JobUpdatedMessage) => void>());

  useEffect(() => {
    const socket = userSocket();
    void socket.connect();
    const stopListening = socket.onMessage((message) => {
      if (message.type === "job_updated") {
        handlers.current.forEach((handler) => handler(message));
      }
    });
    return () => {
      stopListening();
      socket.disconnect();
    };
  }, []);

  const subscribe = useCallback(
    (handler: (event: JobUpdatedMessage) => void) => {
      handlers.current.add(handler);
      return () => {
        handlers.current.delete(handler);
      };
    },
    [],
  );
  const value = useMemo(() => ({ subscribe }), [subscribe]);

  return (
    <JobEventsContext.Provider value={value}>
      {children}
    </JobEventsContext.Provider>
  );
}
