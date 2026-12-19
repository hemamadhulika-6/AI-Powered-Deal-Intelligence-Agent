"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, Briefcase, Building2, Calendar, MessageSquareText, TrendingUp } from "lucide-react";
import { apiFetch, formatCurrency } from "@/lib/api";
import { Badge, Card, Input, PageHeader, Skeleton } from "@/components/ui/primitives";

const STATUS_COLORS: Record<string, string> = {
  won: "#10b981",
  lost: "#ef4444",
  active: "#0f6cbd",
};

export default function DashboardPage() {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const qs = new URLSearchParams();
  if (dateFrom) qs.set("date_from", dateFrom);
  if (dateTo) qs.set("date_to", dateTo);
  const querySuffix = qs.toString() ? `?${qs.toString()}` : "";

  const { data, isLoading, error } = useQuery<any>({
    queryKey: ["analytics-detailed", dateFrom, dateTo],
    queryFn: () => apiFetch(`/analytics/detailed${querySuffix}`),
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {[1, 2, 3, 4, 5].map((i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <Card className="text-sm text-rose-600">
        Failed to load dashboard analytics: {error instanceof Error ? error.message : "Unknown error"}
      </Card>
    );
  }

  const kpis = data.kpis;
  const outcomes = data.outcome_distribution || [];
  const objections = data.objection_frequency || [];
  const activity = data.activity_over_time || [];
  const strategyPerf = (data.strategy_performance || []).slice(0, 8);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Deal Intelligence Dashboard"
        description="Live database metrics across your authorized accounts, objections, and strategy outcomes."
        actions={
          <div className="flex items-center gap-2 text-xs">
            <Input
              type="date"
              aria-label="Filter from date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="w-36"
            />
            <span className="text-slate-400">to</span>
            <Input
              type="date"
              aria-label="Filter to date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="w-36"
            />
          </div>
        }
      />

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Active Deals</span>
            <Briefcase className="h-4 w-4 text-brand-500" />
          </div>
          <div className="mt-2 text-2xl font-semibold tabular-nums">{kpis.deals.active}</div>
          <div className="mt-1 text-xs text-slate-500">
            {kpis.deals.won} won · {kpis.deals.lost} lost
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Active Pipeline</span>
            <TrendingUp className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-2 text-2xl font-semibold tabular-nums">
            {formatCurrency(kpis.total_pipeline_value)}
          </div>
          <div className="mt-1 text-xs text-slate-500">Open opportunity value</div>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Customers</span>
            <Building2 className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-2 text-2xl font-semibold tabular-nums">{kpis.customers}</div>
          <div className="mt-1 text-xs text-slate-500">Authorized accounts</div>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Interactions</span>
            <MessageSquareText className="h-4 w-4 text-sky-600" />
          </div>
          <div className="mt-2 text-2xl font-semibold tabular-nums">{kpis.interactions}</div>
          <div className="mt-1 text-xs text-slate-500">Transcripts, emails & notes</div>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Needs Attention</span>
            <AlertTriangle className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-2 text-2xl font-semibold tabular-nums text-amber-600">
            {kpis.deals_needing_attention}
          </div>
          <div className="mt-1 text-xs text-slate-500">Deals with high-severity risk</div>
        </Card>
      </div>

      {/* Charts Grid */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-4 text-sm font-semibold">Deal Outcome Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={outcomes} dataKey="count" nameKey="status" cx="50%" cy="50%" outerRadius={80} label isAnimationActive={false}>
                  {outcomes.map((entry: any) => (
                    <Cell key={entry.status} fill={STATUS_COLORS[entry.status] || "#64748b"} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="mb-4 text-sm font-semibold">Recurring Objections by Category</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={objections}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="category" tick={{ fontSize: 12 }} interval={0} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0f6cbd" radius={[6, 6, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="mb-4 text-sm font-semibold">Strategy Win Rates (Observational, Sample Size Shown)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={strategyPerf.map((s: any) => ({
                  name: `${s.category}: ${s.strategy} (n=${s.closed})`,
                  winRatePct: s.win_rate !== null ? Math.round(s.win_rate * 100) : 0,
                }))}
                layout="vertical"
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={195} tick={{ fontSize: 10 }} interval={0} />
                <Tooltip />
                <Bar dataKey="winRatePct" fill="#10b981" radius={[0, 6, 6, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="mb-4 text-sm font-semibold">Interaction Activity Over Time</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={activity}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="interactions" fill="#6366f1" radius={[6, 6, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Bottom Panels */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-semibold">Deals Needing Attention</h2>
          <div className="space-y-2">
            {(kpis.attention_deals || []).length === 0 ? (
              <p className="text-xs text-slate-500">No active deals flagged with multiple or high-severity risks.</p>
            ) : (
              (kpis.attention_deals || []).map((ad: any) => (
                <Link
                  key={ad.deal_id}
                  href={`/deals/${ad.deal_id}`}
                  className="flex items-center justify-between rounded-lg border border-slate-100 p-2.5 text-xs hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60"
                >
                  <div>
                    <div className="font-semibold text-slate-900 dark:text-white">
                      {ad.customer_name} — {ad.deal_name}
                    </div>
                    <div className="text-slate-500">{ad.top_reason}</div>
                  </div>
                  <Badge tone={ad.highest_severity === "high" ? "danger" : "warning"}>
                    {ad.risk_count} risk(s)
                  </Badge>
                </Link>
              ))
            )}
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold">Frequent Competitors</h2>
          <div className="space-y-2">
            {kpis.frequent_competitors.length === 0 ? (
              <p className="text-xs text-slate-500">No competitors detected yet.</p>
            ) : (
              kpis.frequent_competitors.map((c: any) => (
                <div key={c.name} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs dark:bg-slate-800">
                  <span className="font-medium">{c.name}</span>
                  <Badge tone="brand">{c.count} mention(s)</Badge>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">

        <Card>
          <h2 className="mb-3 text-sm font-semibold">Recent Interactions</h2>
          <div className="space-y-2">
            {kpis.recent_interactions.map((i: any) => (
              <Link
                key={i.id}
                href={`/memory?deal_id=${i.deal_id}`}
                className="block rounded-lg border border-slate-100 p-2.5 text-xs hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60"
              >
                <div className="flex items-center justify-between font-medium">
                  <span>{i.customer_name}</span>
                  <span className="text-slate-400">{i.date}</span>
                </div>
                <div className="text-slate-500 truncate">
                  {i.deal_name} · {i.source_name}
                </div>
              </Link>
            ))}
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold">Upcoming & Overdue Prep Tasks</h2>
          <div className="space-y-2">
            {kpis.upcoming_prep_tasks.length === 0 ? (
              <p className="text-xs text-slate-500">No open follow-up tasks.</p>
            ) : (
              kpis.upcoming_prep_tasks.map((t: any) => (
                <Link
                  key={t.id}
                  href={`/deals/${t.deal_id}`}
                  className="block rounded-lg border border-slate-100 p-2.5 text-xs hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium">{t.title}</span>
                    <Badge tone={t.status === "overdue" ? "danger" : "neutral"}>{t.status}</Badge>
                  </div>
                  <div className="mt-1 flex items-center gap-1 text-[11px] text-slate-500">
                    <Calendar className="h-3 w-3" />
                    {t.deal_name} {t.due_date ? `· Due ${t.due_date}` : ""}
                  </div>
                </Link>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
