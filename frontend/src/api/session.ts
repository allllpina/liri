import axios from "axios";
import { setAccessToken } from "./token";

const baseURL = import.meta.env.VITE_API_BASE_URL ?? "";

let inFlight: Promise<string> | null = null;

/**
 * Exchange the httpOnly refresh cookie for a new access token.
 * Single-flight: concurrent callers share one request, because the server
 * rotates the refresh token on every call and a second parallel call with the
 * same cookie would be rejected.
 * Uses plain axios (not the `api` instance) so it bypasses our interceptors.
 */
export function refreshAccessToken(): Promise<string> {
  if (!inFlight) {
    inFlight = axios
      .post<{ access_token: string }>(`${baseURL}/auth/refresh`, null, {
        withCredentials: true,
      })
      .then(({ data }) => {
        setAccessToken(data.access_token);
        return data.access_token;
      })
      .catch((error) => {
        setAccessToken(null);
        throw error;
      })
      .finally(() => {
        inFlight = null;
      });
  }
  return inFlight;
}

// AuthContext registers a callback here so the axios layer can tell the UI
// that the session is gone (refresh failed) without importing React code.
let onSessionExpired: (() => void) | null = null;

export const setSessionExpiredHandler = (
  handler: (() => void) | null,
): void => {
  onSessionExpired = handler;
};

export const notifySessionExpired = (): void => onSessionExpired?.();
