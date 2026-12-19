"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  BookOpen,
  Briefcase,
  Building2,
  Cpu,
  Database,
  FileText,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  Network,
  RefreshCw,
  Search,
  Settings,
  ShieldAlert,
  Sparkles,
  Sun,
  Upload,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { NotificationItem, SystemStatus } from "@/lib/types";
import { useAuth, useTheme } from "@/components/providers";
import { Badge, Input, Modal, cn } from "@/components/ui/primitives";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/customers", label: "Customers", icon: Building2 },
  { href: "/deals", label: "Deals", icon: Briefcase },
  { href: "/memory", label: "Deal Memory", icon: HistoryIconFallback },
  { href: "/upload", label: "Upload & Transcripts", icon: Upload },
  { href: "/chat", label: "Intelligence Chat", icon: MessageSquare },
  { href: "/learning", label: "Objection Learning", icon: GraduationCap },
  { href: "/briefing", label: "Pre-Call Briefing", icon: FileText },
  { href: "/risks", label: "Risk Advisor", icon: ShieldAlert },
  { href: "/recovery", label: "Deal Recovery", icon: RefreshCw },
  { href: "/simulator", label: "Meeting Simulator", icon: Sparkles },
  { href: "/stakeholders", label: "Stakeholders", icon: Network },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/settings", label: "Settings", icon: Settings },
];

