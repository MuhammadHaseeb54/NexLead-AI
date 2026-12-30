"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, RefreshCw, Sparkles, XCircle } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, LoadingSpinner } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

export default function LeadIntelligencePage() {
  const { user, toast } = useApp();
  const [leads, setLeads] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiRequest("/api/leads?page=1&page_size=50&sort_by=score&sort_dir=desc");
      setLeads(res.items || []);
      if (res.items?.length) {
        const sc = await apiRequest(`/api/scoring/${res.items[0].id}`);
        setSelected(sc);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const inspectLead = async (leadId: number) => {
    const sc = await apiRequest(`/api/scoring/${leadId}`);
    setSelected(sc);
  };

  const reEvaluateSelected = async () => {
    if (!selected) return;
    setEvaluating(true);
    try {
      const sc = await apiRequest(
        `/api/scoring/evaluate/${selected.lead_id}?include_ai_summary=true`,
        { method: "POST" }
      );
      setSelected(sc);
      toast("Score & AI summary updated", "success");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setEvaluating(false);
    }
  };

  const reEvaluateAll = async () => {
    setEvaluating(true);
    try {
      const res = await apiRequest("/api/scoring/evaluate-all", { method: "POST" });
      toast(`Re-scored ${res.evaluated_count} leads`, "success");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setEvaluating(false);
    }
  };

  return (
    <AppShell
      title="Lead Intelligence & Scoring"
      subtitle="Transparent 0-100 scoring breakdowns, purchase intent, customer fit, and next-best actions"
      actions={
        user?.role === "admin" ? (
          <Button size="sm" onClick={reEvaluateAll} loading={evaluating}>
            <RefreshCw className="w-4 h-4" /> Re-score All Leads
          </Button>
        ) : undefined
      }
    >
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card className="p-4 max-h-[76vh] overflow-y-auto space-y-2">
            <p className="text-xs font-semibold text-slate-400 uppercase px-2 mb-2">
              Ranked Leads ({leads.length})
            </p>
            {leads.map((l) => (
              <button
                key={l.id}
                onClick={() => inspectLead(l.id)}
                className={`w-full text-left p-3 rounded-xl border transition ${
                  selected?.lead_id === l.id
                    ? "bg-indigo-500/10 border-indigo-500/40"
                    : "border-slate-200/70 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/40"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold truncate">{l.name}</span>
                  <Badge
                    tone={
                      l.status === "Hot"
                        ? "hot"
                        : l.status === "Warm"
                        ? "warm"
                        : "cold"
                    }
                  >
                    {l.score}
                  </Badge>
                </div>
                <p className="text-xs text-slate-400 truncate mt-0.5">
                  {l.job_title || "N/A"} · {l.company || "No company"}
                </p>
              </button>
            ))}
          </Card>

          <Card className="lg:col-span-2 p-6">
            {selected ? (
              <div className="space-y-6">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <h2 className="text-xl font-bold">{selected.lead_name}</h2>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Qualification: <strong>{selected.qualification_status}</strong> ·
                      Intent: <strong>{selected.purchase_intent}</strong> · Fit:{" "}
                      <strong>{selected.customer_fit}</strong>
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={reEvaluateSelected}
                      loading={evaluating}
                    >
                      <Sparkles className="w-4 h-4" /> Refresh AI Summary
                    </Button>
                    <Link href={`/leads/${selected.lead_id}`}>
                      <Button size="sm">Open Full Profile</Button>
                    </Link>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="p-4 rounded-xl bg-indigo-500/10 border border-indigo-500/20">
                    <p className="text-[10px] text-indigo-400 uppercase font-bold">
                      Score
                    </p>
                    <p className="text-3xl font-black text-indigo-400">
                      {selected.total_score}
                      <span className="text-sm font-normal">/100</span>
                    </p>
                  </div>
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900">
                    <p className="text-[10px] text-slate-400 uppercase font-bold">
                      Category
                    </p>
                    <p className="text-lg font-bold mt-1">{selected.temperature}</p>
                  </div>
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900">
                    <p className="text-[10px] text-slate-400 uppercase font-bold">
                      Priority
                    </p>
                    <p className="text-lg font-bold mt-1">{selected.priority}</p>
                  </div>
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900">
                    <p className="text-[10px] text-slate-400 uppercase font-bold">
                      Est. Value
                    </p>
                    <p className="text-lg font-bold mt-1">
                      ${(selected.estimated_value || 0).toLocaleString()}
                    </p>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 space-y-2">
                  <p className="text-xs font-semibold text-indigo-400 uppercase">
                    AI Intelligence Summary & Next Action
                  </p>
                  <p className="text-sm">{selected.ai_summary}</p>
                  <p className="text-xs text-emerald-400 font-medium">
                    Recommended Action: {selected.recommended_action}
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <h3 className="text-xs font-semibold uppercase text-emerald-400 mb-2">
                      Positive Factors ({selected.positive_factors?.length || 0})
                    </h3>
                    <div className="space-y-2">
                      {(selected.positive_factors || []).map((f: any, i: number) => (
                        <div
                          key={i}
                          className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs flex items-start gap-2"
                        >
                          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                          <div>
                            <strong>+{f.points} pts</strong> — {f.explanation}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h3 className="text-xs font-semibold uppercase text-rose-400 mb-2">
                      Negative Factors ({selected.negative_factors?.length || 0})
                    </h3>
                    <div className="space-y-2">
                      {(selected.negative_factors || []).length === 0 ? (
                        <p className="text-xs text-slate-400">No negative deductions.</p>
                      ) : (
                        selected.negative_factors.map((f: any, i: number) => (
                          <div
                            key={i}
                            className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs flex items-start gap-2"
                          >
                            <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                            <div>
                              <strong>{f.points} pts</strong> — {f.explanation}
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-400">Select a lead to inspect its intelligence breakdown.</p>
            )}
          </Card>
        </div>
      )}
    </AppShell>
  );
}
