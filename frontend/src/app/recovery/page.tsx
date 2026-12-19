"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Badge, Card, EmptyState, PageHeader, Skeleton } from "@/components/ui/primitives";

export default function RecoveryPage() {
  const { data, isLoading } = useQuery<any>({
    queryKey: ["recovery"],
    queryFn: () => apiFetch("/recovery"),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Deal Recovery"
        description="Identifies active deals sharing objection categories or response strategies observed in lost deals."
      />

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : data ? (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <div className="text-xs text-slate-500">Lost Deals Analysed</div>
              <div className="mt-1 text-2xl font-semibold tabular-nums">{data.lost_deals}</div>
            </Card>
            <Card>
              <div className="text-xs text-slate-500">Objection Patterns in Lost Deals</div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {Object.entries(data.objection_patterns || {}).map(([k, v]) => (
                  <Badge key={k} tone="warning">
                    {k}: {String(v)}
                  </Badge>
                ))}
              </div>
            </Card>
            <Card>
              <div className="text-xs text-slate-500">Strategies Seen in Lost Deals</div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {Object.entries(data.strategies_in_lost_deals || {}).map(([k, v]) => (
                  <Badge key={k} tone="danger">
                    {k}: {String(v)}
                  </Badge>
                ))}
              </div>
            </Card>
          </div>

          <p className="text-xs text-slate-500">{data.note}</p>

          {data.active_deals_to_review.length === 0 ? (
            <EmptyState
              icon={<RefreshCw className="h-6 w-6" />}
              title="No active deals match lost-deal patterns"
              description="No active opportunities currently share recurring patterns with lost deals."
            />
          ) : (
            <div className="space-y-4">
              {data.active_deals_to_review.map((w: any) => (
                <Card key={w.deal_id}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Link href={`/deals/${w.deal_id}`} className="text-base font-semibold hover:text-brand-500 flex items-center gap-2">
                      <AlertTriangle className="h-4 w-4 text-amber-500" />
                      {w.deal}
                    </Link>
                    <Badge tone="neutral">Stage: {w.stage}</Badge>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-2 text-xs">
                    <span>Shared objections:</span>
                    {(w.shared_objection_categories || []).map((c: string) => (
                      <Badge key={c} tone="warning">{c}</Badge>
                    ))}
                    {(w.strategies_also_used_in_lost_deals || []).map((s: string) => (
                      <Badge key={s} tone="danger">Shared strategy: {s}</Badge>
                    ))}
                  </div>
                  {w.evidence?.length > 0 && (
                    <ul className="mt-3 list-disc pl-5 text-xs text-slate-600 dark:text-slate-300 space-y-1">
                      {w.evidence.map((e: string, idx: number) => (
                        <li key={idx}>{e}</li>
                      ))}
                    </ul>
                  )}
                  <p className="mt-3 text-xs font-medium text-brand-600 dark:text-blue-300">
                    Suggested Pivot: {w.recommended_pivot}
                  </p>
                </Card>
              ))}
            </div>
          )}
        </>
      ) : null}
    </div>
  );
}
