import { refreshAccessToken } from "./session";
import { getAccessToken, isTokenExpired } from "./token";
import type { JobStatus } from "../types";

// Same origin by default (see the gateway); VITE_API_BASE_URL is an optional override.
const WS_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || window.location.origin
).replace(/^http/, "ws"); // http -> ws, https -> wss

const RECONNECT_DELAY_MS = 3000;
const POLICY_VIOLATION = 1008; // the server's answer to a bad token or no access

/** A change somebody made in a project (the project socket). */
export interface WSMessage {
  operation: "create" | "edit" | "delete" | "move";
  category: "projects" | "pages" | "boards" | "tasks";
  content: unknown;
}

/** A background job changed state (the user socket). The result is not in the
 *  message: read it with jobService.get(job_id). */
export interface JobUpdatedMessage {
  type: "job_updated";
  job_id: string;
  status: JobStatus;
  progress: number;
  project_id: string | null;
  error: string | null;
}

export class SocketService<T> {
  private readonly path: string;
  private socket: WebSocket | null = null;
  private handlers: ((message: T) => void)[] = [];
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private isIntentionalClose = false;
  private connecting = false;
  private rejectedOnce = false;

  constructor(path: string) {
    this.path = path;
  }

  public async connect(forceRefresh = false): Promise<void> {
    if (this.connecting) return;
    this.connecting = true;
    try {
      // The access token lives only 15 minutes; after a long pause get a fresh one.
      let token = getAccessToken();
      if (forceRefresh || !token || isTokenExpired(token)) {
        token = await refreshAccessToken();
      }
      this.open(token);
    } catch {
      // No valid session: the axios layer already signs the user out. Do not retry.
    } finally {
      this.connecting = false;
    }
  }

  private open(token: string): void {
    const socket = new WebSocket(`${WS_BASE_URL}/api/v1${this.path}`);
    this.socket = socket;

    // The token travels in the FIRST message, never in the URL: URLs end up in
    // browser history, proxy logs and monitoring tools.
    socket.onopen = () => socket.send(JSON.stringify({ type: "auth", token }));

    socket.onmessage = (event: MessageEvent<string>) => {
      const parsed: unknown = JSON.parse(event.data);
      if (typeof parsed !== "object" || parsed === null) return;

      const record = parsed as Record<string, unknown>;
      if (record.type === "ready") {
        this.rejectedOnce = false; // the server accepted us
        return;
      }

      this.handlers.forEach((handler) => handler(parsed as T));
    };

    socket.onclose = (event: CloseEvent) => {
      if (this.isIntentionalClose) return;

      let forceRefresh = false;
      if (event.code === POLICY_VIOLATION) {
        // Rejected: most likely the token expired in between. Try once with a
        // fresh one; a second rejection in a row means no access, so give up.
        if (this.rejectedOnce) return;
        this.rejectedOnce = true;
        forceRefresh = true;
      }
      this.reconnectTimer = setTimeout(
        () => void this.connect(forceRefresh),
        RECONNECT_DELAY_MS,
      );
    };
  }

  public onMessage(handler: (message: T) => void): () => void {
    this.handlers.push(handler);
    return () => {
      this.handlers = this.handlers.filter((h) => h !== handler);
    };
  }

  public disconnect(): void {
    this.isIntentionalClose = true;
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    this.socket?.close();
  }
}

/** Live changes inside one project. */
export const projectSocket = (projectId: string) =>
  new SocketService<WSMessage>(`/ws/projects/${projectId}`);

/** Events that belong to the signed-in user, not to a project (job updates). */
export const userSocket = () =>
  new SocketService<JobUpdatedMessage>("/ws/user");
