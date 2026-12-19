"use client";

import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { DealPicker, useDealsList } from "@/components/DealPicker";
import { Badge, Card, EmptyState, PageHeader, Skeleton } from "@/components/ui/primitives";

export default function SimulatorPage() {
  const { data: deals = [] } = useDealsList();
  const [dealId, setDealId] = useState<number | null>(null);

  useEffect(() => {
    if (!dealId && deals.length > 0) setDealId(deals[0].id);
  }, [deals, dealId]);

  const { data, isLoading } = useQuery<any>({
    queryKey: ["simulator", dealId],
    queryFn: () => apiFetch(`/deals/${dealId}/simulator`),
    enabled: !!dealId,
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Meeting Simulator"
        description="Possible customer questions and preparation frameworks grounded in this deal's history."
        actions={<DealPicker value={dealId} onChange={setDealId} />}
      />

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : data ? (
        <>
          <Badge tone="warning">{data.label}</Badge>
          {data.questions.length === 0 ? (
            <EmptyState
              icon={<Sparkles className="h-6 w-6" />}
              title="No scenario questions generated yet"
              description="Upload or add interactions to generate tailored meeting preparation scenarios."
            />
          ) : (
            <div className="space-y-4">
              {data.questions.map((q: any, idx: number) => (
                <Card key={idx}>
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold">{q.question}</h2>
                    <Badge tone="brand">{q.category}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">Why: {q.why}</p>
                  <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
                    <strong>Historical Context:</strong> {q.historical_context}
                  </p>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2 text-xs">
                    <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/70">
                      <div className="font-semibold mb-1">Recommended Preparation</div>
                      <ul className="list-disc pl-4 space-y-1">
                        {(q.preparation || []).map((p: string, pi: number) => (
                          <li key={pi}>{p}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/70">
                      <div className="font-semibold mb-1">Documents to Review</div>
                      <ul className="list-disc pl-4 space-y-1">
                        {(q.documents_to_review || []).map((doc: string, di: number) => (
                          <li key={di}>{doc}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                  <p className="mt-3 text-xs text-brand-600 dark:text-blue-300">
                    Response Framework: {q.response_framework}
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
