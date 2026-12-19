"use client";

import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MessageSquare, Plus, Send } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useToast } from "@/components/providers";
import { DealPicker, useDealsList } from "@/components/DealPicker";
import { Badge, Button, Card, Input, Modal, PageHeader } from "@/components/ui/primitives";

const SUGGESTED_PROMPTS = [
  "What were the customer's previous objections?",
  "What security concerns were raised?",
  "Which competitors are they evaluating?",
  "What colour is their helicopter?",
];

export default function ChatPage() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const { data: deals = [] } = useDealsList();

  const [dealId, setDealId] = useState<number | null>(null);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<any[]>([]);
  const [sourceModal, setSourceModal] = useState<any | null>(null);

  useEffect(() => {
    if (!dealId && deals.length > 0) {
      const params = new URLSearchParams(window.location.search);
      const fromUrl = Number(params.get("deal_id"));
      setDealId(fromUrl && deals.some((d) => d.id === fromUrl) ? fromUrl : deals[0].id);
    }
  }, [deals, dealId]);

  const { data: sessions = [] } = useQuery<any[]>({
    queryKey: ["chat-sessions", dealId],
    queryFn: () => apiFetch(`/chat/sessions?deal_id=${dealId}`),
    enabled: !!dealId,
  });

  const loadSession = async (sid: number) => {
    setSessionId(sid);
    const msgs = await apiFetch<any[]>(`/chat/sessions/${sid}/messages`);
    const paired: any[] = [];
    for (let i = 0; i < msgs.length; i++) {
      if (msgs[i].role === "user") {
        const next = msgs[i + 1]?.role === "assistant" ? msgs[i + 1] : null;
        paired.push({ question: msgs[i].content, response: next });
        if (next) i++;
      }
    }
    setTurns(paired);
  };

  const askMut = useMutation({
    mutationFn: (qText: string) =>
      apiFetch<any>("/chat", {
        method: "POST",
        body: JSON.stringify({ deal_id: dealId, session_id: sessionId, question: qText }),
      }),
    onSuccess: (res, qText) => {
      setSessionId(res.session_id);
      setTurns((prev) => [...prev, { question: qText, response: res }]);
      setQuestion("");
      qc.invalidateQueries({ queryKey: ["chat-sessions", dealId] });
    },
    onError: (e: Error) => toast(e.message, "error"),
  });

  const openCitation = async (interactionId: number) => {
    try {
      const detail = await apiFetch<any>(`/interactions/${interactionId}`);
      setSourceModal(detail);
    } catch (e) {
      toast(e instanceof Error ? e.message : "Could not load source", "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Deal Intelligence Chat"
        description="Strictly scoped to one deal at a time. Confirmed facts are cited and separated from correlational recommendations."
        actions={
          <DealPicker
            value={dealId}
            onChange={(id) => {
              setDealId(id);
              setSessionId(null);
              setTurns([]);
            }}
          />
        }
      />

      <div className="grid gap-6 lg:grid-cols-4">
        <Card className="lg:col-span-1 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase text-slate-400">Sessions</h2>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setSessionId(null);
                setTurns([]);
              }}
            >
              <Plus className="h-3.5 w-3.5" /> New
            </Button>
          </div>
          <div className="space-y-1.5">
            {sessions.length === 0 ? (
              <p className="text-xs text-slate-400">No saved sessions yet.</p>
            ) : (
              sessions.map((s) => (
                <button
                  key={s.id}
                  onClick={() => loadSession(s.id)}
                  className={`w-full rounded-lg px-3 py-2 text-left text-xs truncate ${
                    sessionId === s.id
                      ? "bg-brand-50 text-brand-700 font-medium dark:bg-brand-700/20 dark:text-blue-200"
                      : "hover:bg-slate-100 dark:hover:bg-slate-800"
                  }`}
                >
                  <MessageSquare className="inline h-3 w-3 mr-1.5" />
                  {s.title}
                </button>
              ))
            )}
          </div>

          <div className="border-t border-slate-100 pt-3 dark:border-slate-800">
            <h3 className="mb-2 text-xs font-semibold uppercase text-slate-400">Suggested Prompts</h3>
            <div className="space-y-1.5">
              {SUGGESTED_PROMPTS.map((p) => (
                <button
                  key={p}
                  onClick={() => askMut.mutate(p)}
                  disabled={!dealId || askMut.isPending}
                  className="block w-full rounded-lg border border-slate-200 px-2.5 py-2 text-left text-[11px] hover:border-brand-500 dark:border-slate-800"
                >
                  {p}
                </button>
              ))}
            </div>
          </div>
        </Card>

        <Card className="lg:col-span-3 flex flex-col min-h-[520px]">
          <div className="flex-1 space-y-5 overflow-y-auto pb-4">
            {turns.length === 0 ? (
              <div className="py-16 text-center text-xs text-slate-500">
                Ask a question about this deal or pick a suggested prompt on the left.
              </div>
            ) : (
              turns.map((t, idx) => (
                <div key={idx} className="space-y-3">
                  <div className="flex justify-end">
                    <div className="max-w-xl rounded-xl bg-brand-500 px-4 py-2.5 text-sm text-white">
                      {t.question}
                    </div>
                  </div>
                  {t.response && (
                    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-xs space-y-3 dark:border-slate-800 dark:bg-slate-950">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-sm text-slate-900 dark:text-white">
                          {t.response.answer || t.response.content}
                        </span>
                        <Badge tone="brand">{t.response.mode}</Badge>
                      </div>

                      {t.response.confirmed_facts?.length > 0 && (
                        <div>
                          <div className="mb-1 font-semibold uppercase text-[11px] text-emerald-700 dark:text-emerald-400">
                            Confirmed Facts (From Stored Deal History)
                          </div>
                          <ul className="list-disc pl-5 space-y-1">
                            {t.response.confirmed_facts.map((f: string, fi: number) => (
                              <li key={fi}>{f}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {t.response.recommendations?.length > 0 && (
                        <div>
                          <div className="mb-1 font-semibold uppercase text-[11px] text-amber-700 dark:text-amber-400">
                            Recommendations (Historical Association Only, Not Causation)
                          </div>
                          <ul className="list-disc pl-5 space-y-1">
                            {t.response.recommendations.map((r: string, ri: number) => (
                              <li key={ri}>{r}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {t.response.citations?.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {t.response.citations.map((c: any) => (
                            <button
                              key={c.interaction_id}
                              onClick={() => openCitation(c.interaction_id)}
                              className="rounded-md border border-brand-200 bg-white px-2 py-1 text-[11px] text-brand-700 hover:bg-brand-50 dark:border-brand-700/40 dark:bg-slate-900 dark:text-blue-300"
                            >
                              [{c.date} · {c.source_name}]
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (question.trim() && dealId) askMut.mutate(question.trim());
            }}
            className="flex items-center gap-2 border-t border-slate-200 pt-3 dark:border-slate-800"
          >
            <Input
              placeholder="Ask about objections, security, competitors, or commitments for this deal..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <Button type="submit" disabled={!dealId || !question.trim() || askMut.isPending}>
              <Send className="h-4 w-4" /> Ask
            </Button>
          </form>
        </Card>
      </div>

      <Modal
        open={!!sourceModal}
        onClose={() => setSourceModal(null)}
        title={sourceModal ? `Source: [${sourceModal.date} · ${sourceModal.source_name}]` : ""}
      >
        {sourceModal && (
          <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-950">
            {sourceModal.raw_text}
          </pre>
        )}
      </Modal>
    </div>
  );
}
