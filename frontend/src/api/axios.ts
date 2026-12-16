// src/api/axios.ts
import axios, {
  type AxiosError,
  type AxiosInstance,
  type InternalAxiosRequestConfig,
} from "axios";
import { notifySessionExpired, refreshAccessToken } from "./session";
import { getAccessToken } from "./token";

const url = import.meta.env.VITE_API_BASE_URL ?? "";

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

// A 401 on these means "wrong credentials / no session", not "expired token".
const NO_REFRESH_URLS = [
  "/auth/token",
  "/auth/register",
  "/auth/refresh",
  "/auth/logout",
];

function createClient(baseURL: string): AxiosInstance {
  const client = axios.create({
    baseURL,
    withCredentials: true, // send the httpOnly refresh cookie to /auth/*
    headers: { "Content-Type": "application/json" },
  });

  client.interceptors.request.use((config) => {
    const token = getAccessToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  });

  client.interceptors.response.use(
    (response) => response,
    async (error: AxiosError) => {
      const original = error.config as RetriableConfig | undefined;

      if (
        error.response?.status !== 401 ||
        !original ||
        original._retried ||
        NO_REFRESH_URLS.some((prefix) => original.url?.startsWith(prefix))
      ) {
        return Promise.reject(error);
      }

      original._retried = true; // never loop: one refresh attempt per request
      try {
        const token = await refreshAccessToken();
        original.headers.Authorization = `Bearer ${token}`;
        return client(original);
      } catch {
        notifySessionExpired();
        return Promise.reject(error);
      }
    },
  );

  return client;
}

/** Auth endpoints live under /auth/* */
export const api = createClient(url);

/** The projects API lives under /api/v1/* */
export const projectsApi = createClient(`${url}/api/v1`);
