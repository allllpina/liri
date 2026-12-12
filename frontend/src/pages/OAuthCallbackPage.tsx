import { Navigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";

// Google sends the user here after the backend has set the refresh cookie.
// AuthProvider already restores the session from that cookie on page load,
// so this page only waits for it and routes the user on.
export default function OAuthCallbackPage() {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        Signing you in...
      </div>
    );
  }
  return <Navigate to={user ? "/" : "/login"} replace />;
}
