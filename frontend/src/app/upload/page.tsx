"use client";

import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, FileUp, Trash2, UploadCloud } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth, useToast } from "@/components/providers";
import { DealPicker, useDealsList } from "@/components/DealPicker";
import { Badge, Button, Card, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";

export default function UploadPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = user?.role !== "viewer";
  const { data: deals = [] } = useDealsList();

  const [dealId, setDealId] = useState<number | null>(null);
  const [dateStr, setDateStr] = useState("2026-12-10");
  const [file, setFile] = useState<File | null>(null);
  const [dragOver, setDragOver] = useState(false);

  const [sourceType, setSourceType] = useState("transcript");
  const [sourceName, setSourceName] = useState("call_notes.txt");
  const [manualText, setManualText] = useState("");
  const [lastResult, setLastResult] = useState<any | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  useEffect(() => {
    if (!dealId && deals.length > 0) setDealId(deals[0].id);
  }, [deals, dealId]);

  const { data: interactions = [] } = useQuery<any[]>({
    queryKey: ["interactions-list", dealId],
    queryFn: () => apiFetch(`/interactions${dealId ? `?deal_id=${dealId}` : ""}`),
    enabled: !!dealId,
  });

  const uploadMut = useMutation({
    mutationFn: async () => {
      if (!file || !dealId) throw new Error("Choose a deal and file first.");
      const fd = new FormData();
      fd.append("deal_id", String(dealId));
      fd.append("date", dateStr);
      fd.append("file", file);
      return apiFetch<any>("/documents/upload", { method: "POST", body: fd });
    },
    onSuccess: (res) => {
      setUploadError(null);
      setLastResult(res);
      toast(res.duplicate ? "Duplicate detected; skipped" : "Document uploaded & extracted", res.duplicate ? "info" : "success");
      qc.invalidateQueries({ queryKey: ["interactions-list"] });
      qc.invalidateQueries({ queryKey: ["memory-timeline"] });
    },
    onError: (e: Error) => {
      setUploadError(e.message);
      toast(e.message, "error");
    },
  });

  const manualMut = useMutation({
    mutationFn: () =>
      apiFetch<any>("/interactions", {
        method: "POST",
        body: JSON.stringify({
          deal_id: dealId,
          date: dateStr,
          source_type: sourceType,
          source: sourceName,
          text: manualText,
        }),
      }),
    onSuccess: (res) => {
      setUploadError(null);
      setLastResult(res);
      toast(res.duplicate ? "Duplicate interaction detected" : "Interaction ingested", res.duplicate ? "info" : "success");
      setManualText("");
      qc.invalidateQueries({ queryKey: ["interactions-list"] });
    },
    onError: (e: Error) => {
      setUploadError(e.message);
      toast(e.message, "error");
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/interactions/${id}?confirm=true`, { method: "DELETE" }),
    onSuccess: () => {
      toast("Interaction deleted", "success");
      qc.invalidateQueries({ queryKey: ["interactions-list"] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Transcript Upload & Interaction Management"
        description="Ingest TXT, CSV, PDF, or DOCX files, or paste call transcripts, emails, and CRM notes."
        actions={<DealPicker value={dealId} onChange={setDealId} />}
      />

      {!canWrite && (
        <Card className="border-amber-200 bg-amber-50 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200">
          Read-only viewer role: uploads and interaction edits are disabled.
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-semibold">Upload Document (TXT, CSV, PDF, DOCX)</h2>
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              const f = e.dataTransfer.files?.[0];
              if (f) setFile(f);
            }}
            className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
              dragOver ? "border-brand-500 bg-brand-50/50 dark:bg-brand-700/10" : "border-slate-300 dark:border-slate-700"
            }`}
          >
            <UploadCloud className="h-8 w-8 text-brand-500 mb-2" />
            <p className="text-xs text-slate-600 dark:text-slate-300">
              Drag & drop a transcript file here, or select below (max 10 MB, untrusted data treated strictly as evidence)
            </p>
            <input
              type="file"
              aria-label="Transcript file input"
              accept=".txt,.csv,.pdf,.docx"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="mt-3 text-xs"
            />
            {file && <p className="mt-2 text-xs font-medium text-brand-600">Selected: {file.name}</p>}
          </div>

          <div className="mt-4 flex items-center gap-3">
            <Input type="date" aria-label="Interaction date" value={dateStr} onChange={(e) => setDateStr(e.target.value)} className="w-40" />
            <Button disabled={!canWrite || !file || uploadMut.isPending} onClick={() => uploadMut.mutate()}>
              <FileUp className="h-4 w-4" />
              {uploadMut.isPending ? "Extracting..." : "Upload & Extract"}
            </Button>
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold">Manual Transcript / Email / CRM Note</h2>
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <Select aria-label="Source type" value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
                <option value="transcript">Transcript</option>
                <option value="email">Email</option>
                <option value="crm_note">CRM Note</option>
              </Select>
              <Input aria-label="Source name" value={sourceName} onChange={(e) => setSourceName(e.target.value)} placeholder="call_2026_12.txt" />
            </div>
            <Textarea
              rows={5}
              placeholder={"Customer: Your product is too expensive for our budget.\nRep: Let me explain the long-term value and ROI."}
              value={manualText}
              onChange={(e) => setManualText(e.target.value)}
            />
            <Button disabled={!canWrite || !manualText.trim() || manualMut.isPending} onClick={() => manualMut.mutate()}>
              {manualMut.isPending ? "Processing..." : "Ingest & Extract"}
            </Button>
          </div>
        </Card>
      </div>

      {uploadError && (
        <Card className="border-rose-200 bg-rose-50 text-xs text-rose-800 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-200 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{uploadError}</span>
        </Card>
      )}

      {lastResult && (
        <Card>
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              Extraction Review
            </h3>
            <div className="flex items-center gap-2">
              {lastResult.duplicate && <Badge tone="warning">Duplicate Skipped</Badge>}
              {lastResult.extraction_mode && <Badge tone="brand">{lastResult.extraction_mode}</Badge>}
            </div>
          </div>
          {lastResult.structured ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-xs">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                <div className="font-semibold">Objections ({lastResult.structured.objections?.length || 0})</div>
                {(lastResult.structured.objections || []).map((o: any, i: number) => (
                  <p key={i} className="mt-1">
                    <strong>{o.category}</strong>: {o.quote}
                  </p>
                ))}
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                <div className="font-semibold">Stakeholders ({lastResult.structured.stakeholders?.length || 0})</div>
                {(lastResult.structured.stakeholders || []).map((s: any, i: number) => (
                  <p key={i} className="mt-1">
                    {s.role} ({s.decision_role})
                  </p>
                ))}
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                <div className="font-semibold">Sentiment & Uncertainty</div>
                <p className="mt-1">
                  {lastResult.structured.sentiment} / interest: {lastResult.structured.interest_level}
                </p>
                <p className="mt-1 text-[11px] text-slate-400">{lastResult.structured.sentiment_uncertainty}</p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">{lastResult.message}</p>
          )}
        </Card>
      )}

      <Card>
        <h3 className="mb-3 text-sm font-semibold">Stored Interactions for Selected Deal ({interactions.length})</h3>
        <div className="space-y-2">
          {interactions.map((i) => (
            <div key={i.id} className="flex items-center justify-between rounded-lg border border-slate-100 p-3 text-xs dark:border-slate-800">
              <div className="min-w-0 flex-1 pr-3">
                <div className="font-semibold">
                  [{i.date} · {i.source_name}] <Badge tone="neutral">{i.source_type}</Badge>
                </div>
                <div className="truncate text-slate-500 mt-0.5">{i.text_preview}</div>
              </div>
              {canWrite && (
                <button
                  aria-label={`Delete interaction ${i.id}`}
                  onClick={() => deleteMut.mutate(i.id)}
                  className="rounded p-1.5 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
