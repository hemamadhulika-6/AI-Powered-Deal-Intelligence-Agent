"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Download } from "lucide-react";
import { apiFetch, formatCurrency } from "@/lib/api";
import { Card, Input, PageHeader, Skeleton } from "@/components/ui/primitives";

export default function AnalyticsPage() {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const qs = new URLSearchParams();
  if (dateFrom) qs.set("date_from", dateFrom);
  if (dateTo) qs.set("date_to", dateTo);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";

  const { data, isLoading } = useQuery<any>({
    queryKey: ["analytics-page", dateFrom, dateTo],
    queryFn: () => apiFetch(`/analytics/detailed${suffix}`),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Revenue & Learning Analytics"
        description="Pipeline stage breakdown, win/loss patterns, and CSV export."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Input type="date" aria-label="Analytics from date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="w-36" />
            <Input type="date" aria-label="Analytics to date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="w-36" />
            <a
              href={`/api/proxy/analytics/export${suffix}`}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600"
            >
              <Download className="h-4 w-4" /> Export CSV
            </a>
          </div>
        }
      />

      {isLoading ? (
        <Skeleton className="h-80" />
      ) : data ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <h2 className="mb-4 text-sm font-semibold">Pipeline Value by Stage</h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.pipeline_by_stage || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="stage" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val: any) => formatCurrency(Number(val))} />
                  <Bar dataKey="value" fill="#0f6cbd" radius={[6, 6, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card>
            <h2 className="mb-4 text-sm font-semibold">Interaction Activity Over Time</h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.activity_over_time || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="interactions" fill="#10b981" radius={[6, 6, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
