"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2 } from "lucide-react";
import { apiFetch, formatCurrency } from "@/lib/api";
import { Deal, DealStatus } from "@/lib/types";
import { useAuth, useToast } from "@/components/providers";
import { Badge, Button, Card, Input, Modal, PageHeader, Select, Skeleton, Textarea } from "@/components/ui/primitives";

const TABS = ["overview", "timeline", "dna", "stakeholders", "risks", "briefing", "tasks"] as const;

export default function DealDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = user?.role !== "viewer";

  const [tab, setTab] = useState<(typeof TABS)[number]>("overview");
  const [outcomeOpen, setOutcomeOpen] = useState(false);
  const [newStatus, setNewStatus] = useState<DealStatus>("active");
  const [reason, setReason] = useState("");

  const { data: deal, isLoading } = useQuery<Deal>({
    queryKey: ["deal", id],
    queryFn: () => apiFetch(`/deals/${id}`),
  });
  const { data: timeline = [] } = useQuery<any[]>({
    queryKey: ["deal-timeline", id],
    queryFn: () => apiFetch(`/memory/deals/${id}/timeline`),
  });
  const { data: dna } = useQuery<any>({
    queryKey: ["deal-dna", id],
    queryFn: () => apiFetch(`/deals/${id}/dna`),
    enabled: tab === "dna" || tab === "overview",
  });
  const { data: stakeholdersData } = useQuery<any>({
    queryKey: ["deal-stakeholders", id],
    queryFn: () => apiFetch(`/deals/${id}/stakeholders`),
    enabled: tab === "stakeholders",
  });
  const { data: risksData } = useQuery<any>({
    queryKey: ["deal-risks", id],
    queryFn: () => apiFetch(`/deals/${id}/risks`),
    enabled: tab === "risks" || tab === "overview",
  });
  const { data: briefingHistory = [] } = useQuery<any[]>({
    queryKey: ["deal-briefing-history", id],
    queryFn: () => apiFetch(`/deals/${id}/briefing/history`),
    enabled: tab === "briefing",
  });
  const { data: tasks = [] } = useQuery<any[]>({
    queryKey: ["deal-tasks", id],
    queryFn: () => apiFetch(`/deals/${id}/tasks`),
    enabled: tab === "tasks" || tab === "overview",
  });

  const outcomeMut = useMutation({
    mutationFn: () =>
      apiFetch(`/deals/${id}/outcome`, {
        method: "PUT",
        body: JSON.stringify({ status: newStatus, reason: reason || null }),
      }),
    onSuccess: () => {
      toast("Deal outcome updated — analytics refreshed", "success");
      setOutcomeOpen(false);
      qc.invalidateQueries({ queryKey: ["deal", id] });
      qc.invalidateQueries({ queryKey: ["deals"] });
      qc.invalidateQueries({ queryKey: ["analytics-detailed"] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  const completeTaskMut = useMutation({
    mutationFn: (taskId: number) => apiFetch(`/deals/${id}/tasks/${taskId}?status=completed`, { method: "PATCH" }),
    onSuccess: () => {
      toast("Task completed", "success");
      qc.invalidateQueries({ queryKey: ["deal-tasks", id] });
    },
  });

  if (isLoading) return <Skeleton className="h-72" />;
  if (!deal) return <Card>Deal not found.</Card>;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 text-xs text-slate-500">
        <Link href="/deals" className="inline-flex items-center gap-1 hover:text-brand-500">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Deals
        </Link>
      </div>

      <PageHeader
        title={`${deal.customer} — ${deal.name}`}
        description={`Stage: ${deal.stage} · Value: ${formatCurrency(deal.value, deal.currency)} · Status: ${deal.status}`}
        actions={
          <>
            <Link href={`/chat?deal_id=${deal.id}`} className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
              Ask Chat
            </Link>
            <Link href={`/briefing?deal_id=${deal.id}`} className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
              Pre-Call Briefing
            </Link>
            {canWrite && (
              <Button
                onClick={() => {
                  setNewStatus(deal.status);
                  setReason(deal.outcome_reason || "");
                  setOutcomeOpen(true);
                }}
              >
                Update Outcome
              </Button>
            )}
          </>
        }
      />

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 border-b border-slate-200 dark:border-slate-800">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-xs font-medium capitalize border-b-2 transition-colors ${
              tab === t
                ? "border-brand-500 text-brand-600 dark:text-blue-300"
                : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            {t === "dna" ? "Deal DNA" : t}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <h3 className="mb-3 text-sm font-semibold">Deal Profile</h3>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <dt className="text-slate-400">Status</dt>
                <dd className="mt-0.5 font-medium uppercase">{deal.status}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Stage</dt>
                <dd className="mt-0.5 font-medium">{deal.stage}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Value</dt>
                <dd className="mt-0.5 font-medium">{formatCurrency(deal.value, deal.currency)}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Heuristic Probability</dt>
                <dd className="mt-0.5 font-medium">
                  {deal.probability_estimate !== null && deal.probability_estimate !== undefined
                    ? `${Math.round(deal.probability_estimate * 100)}% (estimate)`
                    : "Unspecified"}
                </dd>
              </div>
              {deal.outcome_reason && (
                <div className="col-span-2">
                  <dt className="text-slate-400">Outcome Reason</dt>
                  <dd className="mt-0.5">{deal.outcome_reason}</dd>
                </div>
              )}
            </dl>
          </Card>

          <Card>
            <h3 className="mb-3 text-sm font-semibold">Heuristic Risks ({risksData?.risks?.length || 0})</h3>
            <div className="space-y-2">
              {(risksData?.risks || []).map((r: any, idx: number) => (
                <div key={idx} className="rounded-lg border border-slate-100 p-3 text-xs dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{r.title}</span>
                    <Badge tone={r.severity === "high" ? "danger" : "warning"}>{r.severity}</Badge>
                  </div>
                  <p className="mt-1 text-slate-500">{r.explanation}</p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {tab === "timeline" && (
        <div className="space-y-3">
          {timeline.map((item) => (
            <Card key={item.id}>
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold">
                  [{item.date} · {item.source_name}]
                </span>
                <Badge tone="neutral">{item.source_type}</Badge>
              </div>
              <pre className="mt-2 whitespace-pre-wrap text-xs text-slate-700 dark:text-slate-300 font-sans">
                {item.text}
              </pre>
            </Card>
          ))}
        </div>
      )}

      {tab === "dna" && dna && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <h3 className="mb-3 text-sm font-semibold">Deal DNA Profile</h3>
            <p className="mb-3 text-xs text-slate-500">{dna.note}</p>
            <div className="space-y-3 text-xs">
              <div>
                <span className="font-semibold">Pricing Sensitivity:</span>{" "}
                <Badge tone="warning">{dna.pricing_sensitivity?.level}</Badge>
              </div>
              <div>
                <span className="font-semibold">Competitors:</span>{" "}
                {(dna.competitors || []).join(", ") || "None"}
              </div>
              <div>
                <span className="font-semibold">Recurring Objections:</span>{" "}
                {JSON.stringify(dna.recurring_objections)}
              </div>
            </div>
          </Card>
          <Card>
            <h3 className="mb-3 text-sm font-semibold">Evidence Insights (Confirmed vs Hypothesis)</h3>
            <div className="space-y-2">
              {(dna.buying_behaviour?.evidence_insights || []).map((ins: any, idx: number) => (
                <div key={idx} className="rounded-lg border border-slate-100 p-2.5 text-xs dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <Badge tone="brand">{ins.dimension}</Badge>
                    <Badge tone={ins.verification_status === "confirmed" ? "success" : "warning"}>
                      {ins.verification_status}
                    </Badge>
                  </div>
                  <p className="mt-1">{ins.statement}</p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    [{ins.date} · {ins.source_name}] · {ins.uncertainty_note}
                  </p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {tab === "stakeholders" && (
        <div className="grid gap-4 sm:grid-cols-2">
          {(stakeholdersData?.stakeholders || []).map((s: any, idx: number) => (
            <Card key={idx}>
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-sm">{s.role}</h3>
                {s.pending_approval && <Badge tone="danger">Approval Pending</Badge>}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Influence: {s.influence} · Role: {s.decision_role}
              </p>
              <p className="mt-2 text-xs">Concerns: {(s.concerns || []).join(", ") || "None"}</p>
            </Card>
          ))}
        </div>
      )}

      {tab === "risks" && (
        <div className="space-y-3">
          {(risksData?.risks || []).map((r: any, idx: number) => (
            <Card key={idx}>
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">{r.title}</span>
                <Badge tone={r.severity === "high" ? "danger" : "warning"}>{r.severity}</Badge>
              </div>
              <p className="mt-1 text-xs text-slate-500">{r.type}</p>
              <p className="mt-2 text-xs">{r.explanation}</p>
              <p className="mt-2 text-xs text-brand-600 dark:text-blue-300">Action: {r.recommended_action}</p>
            </Card>
          ))}
        </div>
      )}

      {tab === "briefing" && (
        <Card>
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Briefing History</h3>
            <Link href={`/briefing?deal_id=${deal.id}`} className="text-xs text-brand-500 hover:underline">
              Open Full Briefing
            </Link>
          </div>
          {briefingHistory.length === 0 ? (
            <p className="text-xs text-slate-500">No briefings generated yet.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {briefingHistory.map((b) => (
                <div key={b.id} className="flex items-center justify-between rounded-lg border border-slate-100 p-2.5 dark:border-slate-800">
                  <span>
                    Briefing #{b.id} · Mode: {b.generation_mode}
                  </span>
                  <span className="text-slate-400">{new Date(b.created_at).toLocaleString()}</span>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {tab === "tasks" && (
        <Card>
          <h3 className="mb-3 text-sm font-semibold">Follow-Up Tasks</h3>
          <div className="space-y-2">
            {tasks.length === 0 ? (
              <p className="text-xs text-slate-500">No follow-up tasks captured.</p>
            ) : (
              tasks.map((t) => (
                <div key={t.id} className="flex items-center justify-between rounded-lg border border-slate-100 p-3 text-xs dark:border-slate-800">
                  <div>
                    <div className="font-medium">{t.title}</div>
                    <div className="text-slate-500">Due: {t.due_date || "Unscheduled"}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={t.status === "completed" ? "success" : t.status === "overdue" ? "danger" : "neutral"}>
                      {t.status}
                    </Badge>
                    {canWrite && t.status !== "completed" && (
                      <Button size="sm" variant="secondary" onClick={() => completeTaskMut.mutate(t.id)}>
                        <CheckCircle2 className="h-3.5 w-3.5" /> Complete
                      </Button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>
      )}

      <Modal open={outcomeOpen} onClose={() => setOutcomeOpen(false)} title="Update Deal Outcome">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            outcomeMut.mutate();
          }}
          className="space-y-3"
        >
          <div>
            <label className="mb-1 block text-xs font-medium">Outcome Status</label>
            <Select className="w-full" value={newStatus} onChange={(e) => setNewStatus(e.target.value as DealStatus)}>
              <option value="active">Active</option>
              <option value="won">Won</option>
              <option value="lost">Lost</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium">Outcome Reason</label>
            <Textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why was this deal won, lost, or reopened?" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOutcomeOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={outcomeMut.isPending}>
              Save Outcome
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
