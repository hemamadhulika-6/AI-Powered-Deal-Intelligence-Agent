"use client";

import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { DealPicker, useDealsList } from "@/components/DealPicker";
import { Badge, Card, EmptyState, PageHeader, Skeleton } from "@/components/ui/primitives";

export default function RisksPage() {
  const { data: deals = [] } = useDealsList();
  const [dealId, setDealId] = useState<number | null>(null);

  useEffect(() => {
    if (!dealId && deals.length > 0) setDealId(deals[0].id);
  }, [deals, dealId]);

  const { data, isLoading } = useQuery<any>({
    queryKey: ["risks", dealId],
    queryFn: () => apiFetch(`/deals/${dealId}/risks`),
    enabled: !!dealId,
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Risk Advisor"
        description="Explainable heuristic deal risk indicators backed by interaction evidence."
        actions={<DealPicker value={dealId} onChange={setDealId} />}
      />

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : data ? (
        <>
          {data.risks.length === 0 ? (
            <EmptyState
              icon={<ShieldAlert className="h-6 w-6" />}
              title="No major heuristic risks triggered"
              description="This deal currently has no repeated unresolved concerns, pending approvals, or overdue tasks."
            />
          ) : (
            <div className="space-y-4">
              {data.risks.map((r: any, idx: number) => (
                <Card key={idx}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge tone={r.severity === "high" ? "danger" : "warning"}>{r.severity.toUpperCase()}</Badge>
                      <h2 className="text-sm font-semibold">{r.title}</h2>
                    </div>
                    <Badge tone="neutral">{r.type}</Badge>
                  </div>
                  <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">{r.explanation}</p>
                  <div className="mt-3 rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
                    <div className="font-semibold text-[11px] uppercase text-slate-400 mb-1">Evidence Citations</div>
                    <ul className="list-disc pl-4 space-y-1">
                      {(r.evidence || []).map((ev: string, ei: number) => (
                        <li key={ei}>{ev}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="mt-3 text-xs font-medium text-brand-600 dark:text-blue-300">
                    Recommended Action: {r.recommended_action}
                  </div>
                </Card>
              ))}
            </div>
          )}

          <Card>
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Statistical Risk Section</h3>
              <Badge tone={data.statistical_section.available ? "brand" : "neutral"}>
                {data.statistical_section.available ? "Available" : "Insufficient Data"}
              </Badge>
            </div>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
              {data.statistical_section.summary} (Closed deals in dataset: {data.statistical_section.closed_deals_sample})
            </p>
            <p className="mt-1 text-[11px] text-slate-400">
              Limitations: {data.statistical_section.limitations}
            </p>
          </Card>
        </>
      ) : null}
    </div>
  );
}
