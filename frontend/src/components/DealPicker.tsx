"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Deal } from "@/lib/types";
import { Select } from "@/components/ui/primitives";

export function useDealsList() {
  return useQuery<Deal[]>({
    queryKey: ["deals"],
    queryFn: () => apiFetch("/deals"),
  });
}

export function DealPicker({
  value,
  onChange,
}: {
  value: number | null;
  onChange: (dealId: number) => void;
}) {
  const { data: deals = [], isLoading } = useDealsList();

  if (isLoading) {
    return <span className="text-xs text-slate-400">Loading deals...</span>;
  }

  return (
    <Select
      aria-label="Select deal"
      value={value ?? ""}
      onChange={(e) => onChange(Number(e.target.value))}
      className="min-w-[260px]"
    >
      {deals.map((d) => (
        <option key={d.id} value={d.id}>
          {d.customer} — {d.name} ({d.status})
        </option>
      ))}
    </Select>
  );
}
