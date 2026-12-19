"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, Plus, Trash2 } from "lucide-react";
import { apiFetch, formatCurrency } from "@/lib/api";
import { Customer, Deal } from "@/lib/types";
import { useAuth, useToast } from "@/components/providers";
import { Badge, Button, Card, EmptyState, Input, Modal, PageHeader, Select, Skeleton } from "@/components/ui/primitives";

export default function DealsPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = user?.role !== "viewer";

  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [stageFilter, setStageFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Deal | null>(null);

  const [customerId, setCustomerId] = useState("");
  const [dealName, setDealName] = useState("");
  const [dealValue, setDealValue] = useState("");
  const [dealStage, setDealStage] = useState("discovery");

  const qs = new URLSearchParams();
  if (q) qs.set("q", q);
  if (statusFilter) qs.set("status", statusFilter);
  if (stageFilter) qs.set("stage", stageFilter);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";

  const { data: deals = [], isLoading } = useQuery<Deal[]>({
    queryKey: ["deals", q, statusFilter, stageFilter],
    queryFn: () => apiFetch(`/deals${suffix}`),
  });

  const { data: customers = [] } = useQuery<Customer[]>({
    queryKey: ["customers"],
    queryFn: () => apiFetch("/customers"),
  });

  const effectiveCustomerId = customerId || (customers[0] ? String(customers[0].id) : "");

  const createDeal = useMutation({
    mutationFn: () =>
      apiFetch("/deals", {
        method: "POST",
        body: JSON.stringify({
          customer_id: Number(effectiveCustomerId),
          name: dealName,
          value: dealValue ? Number(dealValue) : null,
          stage: dealStage,
        }),
      }),
    onSuccess: () => {
      toast("Deal created", "success");
      setCreateOpen(false);
      setDealName("");
      setDealValue("");
      qc.invalidateQueries({ queryKey: ["deals"] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  const deleteDeal = useMutation({
    mutationFn: (id: number) => apiFetch(`/deals/${id}?confirm=true`, { method: "DELETE" }),
    onSuccess: () => {
      toast("Deal deleted", "success");
      setDeleteTarget(null);
      qc.invalidateQueries({ queryKey: ["deals"] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Deals Pipeline"
        description="Search, filter, and inspect every deal's memory, risks, stakeholders, and outcome."
        actions={
          canWrite && (
            <Button
              onClick={() => {
                if (customers[0] && !customerId) setCustomerId(String(customers[0].id));
                setCreateOpen(true);
              }}
            >
              <Plus className="h-4 w-4" /> New Deal
            </Button>
          )
        }
      />

      <div className="flex flex-wrap items-center gap-3">
        <Input
          placeholder="Search deal or customer..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="max-w-xs"
        />
        <Select aria-label="Status filter" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="won">Won</option>
          <option value="lost">Lost</option>
        </Select>
        <Select aria-label="Stage filter" value={stageFilter} onChange={(e) => setStageFilter(e.target.value)}>
          <option value="">All stages</option>
          <option value="discovery">Discovery</option>
          <option value="proposal">Proposal</option>
          <option value="negotiation">Negotiation</option>
          <option value="closed_won">Closed Won</option>
          <option value="closed_lost">Closed Lost</option>
        </Select>
      </div>

      {isLoading ? (
        <Skeleton className="h-72" />
      ) : deals.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="h-6 w-6" />}
          title="No matching deals"
          description="Try clearing filters or create a new deal."
        />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/70 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
              <tr>
                <th className="px-4 py-3">Customer / Deal</th>
                <th className="px-4 py-3">Value</th>
                <th className="px-4 py-3">Stage</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Interactions</th>
                <th className="px-4 py-3">Open Risks</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {deals.map((d) => (
                <tr key={d.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <Link href={`/deals/${d.id}`} className="font-semibold text-slate-900 hover:text-brand-500 dark:text-white">
                      {d.name}
                    </Link>
                    <div className="text-xs text-slate-500">
                      {d.customer} {d.owner_name ? `· ${d.owner_name}` : ""}
                    </div>
                  </td>
                  <td className="px-4 py-3 tabular-nums font-medium">{formatCurrency(d.value, d.currency)}</td>
                  <td className="px-4 py-3 text-xs">{d.stage}</td>
                  <td className="px-4 py-3">
                    <Badge tone={d.status === "won" ? "success" : d.status === "lost" ? "danger" : "brand"}>
                      {d.status}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 tabular-nums">{d.interaction_count}</td>
                  <td className="px-4 py-3 tabular-nums">
                    {d.open_risk_count > 0 ? <Badge tone="warning">{d.open_risk_count}</Badge> : "0"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <Link href={`/deals/${d.id}`} className="text-xs font-medium text-brand-500 hover:underline">
                        Open
                      </Link>
                      {canWrite && (
                        <button
                          aria-label={`Delete ${d.name}`}
                          onClick={() => setDeleteTarget(d)}
                          className="rounded p-1 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Deal">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createDeal.mutate();
          }}
          className="space-y-3"
        >
          <div>
            <label className="mb-1 block text-xs font-medium">Customer *</label>
            <Select required className="w-full" value={effectiveCustomerId} onChange={(e) => setCustomerId(e.target.value)}>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium">Deal Name *</label>
            <Input required value={dealName} onChange={(e) => setDealName(e.target.value)} placeholder="Enterprise Expansion" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium">Value (USD)</label>
              <Input type="number" min={0} value={dealValue} onChange={(e) => setDealValue(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Stage</label>
              <Select className="w-full" value={dealStage} onChange={(e) => setDealStage(e.target.value)}>
                <option value="discovery">Discovery</option>
                <option value="proposal">Proposal</option>
                <option value="negotiation">Negotiation</option>
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createDeal.isPending}>
              Create Deal
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!deleteTarget} onClose={() => setDeleteTarget(null)} title="Confirm Deal Deletion">
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Delete deal <strong>{deleteTarget?.name}</strong> and all stored interactions?
        </p>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
            Cancel
          </Button>
          <Button
            variant="danger"
            disabled={deleteDeal.isPending}
            onClick={() => deleteTarget && deleteDeal.mutate(deleteTarget.id)}
          >
            Confirm Delete
          </Button>
        </div>
      </Modal>
    </div>
  );
}
