import "@testing-library/jest-dom/vitest";
import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { Badge, Button, Card, EmptyState, Modal, PageHeader } from "@/components/ui/primitives";
import { formatCurrency } from "@/lib/api";

describe("UI Primitives & Helpers", () => {
  it("renders PageHeader with title, description, and action", () => {
    render(
      <PageHeader
        title="DealMind Test"
        description="Deterministic overview"
        actions={<Button>Run Check</Button>}
      />
    );
    expect(screen.getByText("DealMind Test")).toBeInTheDocument();
    expect(screen.getByText("Deterministic overview")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run Check" })).toBeInTheDocument();
  });

  it("renders Card, Badge, and EmptyState", () => {
    render(
      <Card>
        <Badge tone="warning">Limited Evidence</Badge>
        <EmptyState title="No items" description="Upload a transcript" />
      </Card>
    );
    expect(screen.getByText("Limited Evidence")).toBeInTheDocument();
    expect(screen.getByText("No items")).toBeInTheDocument();
  });

  it("opens and closes Modal via close button", () => {
    const onClose = vi.fn();
    render(
      <Modal open={true} onClose={onClose} title="Confirm Action">
        <p>Body text</p>
      </Modal>
    );
    expect(screen.getByText("Confirm Action")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Close dialog"));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("formats currency and preserves null as Unspecified", () => {
    expect(formatCurrency(500000)).toBe("$500,000");
    expect(formatCurrency(null)).toBe("Unspecified");
    expect(formatCurrency(undefined)).toBe("Unspecified");
  });
});
