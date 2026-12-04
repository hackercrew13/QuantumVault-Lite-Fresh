import { createContext, useContext } from "react";

export type User = {
  id: string;
  email: string;
  name: string;
  created_at: string;
};

export type Credentials = { name?: string; email: string; password: string };
export type AuthContextValue = {
  user: User | null;
  loading: boolean;
  error: string | null;
  authenticate: (path: "/auth/login" | "/auth/register", data: Credentials) => Promise<void>;
  logout: () => Promise<void>;
};

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
