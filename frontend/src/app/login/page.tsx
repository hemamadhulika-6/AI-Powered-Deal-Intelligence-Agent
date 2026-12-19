"use client";

import React, { useState } from "react";
import { useAuth } from "@/components/providers";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { AlertCircle, ShieldCheck } from "lucide-react";

const DEMO_ACCOUNTS = [
  { label: "Admin", email: "admin@dealmind.demo", pass: "DemoAdmin!2026", desc: "Full access + Audit & Users" },
  { label: "Manager", email: "manager@dealmind.demo", pass: "DemoManager!2026", desc: "Team deals & coaching" },
  { label: "Sales Rep 1", email: "rep1@dealmind.demo", pass: "DemoRep1!2026", desc: "Owns ABC Technologies & flagship deals" },
  { label: "Sales Rep 2", email: "rep2@dealmind.demo", pass: "DemoRep2!2026", desc: "Isolated portfolio (no ABC access)" },
  { label: "Viewer", email: "viewer@dealmind.demo", pass: "DemoViewer!2026", desc: "Read-only observer" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const [email, setEmail] = useState("admin@dealmind.demo");
  const [password, setPassword] = useState("DemoAdmin!2026");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12 dark:bg-slate-950">
      <div className="w-full max-w-4xl grid gap-6 md:grid-cols-2 items-start">
        <Card className="p-8">
          <div className="mb-6 flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500 text-white font-bold">
              DM
            </div>
            <div>
              <h1 className="text-xl font-semibold text-slate-900 dark:text-white">DealMind AI</h1>
              <p className="text-xs text-slate-500">Sign in to your deal intelligence workspace</p>
            </div>
          </div>

          <form onSubmit={onSubmit} className="space-y-4">
            <div>
              <label htmlFor="email" className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Email address
              </label>
              <Input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            <div>
              <label htmlFor="password" className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Password
              </label>
              <Input
                id="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            {error && (
              <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-200">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Signing in..." : "Sign in"}
            </Button>
          </form>

          <p className="mt-4 flex items-center gap-1.5 text-[11px] text-slate-500">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
            Tokens are stored in httpOnly cookies via Next.js server handlers.
          </p>
        </Card>

        <Card className="p-6">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Demo Accounts (Fictional Data)</h2>
            <Badge tone="warning">Demo Mode</Badge>
          </div>
          <p className="mb-4 text-xs text-slate-500 dark:text-slate-400">
            Click any role below to populate credentials and test role-based access control:
          </p>
          <div className="space-y-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(acc.pass);
                }}
                className="w-full rounded-lg border border-slate-200 p-3 text-left transition-colors hover:border-brand-500 hover:bg-brand-50/40 dark:border-slate-800 dark:hover:bg-slate-800/60"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-900 dark:text-white">{acc.label}</span>
                  <span className="font-mono text-[11px] text-slate-500">{acc.email}</span>
                </div>
                <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">{acc.desc}</div>
              </button>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
