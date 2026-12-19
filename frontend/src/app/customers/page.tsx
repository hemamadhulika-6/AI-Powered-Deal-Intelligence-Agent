"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Edit2, Plus, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Customer } from "@/lib/types";
import { useAuth, useToast } from "@/components/providers";
import { Badge, Button, Card, EmptyState, Input, Modal, PageHeader, Skeleton } from "@/components/ui/primitives";

export default function CustomersPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = user?.role !== "viewer";

  const [q, setQ] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Customer | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Customer | null>(null);

  const [name, setName] = useState("");
  const [industry, setIndustry] = useState("");
  const [sizeBand, setSizeBand] = useState("");
  const [website, setWebsite] = useState("");
  const [notes, setNotes] = useState("");

  const { data: customers = [], isLoading } = useQuery<Customer[]>({
    queryKey: ["customers", q],
    queryFn: () => apiFetch(`/customers${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  });

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = { name, industry: industry || null, size_band: sizeBand || null, website: website || null, notes: notes || null };
      if (editing) {
        return apiFetch(`/customers/${editing.id}`, { method: "PATCH", body: JSON.stringify(payload) });
      }
      return apiFetch("/customers", { method: "POST", body: JSON.stringify(payload) });
    },
    onSuccess: () => {
      toast(editing ? "Customer updated" : "Customer created", "success");
      setModalOpen(false);
      qc.invalidateQueries({ queryKey: ["customers"] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => apiFetch(`/customers/${id}?confirm=true`, { method: "DELETE" }),
    onSuccess: () => {
      toast("Customer deleted", "success");
      setDeleteTarget(null);
      qc.invalidateQueries({ queryKey: ["customers"] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  const openCreate = () => {
    setEditing(null);
    setName("");
    setIndustry("");
    setSizeBand("");
    setWebsite("");
    setNotes("");
    setModalOpen(true);
  };

  const openEdit = (c: Customer) => {
    setEditing(c);
    setName(c.name);
    setIndustry(c.industry || "");
    setSizeBand(c.size_band || "");
    setWebsite(c.website || "");
    setNotes(c.notes || "");
    setModalOpen(true);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Customers"
        description="Manage accounts, contacts, and historical deal portfolios."
        actions={
          canWrite && (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" /> New Customer
            </Button>
          )
        }
      />

      <div className="flex items-center gap-3">
        <Input
          placeholder="Search customers by name or industry..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="max-w-sm"
        />
      </div>

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : customers.length === 0 ? (
        <EmptyState
          icon={<Building2 className="h-6 w-6" />}
          title="No customers found"
          description="Create your first customer account or clear your search filter."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {customers.map((c) => (
            <Card key={c.id} className="flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <Link href={`/customers/${c.id}`} className="text-base font-semibold hover:text-brand-500">
                    {c.name}
                  </Link>
                  {c.is_demo && <Badge tone="warning">Demo</Badge>}
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {c.industry || "Unspecified industry"} · {c.size_band || "Size N/A"}
                </p>
                {c.notes && <p className="mt-2 text-xs text-slate-600 dark:text-slate-300 line-clamp-2">{c.notes}</p>}
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-slate-800">
                <Badge tone="brand">{c.deal_count} deal(s)</Badge>
                <div className="flex items-center gap-1">
                  <Link href={`/customers/${c.id}`} className="px-2 py-1 text-xs font-medium text-brand-500 hover:underline">
                    View
                  </Link>
                  {canWrite && (
                    <>
                      <button
                        aria-label={`Edit ${c.name}`}
                        onClick={() => openEdit(c)}
                        className="rounded p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        <Edit2 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        aria-label={`Delete ${c.name}`}
                        onClick={() => setDeleteTarget(c)}
                        className="rounded p-1.5 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit Customer" : "New Customer"}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveMutation.mutate();
          }}
          className="space-y-3"
        >
          <div>
            <label className="mb-1 block text-xs font-medium">Name *</label>
            <Input required value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium">Industry</label>
              <Input value={industry} onChange={(e) => setIndustry(e.target.value)} placeholder="Enterprise Software" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Company Size</label>
              <Input value={sizeBand} onChange={(e) => setSizeBand(e.target.value)} placeholder="500-1000" />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium">Website</label>
            <Input value={website} onChange={(e) => setWebsite(e.target.value)} placeholder="https://example.com" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium">Notes</label>
            <Input value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending ? "Saving..." : "Save"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!deleteTarget} onClose={() => setDeleteTarget(null)} title="Confirm Customer Deletion">
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Delete <strong>{deleteTarget?.name}</strong> and its associated deals? This action cannot be undone.
        </p>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
            Cancel
          </Button>
          <Button
            variant="danger"
            disabled={deleteMutation.isPending}
            onClick={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
          >
            Confirm Delete
          </Button>
        </div>
      </Modal>
    </div>
  );
}
