"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus, UserCheck } from "lucide-react";
import { apiFetch, formatCurrency } from "@/lib/api";
import { useAuth, useToast } from "@/components/providers";
import { Badge, Button, Card, Input, Modal, PageHeader, Skeleton } from "@/components/ui/primitives";

export default function CustomerDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = user?.role !== "viewer";

  const [contactOpen, setContactOpen] = useState(false);
  const [cname, setCname] = useState("");
  const [cemail, setCemail] = useState("");
  const [crole, setCrole] = useState("");

  const { data, isLoading } = useQuery<any>({
    queryKey: ["customer-detail", id],
    queryFn: () => apiFetch(`/customers/${id}`),
  });

  const addContact = useMutation({
    mutationFn: () =>
      apiFetch(`/customers/${id}/contacts`, {
        method: "POST",
        body: JSON.stringify({ name: cname, email: cemail || null, role: crole || null }),
      }),
    onSuccess: () => {
      toast("Contact added", "success");
      setContactOpen(false);
      setCname("");
      setCemail("");
      setCrole("");
      qc.invalidateQueries({ queryKey: ["customer-detail", id] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  if (isLoading) return <Skeleton className="h-64" />;
  if (!data) return <Card>Customer not found.</Card>;

  const { customer, contacts, deals } = data;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 text-xs text-slate-500">
        <Link href="/customers" className="inline-flex items-center gap-1 hover:text-brand-500">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Customers
        </Link>
      </div>

      <PageHeader
        title={customer.name}
        description={`${customer.industry || "Industry N/A"} · ${customer.size_band || "Size N/A"}`}
        actions={
          canWrite && (
            <Button onClick={() => setContactOpen(true)}>
              <Plus className="h-4 w-4" /> Add Contact
            </Button>
          )
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-semibold">Contacts ({contacts.length})</h2>
          <div className="space-y-2">
            {contacts.length === 0 ? (
              <p className="text-xs text-slate-500">No contacts recorded yet.</p>
            ) : (
              contacts.map((c: any) => (
                <div key={c.id} className="flex items-center justify-between rounded-lg border border-slate-100 p-3 text-xs dark:border-slate-800">
                  <div className="flex items-center gap-2">
                    <UserCheck className="h-4 w-4 text-brand-500" />
                    <div>
                      <div className="font-medium">{c.name}</div>
                      <div className="text-slate-500">{c.email || "No email"}</div>
                    </div>
                  </div>
                  <Badge tone="neutral">{c.role || "Contact"}</Badge>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold">Deal History ({deals.length})</h2>
          <div className="space-y-2">
            {deals.map((d: any) => (
              <Link
                key={d.id}
                href={`/deals/${d.id}`}
                className="flex items-center justify-between rounded-lg border border-slate-100 p-3 text-xs hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60"
              >
                <div>
                  <div className="font-medium">{d.name}</div>
                  <div className="text-slate-500">Stage: {d.stage}</div>
                </div>
                <div className="text-right">
                  <div className="font-semibold tabular-nums">{formatCurrency(d.value, d.currency)}</div>
                  <Badge tone={d.status === "won" ? "success" : d.status === "lost" ? "danger" : "brand"}>
                    {d.status}
                  </Badge>
                </div>
              </Link>
            ))}
          </div>
        </Card>
      </div>

      <Modal open={contactOpen} onClose={() => setContactOpen(false)} title="Add Customer Contact">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addContact.mutate();
          }}
          className="space-y-3"
        >
          <div>
            <label className="mb-1 block text-xs font-medium">Name *</label>
            <Input required value={cname} onChange={(e) => setCname(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium">Email</label>
            <Input type="email" value={cemail} onChange={(e) => setCemail(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium">Role</label>
            <Input value={crole} onChange={(e) => setCrole(e.target.value)} placeholder="IT Manager" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setContactOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={addContact.isPending}>
              Add Contact
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
