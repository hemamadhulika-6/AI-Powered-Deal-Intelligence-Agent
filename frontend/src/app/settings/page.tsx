"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Database, Cpu, Shield, Sun, Moon } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { SystemStatus } from "@/lib/types";
import { useAuth, useTheme, useToast } from "@/components/providers";
import { Badge, Button, Card, PageHeader, Select } from "@/components/ui/primitives";

export default function SettingsPage() {
  const { user } = useAuth();
  const { dark, toggleDark } = useTheme();
  const { toast } = useToast();
  const qc = useQueryClient();
  const isAdmin = user?.role === "admin";
  const [providerTestResult, setProviderTestResult] = useState<string | null>(null);

  const { data: status } = useQuery<SystemStatus>({
    queryKey: ["system-status"],
    queryFn: () => apiFetch("/system/status"),
  });

  const { data: users = [] } = useQuery<any[]>({
    queryKey: ["admin-users"],
    queryFn: () => apiFetch("/users"),
    enabled: isAdmin,
  });

  const { data: auditLogs = [] } = useQuery<any[]>({
    queryKey: ["admin-audit"],
    queryFn: () => apiFetch("/audit"),
    enabled: isAdmin,
  });

  const testProviderMut = useMutation({
    mutationFn: () => apiFetch<any>("/system/test-provider", { method: "POST" }),
    onSuccess: (res) => {
      setProviderTestResult(res.message);
      toast(res.message, res.ok ? "success" : "error");
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  const roleMut = useMutation({
    mutationFn: ({ id, role }: { id: number; role: string }) =>
      apiFetch(`/users/${id}`, { method: "PATCH", body: JSON.stringify({ role }) }),
    onSuccess: () => {
      toast("User role updated", "success");
      qc.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings & System Diagnostics"
        description="Inspect AI provider mode, database & vector search status, theme, user roles, and audit logs."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <Cpu className="h-4 w-4 text-brand-500" /> AI Provider & Mode
            </h2>
            <Badge tone={status?.ai_mode === "local-deterministic" ? "neutral" : "brand"}>
              {status?.ai_mode || "Loading..."}
            </Badge>
          </div>
          <div className="text-xs space-y-1 text-slate-600 dark:text-slate-300">
            <div>Configured Provider: <strong>{status?.ai_provider_configured}</strong></div>
            <div>Active Model: <strong>{status?.model_name}</strong></div>
            <div>Embedding Model: <strong>{status?.embedding_model}</strong> (dim={status?.embedding_dim})</div>
            <div>External Credentials Configured: <strong>{status?.external_provider_ready ? "Yes" : "No"}</strong></div>
          </div>
          <Button
            size="sm"
            variant="secondary"
            disabled={testProviderMut.isPending}
            onClick={() => testProviderMut.mutate()}
          >
            Test AI Connection
          </Button>
          {providerTestResult && (
            <div className="rounded-lg bg-slate-50 p-2.5 text-xs dark:bg-slate-800 flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
              <span>{providerTestResult}</span>
            </div>
          )}
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <Database className="h-4 w-4 text-brand-500" /> Database & Vector Search
            </h2>
            <Badge tone={status?.vector_search_enabled ? "success" : "warning"}>
              {status?.vector_search_enabled ? "pgvector Enabled" : "SQLite Fallback"}
            </Badge>
          </div>
          <p className="text-xs font-medium text-slate-700 dark:text-slate-200">
            {status?.vector_status_message}
          </p>
          <div className="text-xs text-slate-500">
            Backend: {status?.database_backend} · Retrieval: {status?.retrieval_mode}
          </div>

          <div className="border-t border-slate-100 pt-3 flex items-center justify-between dark:border-slate-800">
            <span className="text-xs font-medium">Appearance Theme</span>
            <Button size="sm" variant="secondary" onClick={toggleDark}>
              {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              {dark ? "Switch to Light" : "Switch to Dark"}
            </Button>
          </div>
        </Card>
      </div>

      {isAdmin && (
        <>
          <Card className="overflow-x-auto p-0">
            <div className="border-b border-slate-200 px-5 py-3 dark:border-slate-800 flex items-center gap-2">
              <Shield className="h-4 w-4 text-brand-500" />
              <h2 className="text-sm font-semibold">User & Role Management (Admin)</h2>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase dark:bg-slate-950">
                <tr>
                  <th className="px-4 py-2.5">Name</th>
                  <th className="px-4 py-2.5">Email</th>
                  <th className="px-4 py-2.5">Role</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-2.5 font-medium">{u.name}</td>
                    <td className="px-4 py-2.5 font-mono">{u.email}</td>
                    <td className="px-4 py-2.5">
                      <Select
                        aria-label={`Role for ${u.email}`}
                        value={u.role}
                        onChange={(e) => roleMut.mutate({ id: u.id, role: e.target.value })}
                      >
                        <option value="admin">admin</option>
                        <option value="manager">manager</option>
                        <option value="sales_rep">sales_rep</option>
                        <option value="viewer">viewer</option>
                      </Select>
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge tone={u.is_active ? "success" : "danger"}>{u.is_active ? "Active" : "Disabled"}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card className="overflow-x-auto p-0">
            <div className="border-b border-slate-200 px-5 py-3 dark:border-slate-800">
              <h2 className="text-sm font-semibold">Recent Audit Logs (Admin)</h2>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase dark:bg-slate-950">
                <tr>
                  <th className="px-4 py-2.5">Timestamp</th>
                  <th className="px-4 py-2.5">Actor</th>
                  <th className="px-4 py-2.5">Action</th>
                  <th className="px-4 py-2.5">Entity</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {auditLogs.slice(0, 20).map((a) => (
                  <tr key={a.id}>
                    <td className="px-4 py-2 text-slate-500">{new Date(a.created_at).toLocaleString()}</td>
                    <td className="px-4 py-2">{a.user_email || "system"}</td>
                    <td className="px-4 py-2 font-medium">{a.action}</td>
                    <td className="px-4 py-2">
                      {a.entity} #{a.entity_id}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}
