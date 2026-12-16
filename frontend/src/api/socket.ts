import { refreshAccessToken } from "./session";
import { getAccessToken, isTokenExpired } from "./token";

// Same origin by default (see the gateway); VITE_API_BASE_URL is an optional override.
const WS_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || window.location.origin
).replace(/^http/, "ws"); // http -> ws, https -> wss

const RECONNECT_DELAY_MS = 3000;
const POLICY_VIOLATION = 1008; // the server's answer to a bad token or no access

export interface WSMessage {
  operation: "create" | "edit" | "delete" | "move";
  category: "projects" | "pages" | "boards" | "tasks";
  content: unknown;
}

type MessageHandler = (message: WSMessage) => void;

export class SocketService {
  private readonly projectId: string;
  private socket: WebSocket | null = null;
  private handlers: MessageHandler[] = [];
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private isIntentionalClose = false;
  private connecting = false;
  private rejectedOnce = false;

  constructor(projectId: string) {
    this.projectId = projectId;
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
    const socket = new WebSocket(
      `${WS_BASE_URL}/api/v1/ws/projects/${this.projectId}`,
    );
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

      this.handlers.forEach((handler) => handler(parsed as WSMessage));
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

  public onMessage(handler: MessageHandler): () => void {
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
