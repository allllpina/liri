import { isAxiosError } from "axios";

/**
 * What to tell the user about a failed request. Server details are shown only
 * where they are written for people (400/409); for the rest we use plain,
 * consistent wording instead of technical messages.
 */
export function errorMessage(
  error: unknown,
  fallback = "Something went wrong",
): string {
  if (!isAxiosError(error)) return fallback;
  if (!error.response) return "Cannot reach the server. Check your connection.";

  const { status, data } = error.response;
  if (status === 403) return "You don't have permission to do that.";
  if (status === 404) return "That item no longer exists.";
  if (status === 429)
    // Our own limits (a daily quota, one analysis at a time) explain themselves;
    // other 429s carry no "detail" and get the plain wording.
    return typeof data?.detail === "string"
      ? data.detail
      : "Too many requests. Please wait a moment.";
  if (status >= 500)
    return "Something went wrong on our side. Please try again.";
  if (
    (status === 400 || status === 409 || status === 413) &&
    typeof data?.detail === "string"
  ) {
    return data.detail;
  }
  return fallback;
}

export function errorStatus(error: unknown): number | undefined {
  return isAxiosError(error) ? error.response?.status : undefined;
}
