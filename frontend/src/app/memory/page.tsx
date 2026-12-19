"use client";

import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Edit3, Search, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth, useToast } from "@/components/providers";
import { DealPicker, useDealsList } from "@/components/DealPicker";
import { Badge, Button, Card, Input, Modal, PageHeader, Select, Skeleton } from "@/components/ui/primitives";

export default function MemoryPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = user?.role !== "viewer";
  const { data: deals = [] } = useDealsList();

  const [dealId, setDealId] = useState<number | null>(null);
  const [searchQ, setSearchQ] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [factType, setFactType] = useState("");
  const [selectedEvent, setSelectedEvent] = useState<any | null>(null);

  useEffect(() => {
    if (!dealId && deals.length > 0) {
      const params = new URLSearchParams(window.location.search);
      const fromUrl = Number(params.get("deal_id"));
      setDealId(fromUrl && deals.some((d) => d.id === fromUrl) ? fromUrl : deals[0].id);
    }
  }, [deals, dealId]);

  const { data: timeline = [], isLoading } = useQuery<any[]>({
    queryKey: ["memory-timeline", dealId],
    queryFn: () => apiFetch(`/memory/deals/${dealId}/timeline`),
    enabled: !!dealId,
  });

  const searchParams = new URLSearchParams();
  if (searchQ.trim()) searchParams.set("q", searchQ.trim());
  if (dealId) searchParams.set("deal_id", String(dealId));
  if (dateFrom) searchParams.set("date_from", dateFrom);
  if (dateTo) searchParams.set("date_to", dateTo);
  if (factType) searchParams.set("fact_type", factType);

  const { data: searchResults } = useQuery<any>({
    queryKey: ["memory-search", searchQ, dealId, dateFrom, dateTo, factType],
    queryFn: () => apiFetch(`/memory/search?${searchParams.toString()}`),
    enabled: searchQ.trim().length >= 2,
  });

  const reviewMut = useMutation({
    mutationFn: ({ factId, status }: { factId: number; status: string }) =>
      apiFetch(`/interactions/facts/${factId}`, {
        method: "PATCH",
        body: JSON.stringify({ review_status: status }),
      }),
    onSuccess: () => {
      toast("Fact review updated", "success");
      qc.invalidateQueries({ queryKey: ["memory-timeline", dealId] });
      if (selectedEvent) {
        apiFetch<any>(`/interactions/${selectedEvent.id}`).then((detail) => {
          setSelectedEvent((prev: any) => (prev ? { ...prev, facts: detail.extracted_facts } : null));
        });
      }
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Deal Memory & Timeline"
        description="Chronological interaction history, semantic/lexical memory search, and human-in-the-loop fact review."
        actions={<DealPicker value={dealId} onChange={setDealId} />}
      />

      {/* Search & Metadata Filters */}
      <Card>
        <div className="grid gap-3 md:grid-cols-5">
          <div className="md:col-span-2 relative">
            <Input
              placeholder="Search memory (e.g. expensive, SOC 2, discount)..."
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
            />
          </div>
          <Input type="date" aria-label="Memory from date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          <Input type="date" aria-label="Memory to date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          <Select aria-label="Fact type filter" value={factType} onChange={(e) => setFactType(e.target.value)}>
            <option value="">All fact types</option>
            <option value="objection">Objection</option>
            <option value="competitor">Competitor</option>
            <option value="pricing">Pricing</option>
            <option value="requirement">Requirement</option>
          </Select>
        </div>

        {searchResults && (
          <div className="mt-4 border-t border-slate-100 pt-3 dark:border-slate-800">
            <div className="mb-2 flex items-center justify-between text-xs text-slate-500">
              <span className="flex items-center gap-1 font-medium">
                <Search className="h-3.5 w-3.5" />
                {searchResults.results.length} matching passage(s)
              </span>
              <Badge tone="neutral">Retrieval: {searchResults.retrieval_mode}</Badge>
            </div>
            <div className="space-y-2">
              {searchResults.results.map((r: any, idx: number) => (
                <div key={idx} className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800/70">
                  <div className="flex items-center justify-between font-semibold">
                    <span>
                      [{r.date} · {r.source_name}]
                    </span>
                    <Badge tone="brand">Score {r.score}</Badge>
                  </div>
                  <p className="mt-1 text-slate-600 dark:text-slate-300">{r.snippet}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </Card>

      {/* Chronological Timeline */}
      {isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <div className="space-y-4">
          {timeline.map((ev) => (
            <Card key={ev.id} className="hover:border-brand-500/50 transition-colors">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge tone="brand">{ev.date}</Badge>
                  <span className="text-sm font-semibold">{ev.source_name}</span>
                  <Badge tone="neutral">{ev.source_type}</Badge>
                </div>
                <Button size="sm" variant="secondary" onClick={() => setSelectedEvent(ev)}>
                  Inspect & Review Facts ({ev.facts?.length || 0})
                </Button>
              </div>
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-300 line-clamp-3 whitespace-pre-wrap">
                {ev.text}
              </p>
              {ev.facts?.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {ev.facts.map((f: any) => (
                    <Badge
                      key={f.id}
                      tone={
                        f.review_status === "confirmed"
                          ? "success"
                          : f.review_status === "rejected"
                            ? "danger"
                            : "neutral"
                      }
                    >
                      {f.fact_type} · {f.review_status}
                    </Badge>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      {/* Event Source & Fact Review Modal */}
      <Modal
        open={!!selectedEvent}
        onClose={() => setSelectedEvent(null)}
        title={selectedEvent ? `[${selectedEvent.date} · ${selectedEvent.source_name}]` : ""}
      >
        {selectedEvent && (
          <div className="max-h-[70vh] overflow-y-auto space-y-4">
            <div>
              <h4 className="mb-1 text-xs font-semibold uppercase text-slate-400">Original Source Text</h4>
              <pre className="rounded-lg bg-slate-50 p-3 text-xs whitespace-pre-wrap dark:bg-slate-950">
                {selectedEvent.text}
              </pre>
            </div>
            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase text-slate-400">
                Extracted Facts Review ({selectedEvent.facts?.length || 0})
              </h4>
              <div className="space-y-2">
                {(selectedEvent.facts || []).map((f: any) => (
                  <div key={f.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                    <div className="flex items-center justify-between gap-2">
                      <Badge tone="brand">{f.fact_type}</Badge>
                      <Badge tone={f.review_status === "confirmed" ? "success" : f.review_status === "rejected" ? "danger" : "warning"}>
                        {f.review_status}
                      </Badge>
                    </div>
                    <p className="mt-1.5 font-medium">“{f.evidence_quote}”</p>
                    <p className="mt-1 text-[11px] text-slate-400">Mode: {f.extraction_mode}</p>
                    {canWrite && (
                      <div className="mt-2 flex gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => reviewMut.mutate({ factId: f.id, status: "confirmed" })}
                        >
                          <Check className="h-3 w-3 text-emerald-600" /> Confirm
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => reviewMut.mutate({ factId: f.id, status: "corrected" })}
                        >
                          <Edit3 className="h-3 w-3" /> Mark Corrected
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => reviewMut.mutate({ factId: f.id, status: "rejected" })}
                        >
                          <X className="h-3 w-3 text-rose-600" /> Reject
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
