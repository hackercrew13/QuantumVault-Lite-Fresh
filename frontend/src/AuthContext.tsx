import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useLocation } from "react-router-dom";
import { apiRequest, ApiError, setCsrfToken } from "./api";
import {
  AuthContext,
  type Credentials,
  type User,
} from "./authState";

export function AuthProvider({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const [user, setUser] = useState<User | null>(null);
  const [sessionChecked, setSessionChecked] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isPublicPath = pathname === "/" || pathname === "/login" || pathname === "/register";
  const loading = !isPublicPath && !user && !sessionChecked;

  useEffect(() => {
    if (
      isPublicPath ||
      user ||
      sessionChecked
    ) {
      return;
    }

    let active = true;
    apiRequest<User>("/auth/me")
      .then((current) => {
        if (active) {
          setUser(current);
          setError(null);
        }
      })
      .catch((requestError: unknown) => {
        if (!active) return;
        if (requestError instanceof ApiError && requestError.status === 401) {
          setUser(null);
          setError(null);
        } else {
          setUser(null);
          setError(
            requestError instanceof Error
              ? requestError.message
              : "Unable to validate the authentication session.",
          );
        }
      })
      .finally(() => {
        if (active) setSessionChecked(true);
      });
    return () => {
      active = false;
    };
  }, [isPublicPath, pathname, sessionChecked, user]);

  const authenticate = useCallback(
    async (path: "/auth/login" | "/auth/register", data: Credentials) => {
      const response = await apiRequest<User & { csrf_token: string }>(path, {
        method: "POST",
        body: JSON.stringify(data),
      });
      setCsrfToken(response.csrf_token);
      setUser(response);
      setSessionChecked(true);
      setError(null);
    },
    [],
  );

  const logout = useCallback(async () => {
    try {
      await apiRequest<{ status: string }>("/auth/logout", { method: "POST" });
      setCsrfToken(null);
      setUser(null);
      setSessionChecked(true);
      setError(null);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Unable to sign out; the server did not confirm the request.",
      );
    }
  }, []);

  const value = useMemo(
    () => ({ user, loading, error, authenticate, logout }),
    [user, loading, error, authenticate, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
