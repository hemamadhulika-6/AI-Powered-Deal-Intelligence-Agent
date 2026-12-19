"use client";

import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Printer, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth, useToast } from "@/components/providers";
import { DealPicker, useDealsList } from "@/components/DealPicker";
import { Badge, Button, Card, PageHeader, Skeleton } from "@/components/ui/primitives";

export default function BriefingPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = user?.role !== "viewer";
  const { data: deals = [] } = useDealsList();
  const [dealId, setDealId] = useState<number | null>(null);

  useEffect(() => {
    if (!dealId && deals.length > 0) {
      const params = new URLSearchParams(window.location.search);
      const fromUrl = Number(params.get("deal_id"));
      setDealId(fromUrl && deals.some((d) => d.id === fromUrl) ? fromUrl : deals[0].id);
    }
  }, [deals, dealId]);

  const { data: briefing, isLoading } = useQuery<any>({
    queryKey: ["briefing", dealId],
    queryFn: () => apiFetch(`/deals/${dealId}/briefing`),
    enabled: !!dealId,
  });

  const refreshMut = useMutation({
    mutationFn: () => apiFetch(`/deals/${dealId}/briefing/refresh`, { method: "POST" }),
    onSuccess: () => {
      toast("Briefing regenerated from latest deal memory", "success");
      qc.invalidateQueries({ queryKey: ["briefing", dealId] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Pre-Call Intelligence Briefing"
        description="13-section grounded call preparation brief with source citations and PDF export."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <DealPicker value={dealId} onChange={setDealId} />
            {canWrite && (
              <Button variant="secondary" disabled={!dealId || refreshMut.isPending} onClick={() => refreshMut.mutate()}>
                <RefreshCw className="h-4 w-4" /> Refresh
              </Button>
            )}
            <Button variant="secondary" onClick={() => window.print()}>
              <Printer className="h-4 w-4" /> Print
            </Button>
            {dealId && (
              <a
                href={`/api/proxy/deals/${dealId}/briefing/export/pdf`}
                className="inline-flex items-center gap-2 rounded-lg bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600"
              >
                <Download className="h-4 w-4" /> Export PDF
              </a>
            )}
          </div>
        }
      />

      {isLoading ? (
        <Skeleton className="h-96" />
      ) : briefing ? (
        <>
          <Card className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div>
              <strong>{briefing.customer}</strong> — {briefing.deal} ({briefing.status})
            </div>
            <div className="flex items-center gap-2">
              <Badge tone="brand">{briefing.generation_mode}</Badge>
              <span className="text-slate-400">
                Updated: {briefing.last_updated ? new Date(briefing.last_updated).toLocaleString() : "Now"}
              </span>
            </div>
          </Card>

          <div className="grid gap-4 md:grid-cols-2">
            {(briefing.sections || []).map((sec: any) => (
              <Card key={sec.number}>
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                  {sec.number}. {sec.title}
                </h2>
                <p className="mt-2 text-xs text-slate-600 dark:text-slate-300 whitespace-pre-wrap">
                  {sec.summary}
                </p>
              </Card>
            ))}
          </div>

          <Card>
            <h3 className="mb-2 text-xs font-semibold uppercase text-slate-400">Source References</h3>
            <div className="flex flex-wrap gap-2">
              {(briefing.source_references || []).map((s: any) => (
                <Badge key={s.interaction_id} tone="neutral">
                  [{s.date} · {s.source_name}]
                </Badge>
              ))}
            </div>
          </Card>
        </>
      ) : null}
    </div>
  );
}
