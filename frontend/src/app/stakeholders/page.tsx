"use client";

import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Network } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { DealPicker, useDealsList } from "@/components/DealPicker";
import { Badge, Card, EmptyState, PageHeader, Skeleton } from "@/components/ui/primitives";

export default function StakeholdersPage() {
  const { data: deals = [] } = useDealsList();
  const [dealId, setDealId] = useState<number | null>(null);

  useEffect(() => {
    if (!dealId && deals.length > 0) setDealId(deals[0].id);
  }, [deals, dealId]);

  const { data, isLoading } = useQuery<any>({
    queryKey: ["stakeholders", dealId],
    queryFn: () => apiFetch(`/deals/${dealId}/stakeholders`),
    enabled: !!dealId,
  });

  const stakeholders = data?.stakeholders || [];
  const dealNode = data?.nodes?.find((n: any) => n.id === "deal_center");

  return (
    <div className="space-y-6">
      <PageHeader
        title="Stakeholder Intelligence"
        description="Visualizes stakeholder roles, influence, recorded concerns, and pending approvals (no personal attribute inference)."
        actions={<DealPicker value={dealId} onChange={setDealId} />}
      />

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : stakeholders.length === 0 ? (
        <EmptyState
          icon={<Network className="h-6 w-6" />}
          title="No stakeholders extracted yet"
          description="Ingest transcripts mentioning roles like IT Manager, CFO, CTO, or Sales Director."
        />
      ) : (
        <>
          {/* Visual Org / Relationship Hub */}
          <Card>
            <h2 className="mb-4 text-sm font-semibold">Relationship & Approval Map</h2>
            <div className="flex flex-col items-center gap-6 py-4">
              <div className="rounded-xl border-2 border-brand-500 bg-brand-50 px-5 py-3 text-center text-sm font-semibold text-brand-700 dark:bg-brand-700/20 dark:text-blue-200">
                {dealNode?.label || `Deal #${dealId}`}
              </div>
              <div className="grid w-full gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {stakeholders.map((s: any, idx: number) => (
                  <div
                    key={idx}
                    className={`rounded-xl border p-4 text-xs ${
                      s.pending_approval
                        ? "border-rose-300 bg-rose-50/50 dark:border-rose-800 dark:bg-rose-950/40"
                        : "border-slate-200 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-800/50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold">{s.role}</span>
                      <Badge tone={s.pending_approval ? "danger" : "brand"}>
                        {s.pending_approval ? "Pending Approval" : s.decision_role}
                      </Badge>
                    </div>
                    <div className="mt-1 text-slate-500">Influence: {s.influence}</div>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {(s.concerns || []).map((c: string) => (
                        <Badge key={c} tone="warning">{c}</Badge>
                      ))}
                    </div>
                    <ul className="mt-3 list-disc pl-4 text-[11px] text-slate-600 dark:text-slate-300 space-y-1">
                      {(s.mentions || []).map((m: string, mi: number) => (
                        <li key={mi}>{m}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
