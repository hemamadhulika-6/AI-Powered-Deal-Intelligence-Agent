"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { User } from "@/lib/types";
import { CheckCircle2, AlertTriangle, Info, X } from "lucide-react";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

interface ThemeContextValue {
  dark: boolean;
  toggleDark: () => void;
}

const ThemeContext = createContext<ThemeContextValue>({ dark: false, toggleDark: () => {} });

interface ToastItem {
  id: number;
  title: string;
  tone: "success" | "error" | "info";
}

interface ToastContextValue {
  toast: (title: string, tone?: "success" | "error" | "info") => void;
}

const ToastContext = createContext<ToastContextValue>({ toast: () => {} });

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: 1, staleTime: 10_000, refetchOnWindowFocus: false },
        },
      })
  );

  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [dark, setDark] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const router = useRouter();
  const pathname = usePathname();

  const toast = useCallback((title: string, tone: "success" | "error" | "info" = "info") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, title, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4000);
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const res = await fetch("/api/auth/me", { credentials: "include" });
      if (res.ok) {
        const data = await res.json();
        setUser(data.user);
      } else {
        setUser(null);
      }
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("dm_theme") : null;
    const isDark = saved === "dark";
    setDark(isDark);
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark", isDark);
    }
  }, []);

  useEffect(() => {
    if (!loading && !user && pathname !== "/login") {
      router.replace("/login");
    }
  }, [loading, user, pathname, router]);

  const toggleDark = () => {
    setDark((prev) => {
      const next = !prev;
      localStorage.setItem("dm_theme", next ? "dark" : "light");
      document.documentElement.classList.toggle("dark", next);
      return next;
    });
  };

  const login = async (email: string, password: string) => {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
      credentials: "include",
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data?.error?.message || "Invalid email or password");
    }
    setUser(data.user);
    queryClient.clear();
    router.replace("/");
  };

  const logout = async () => {
    await fetch("/api/auth/logout", { method: "POST", credentials: "include" });
    setUser(null);
    queryClient.clear();
    router.replace("/login");
  };

  return (
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider value={{ user, loading, login, logout, refreshUser }}>
        <ThemeContext.Provider value={{ dark, toggleDark }}>
          <ToastContext.Provider value={{ toast }}>
            {children}
            <div
              aria-live="polite"
              className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm"
            >
              {toasts.map((t) => (
                <div
                  key={t.id}
                  className={`flex items-center gap-2.5 rounded-lg border px-4 py-3 text-sm shadow-lg transition-all ${
                    t.tone === "error"
                      ? "border-rose-200 bg-rose-50 text-rose-900 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-100"
                      : t.tone === "success"
                        ? "border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-100"
                        : "border-slate-200 bg-white text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                  }`}
                >
                  {t.tone === "success" && <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />}
                  {t.tone === "error" && <AlertTriangle className="h-4 w-4 text-rose-600 shrink-0" />}
                  {t.tone === "info" && <Info className="h-4 w-4 text-brand-500 shrink-0" />}
                  <span className="flex-1">{t.title}</span>
                  <button
                    aria-label="Dismiss notification"
                    onClick={() => setToasts((prev) => prev.filter((x) => x.id !== t.id))}
                    className="opacity-60 hover:opacity-100"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </ToastContext.Provider>
        </ThemeContext.Provider>
      </AuthContext.Provider>
    </QueryClientProvider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside Providers");
  return ctx;
}

export function useTheme() {
  return useContext(ThemeContext);
}

export function useToast() {
  return useContext(ToastContext);
}