function HistoryIconFallback({ className }: { className?: string }) {
  return <BookOpen className={className} />;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, logout } = useAuth();
  const { dark, toggleDark } = useTheme();
  const qc = useQueryClient();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const { data: sysStatus } = useQuery<SystemStatus>({
    queryKey: ["system-status"],
    queryFn: () => apiFetch("/system/status"),
    enabled: !!user,
  });

  const { data: notifications = [] } = useQuery<NotificationItem[]>({
    queryKey: ["notifications"],
    queryFn: () => apiFetch("/notifications"),
    enabled: !!user,
  });

  const { data: searchResults } = useQuery<{
    customers: { id: number; name: string; industry?: string }[];
    deals: { id: number; name: string; status: string; stage: string }[];
    interactions: { id: number; deal_id: number; date: string; source_name: string; snippet: string }[];
  }>({
    queryKey: ["global-search", searchQuery],
    queryFn: () => apiFetch(`/search?q=${encodeURIComponent(searchQuery)}`),
    enabled: !!user && searchOpen && searchQuery.trim().length >= 2,
  });

  const markRead = useMutation({
    mutationFn: (id: number) => apiFetch(`/notifications/${id}/read`, { method: "PATCH" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const markAllRead = useMutation({
    mutationFn: () => apiFetch("/notifications/read-all", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 dark:bg-slate-950">
        <div className="flex items-center gap-3 text-sm text-slate-600 dark:text-slate-300">
          <Activity className="h-5 w-5 animate-spin text-brand-500" />
          Loading DealMind AI workspace...
        </div>
      </div>
    );
  }

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="flex min-h-screen bg-slate-50 dark:bg-slate-950">
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/40 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        aria-label="Primary Navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform dark:border-slate-800 dark:bg-slate-900 lg:static lg:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5 dark:border-slate-800">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-500 text-white font-bold">
              DM
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-900 dark:text-white">DealMind AI</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">Deal Intelligence</div>
            </div>
          </Link>
          <button
            aria-label="Close navigation"
            className="lg:hidden rounded-lg p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            onClick={() => setMobileOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-brand-50 text-brand-700 dark:bg-brand-700/20 dark:text-blue-200"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-4 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <div className="font-medium text-slate-700 dark:text-slate-200">{user.name}</div>
          <div className="truncate">{user.email}</div>
          <div className="mt-1.5 flex items-center justify-between">
            <Badge tone="brand">{user.role}</Badge>
            <button
              onClick={logout}
              className="inline-flex items-center gap-1 text-slate-500 hover:text-rose-600 dark:hover:text-rose-400"
            >
              <LogOut className="h-3.5 w-3.5" /> Sign out
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur-sm dark:border-slate-800 dark:bg-slate-900/90 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              aria-label="Open menu"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>

            <button
              onClick={() => setSearchOpen(true)}
              className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-500 hover:border-slate-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Search deals, customers, memory...</span>
              <kbd className="hidden md:inline rounded bg-white px-1.5 py-0.5 text-[10px] border border-slate-200 dark:bg-slate-900 dark:border-slate-700">
                Ctrl+K
              </kbd>
            </button>
          </div>

          <div className="flex items-center gap-2 flex-wrap justify-end">
            {sysStatus?.demo_mode && <Badge tone="warning">Demo data</Badge>}
            <Badge tone={sysStatus?.ai_mode === "local-deterministic" ? "neutral" : "brand"}>
              <Cpu className="h-3 w-3" />
              {sysStatus?.ai_mode === "local-deterministic"
                ? "Local deterministic"
                : sysStatus?.ai_mode || "Loading..."}
            </Badge>
            <Badge tone={sysStatus?.vector_search_enabled ? "success" : "neutral"} className="hidden md:inline-flex">
              <Database className="h-3 w-3" />
              {sysStatus?.vector_search_enabled ? "pgvector" : "SQLite lexical"}
            </Badge>

            <button
              aria-label="Toggle dark mode"
              onClick={toggleDark}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <div className="relative">
              <button
                aria-label="Notifications"
                onClick={() => setNotifOpen((p) => !p)}
                className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-xl dark:border-slate-800 dark:bg-slate-900 z-50">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-semibold">Notifications ({unreadCount} unread)</span>
                    <button
                      onClick={() => markAllRead.mutate()}
                      className="text-xs text-brand-500 hover:underline"
                    >
                      Mark all read
                    </button>
                  </div>
                  <div className="max-h-72 overflow-y-auto space-y-2">
                    {notifications.length === 0 ? (
                      <p className="py-4 text-center text-xs text-slate-500">No notifications yet.</p>
                    ) : (
                      notifications.slice(0, 12).map((n) => (
                        <div
                          key={n.id}
                          className={cn(
                            "rounded-lg border p-2.5 text-xs",
                            n.is_read
                              ? "border-slate-100 bg-slate-50/50 text-slate-500 dark:border-slate-800 dark:bg-slate-950"
                              : "border-brand-100 bg-brand-50/40 text-slate-800 dark:border-brand-700/40 dark:bg-brand-700/10 dark:text-slate-100"
                          )}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <span className="font-medium flex items-center gap-1">
                              {n.severity === "high" && <AlertTriangle className="h-3.5 w-3.5 text-rose-500 shrink-0" />}
                              {n.title}
                            </span>
                            {!n.is_read && (
                              <button
                                onClick={() => markRead.mutate(n.id)}
                                className="text-[11px] text-brand-500 hover:underline shrink-0"
                              >
                                Read
                              </button>
                            )}
                          </div>
                          <p className="mt-1 text-[11px] opacity-80">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>

      {/* Global Search Modal */}
      <Modal open={searchOpen} onClose={() => setSearchOpen(false)} title="Global DealMind Search">
        <Input
          autoFocus
          placeholder="Type at least 2 characters (e.g. ABC, security, Globex)..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
        <div className="mt-4 max-h-80 overflow-y-auto space-y-4">
          {searchResults && (
            <>
              {searchResults.customers.length > 0 && (
                <div>
                  <h4 className="mb-1 text-xs font-semibold uppercase text-slate-400">Customers</h4>
                  {searchResults.customers.map((c) => (
                    <button
                      key={c.id}
                      onClick={() => {
                        setSearchOpen(false);
                        router.push(`/customers/${c.id}`);
                      }}
                      className="block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      {c.name} <span className="text-xs text-slate-400">{c.industry}</span>
                    </button>
                  ))}
                </div>
              )}
              {searchResults.deals.length > 0 && (
                <div>
                  <h4 className="mb-1 text-xs font-semibold uppercase text-slate-400">Deals</h4>
                  {searchResults.deals.map((d) => (
                    <button
                      key={d.id}
                      onClick={() => {
                        setSearchOpen(false);
                        router.push(`/deals/${d.id}`);
                      }}
                      className="block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      {d.name} <Badge tone="neutral">{d.status}</Badge>
                    </button>
                  ))}
                </div>
              )}
              {searchResults.interactions.length > 0 && (
                <div>
                  <h4 className="mb-1 text-xs font-semibold uppercase text-slate-400">Interactions</h4>
                  {searchResults.interactions.map((i) => (
                    <button
                      key={i.id}
                      onClick={() => {
                        setSearchOpen(false);
                        router.push(`/memory?deal_id=${i.deal_id}`);
                      }}
                      className="block w-full rounded-lg px-3 py-2 text-left text-xs hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      <div className="font-medium">
                        [{i.date} · {i.source_name}]
                      </div>
                      <div className="truncate text-slate-500">{i.snippet}</div>
                    </button>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </Modal>
    </div>
  );
}
