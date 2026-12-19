"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Info } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useDealsList } from "@/components/DealPicker";
import { Badge, Card, PageHeader, Select, Skeleton } from "@/components/ui/primitives";

export default function LearningPage() {
  const { data: deals = [] } = useDealsList();
  const [category, setCategory] = useState("pricing");
  const [excludeDeal, setExcludeDeal] = useState<string>("1");

  const qs = excludeDeal ? `?exclude_deal=${excludeDeal}` : "";
  const { data, isLoading } = useQuery<any>({
    queryKey: ["learning", category, excludeDeal],
    queryFn: () => apiFetch(`/learning/${category}${qs}`),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Objection Learning Engine"
        description="Observed closed-deal win rates per response strategy with leakage exclusion, Wilson 95% confidence intervals, and non-causation labels."
        actions={
          <div className="flex flex-wrap gap-2">
            <Select aria-label="Objection category" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="pricing">Pricing</option>
              <option value="security">Security</option>
              <option value="competitor">Competitor</option>
              <option value="approval">Approval</option>
            </Select>
            <Select aria-label="Exclude deal for leakage prevention" value={excludeDeal} onChange={(e) => setExcludeDeal(e.target.value)}>
              <option value="">No exclusion</option>
              {deals.map((d) => (
                <option key={d.id} value={d.id}>
                  Exclude: {d.customer} — {d.name}
                </option>
              ))}
            </Select>
          </div>
        }
      />

      <Card className="border-amber-200 bg-amber-50/70 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/60 dark:text-amber-200 flex items-start gap-2">
        <Info className="h-4 w-4 shrink-0 mt-0.5" />
        <span>
          <strong>Methodological guardrail:</strong> Statistics show historical association across distinct closed deals only — never causation. Strategies with fewer than 3 closed deals are explicitly marked as limited hints.
        </span>
      </Card>

      {isLoading ? (
        <Skeleton className="h-72" />
      ) : data ? (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <h2 className="mb-4 text-sm font-semibold">Win Rate by Strategy ({category})</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={(data.strategies || []).map((s: any) => ({
                      name: `${s.strategy} (n=${s.closed})`,
                      winRate: s.win_rate !== null ? Math.round(s.win_rate * 100) : 0,
                    }))}
                    layout="vertical"
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="name" width={170} tick={{ fontSize: 11 }} interval={0} />
                    <Tooltip />
                    <Bar dataKey="winRate" fill="#0f6cbd" radius={[0, 6, 6, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card>
              <h2 className="mb-3 text-sm font-semibold">Transparent Formulas & Leakage Prevention</h2>
              <dl className="space-y-2.5 text-xs">
                {Object.entries(data.formulas || {}).map(([k, v]) => (
                  <div key={k} className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-800">
                    <dt className="font-semibold capitalize">{k.replaceAll("_", " ")}</dt>
                    <dd className="mt-0.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">{String(v)}</dd>
                  </div>
                ))}
              </dl>
            </Card>
          </div>

          <Card className="overflow-x-auto p-0">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                <tr>
                  <th className="px-4 py-3">Strategy</th>
                  <th className="px-4 py-3">Won</th>
                  <th className="px-4 py-3">Lost</th>
                  <th className="px-4 py-3">Active (excluded from rate)</th>
                  <th className="px-4 py-3">Closed (n)</th>
                  <th className="px-4 py-3">Win Rate</th>
                  <th className="px-4 py-3">Wilson 95% CI</th>
                  <th className="px-4 py-3">Evidence Label</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(data.strategies || []).map((s: any) => (
                  <tr key={s.strategy}>
                    <td className="px-4 py-3 font-semibold">{s.strategy}</td>
                    <td className="px-4 py-3 tabular-nums">{s.won}</td>
                    <td className="px-4 py-3 tabular-nums">{s.lost}</td>
                    <td className="px-4 py-3 tabular-nums">{s.active}</td>
                    <td className="px-4 py-3 tabular-nums font-medium">{s.closed}</td>
                    <td className="px-4 py-3 tabular-nums font-semibold">
                      {s.win_rate !== null ? `${Math.round(s.win_rate * 100)}%` : "N/A"}
                    </td>
                    <td className="px-4 py-3 tabular-nums">
                      {s.wilson_ci_95 ? `${Math.round(s.wilson_ci_95.low * 100)}% – ${Math.round(s.wilson_ci_95.high * 100)}%` : "N/A"}
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={s.closed < 3 ? "warning" : "success"}>{s.evidence}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          {data.similar_deals?.length > 0 && (
            <Card>
              <h2 className="mb-3 text-sm font-semibold">Similar Historical Deals (Context-Matched)</h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {data.similar_deals.map((m: any, idx: number) => (
                  <div key={idx} className="rounded-lg border border-slate-100 p-3 text-xs dark:border-slate-800">
                    <div className="flex items-center justify-between font-semibold">
                      <span>{m.customer_name}</span>
                      <Badge tone={m.status === "won" ? "success" : m.status === "lost" ? "danger" : "brand"}>
                        {m.status}
                      </Badge>
                    </div>
                    <div className="text-slate-500">{m.deal_name} · Strategy: {m.strategy || "none"}</div>
                    <div className="mt-1 text-[11px] text-brand-600 dark:text-blue-300">
                      Matched: {(m.match_reasons || []).join(", ")}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </>
      ) : null}
    </div>
  );
}
