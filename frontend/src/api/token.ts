// The access token lives in memory only, never in localStorage: a page reload
// clears it, and the session is restored from the httpOnly refresh cookie.
let accessToken: string | null = null;

export const getAccessToken = (): string | null => accessToken;

export const setAccessToken = (token: string | null): void => {
  accessToken = token;
};

/** Client-side convenience check (not a security check): is the JWT expired or about to be? */
export function isTokenExpired(token: string, skewSeconds = 30): boolean {
  try {
    const payload = JSON.parse(
      atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")),
    );
    return (
      typeof payload.exp !== "number" ||
      payload.exp - skewSeconds <= Date.now() / 1000
    );
  } catch {
    return true;
  }
}
