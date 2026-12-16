// src/context/AuthContext.tsx
import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { authService } from "../api/services";
import { refreshAccessToken, setSessionExpiredHandler } from "../api/session";
import { setAccessToken } from "../api/token";
import type { User } from "../types";
import { AuthContext } from "./useAuth";
import { useNotify } from "../components/toast/notify";
// interface AuthContextType {
//   user: User | null;
//   isLoading: boolean;
//   login: (accessToken: string) => Promise<void>;
//   logout: () => Promise<void>;
// }

// const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const notify = useNotify();

  const fetchUser = useCallback(async () => {
    const { data } = await authService.me();
    setUser(data);
  }, []);

  // The access token lives in memory, so every page load starts without one.
  // Try to restore the session from the httpOnly refresh cookie.
  useEffect(() => {
    localStorage.removeItem("token"); // leftover from the old localStorage-based auth
    let cancelled = false;

    (async () => {
      try {
        await refreshAccessToken();
        await fetchUser();
      } catch {
        setUser(null); // no valid session: the user is simply not logged in
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [fetchUser]);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      setUser(null);
      notify.error("Your session has expired. Please sign in again.");
    });
    return () => setSessionExpiredHandler(null);
  }, [notify]);

  // The axios interceptor reports a failed refresh (session expired or revoked).
  useEffect(() => {
    setSessionExpiredHandler(() => setUser(null));
    return () => setSessionExpiredHandler(null);
  }, []);

  const login = async (accessToken: string) => {
    setAccessToken(accessToken);
    await fetchUser();
  };

  const logout = async () => {
    try {
      await authService.logout(); // revokes the session on the server
    } catch {
      // Even if the server is unreachable, drop the local state.
    }
    setAccessToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, isLoading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

// export const useAuth = () => {
//   const context = useContext(AuthContext);
//   if (!context) throw new Error("useAuth must be used within AuthProvider");
//   return context;
// };
