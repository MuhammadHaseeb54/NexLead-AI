"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Calendar, DollarSign, GripVertical, History, Search } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  Input,
  LoadingSpinner,
  Modal,
  Select,
  Textarea,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

export default function PipelinePage() {
  const { toast } = useApp();
  const [board, setBoard] = useState<any>(null);
  const [analytics, setAnalytics] = useState<any>(null);
  const [reps, setReps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [tempFilter, setTempFilter] = useState("");
  const [repFilter, setRepFilter] = useState("");
  const [dragLeadId, setDragLeadId] = useState<number | null>(null);

  // Move / Close / Edit Deal modal
  const [moveModal, setMoveModal] = useState<{
    lead: any;
    targetStage: string;
    history?: any[];
  } | null>(null);
  const [dealValue, setDealValue] = useState("");
  const [closeDate, setCloseDate] = useState("");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);

  const loadBoard = useCallback(async () => {
    const params = new URLSearchParams();
    if (search.trim()) params.set("search", search.trim());
    if (tempFilter) params.set("temperature", tempFilter);
    if (repFilter) params.set("assigned_to_id", repFilter);
    try {
      const [res, an, users] = await Promise.all([
        apiRequest(`/api/pipeline?${params.toString()}`),
        apiRequest("/api/pipeline/analytics"),
        apiRequest<any[]>("/api/users").catch(() => []),
      ]);
      setBoard(res);
      setAnalytics(an);
      setReps(users || []);
    } catch (err: any) {
      toast(err.message || "Failed to load pipeline", "error");
    } finally {
      setLoading(false);
    }
  }, [search, tempFilter, repFilter, toast]);

  useEffect(() => {
    loadBoard();
  }, [loadBoard]);

  const executeStageMove = async (
    leadId: number,
    toStage: string,
    val?: number,
    expClose?: string,
    rsn?: string
  ) => {
    setSaving(true);
    try {
      await apiRequest(`/api/pipeline/${leadId}/stage`, {
        method: "PUT",
        body: JSON.stringify({
          to_stage: toStage,
          deal_value: val,
          expected_close_date: expClose ? new Date(expClose).toISOString() : undefined,
          reason: rsn || undefined,
        }),
      });
      toast(`Deal updated (${toStage})`, "success");
      setMoveModal(null);
      await loadBoard();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setSaving(false);
    }
  };

  const openDealHistoryModal = async (lead: any) => {
    const hist = await apiRequest<any[]>(`/api/pipeline/${lead.id}/history`).catch(() => []);
    setDealValue(String(lead.deal_value || 0));
    setCloseDate(lead.expected_close_date ? lead.expected_close_date.slice(0, 10) : "");
    setReason("");
    setMoveModal({ lead, targetStage: lead.pipeline_stage, history: hist });
  };

  const handleDrop = (stageName: string) => {
    if (!dragLeadId) return;
    const leadObj = board?.stages
      ?.flatMap((s: any) => s.leads)
      .find((l: any) => l.id === dragLeadId);
    setDragLeadId(null);
    if (!leadObj || leadObj.pipeline_stage === stageName) return;

    if (stageName === "Won" || stageName === "Lost") {
      setDealValue(String(leadObj.deal_value || 0));
      setCloseDate(leadObj.expected_close_date ? leadObj.expected_close_date.slice(0, 10) : "");
      setReason("");
      setMoveModal({ lead: leadObj, targetStage: stageName });
    } else {
      executeStageMove(leadObj.id, stageName);
    }
  };

  return (
    <AppShell
      title="Sales Pipeline"
      subtitle={
        board
          ? `${board.summary.total_deals} deals · Active Pipeline: $${board.summary.active_pipeline_value.toLocaleString()} · Won: $${board.summary.won_value.toLocaleString()}`
          : "Visual 8-stage CRM Kanban board with drag-and-drop persistence"
      }
    >
      <div className="space-y-4">
        {/* Pipeline Analytics Summary Bar */}
        {analytics && (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <Card className="p-3.5">
              <p className="text-[10px] uppercase text-slate-400 font-semibold">Active Deals</p>
              <p className="text-xl font-bold mt-0.5">{analytics.active_deals}</p>
            </Card>
            <Card className="p-3.5">
              <p className="text-[10px] uppercase text-slate-400 font-semibold">Avg Active Deal</p>
              <p className="text-xl font-bold mt-0.5">
                ${(analytics.avg_active_deal_value || 0).toLocaleString()}
              </p>
            </Card>
            <Card className="p-3.5">
              <p className="text-[10px] uppercase text-slate-400 font-semibold">Win Rate (Closed)</p>
              <p className="text-xl font-bold text-emerald-400 mt-0.5">
                {analytics.win_rate_of_closed}%
              </p>
            </Card>
            <Card className="p-3.5">
              <p className="text-[10px] uppercase text-slate-400 font-semibold">Won / Lost</p>
              <p className="text-xl font-bold mt-0.5">
                <span className="text-emerald-400">{analytics.won_deals}</span> /{" "}
                <span className="text-rose-400">{analytics.lost_deals}</span>
              </p>
            </Card>
            <Card className="p-3.5">
              <p className="text-[10px] uppercase text-slate-400 font-semibold">Stage Transitions</p>
              <p className="text-xl font-bold text-indigo-400 mt-0.5">
                {analytics.total_stage_transitions}
              </p>
            </Card>
          </div>
        )}

        <Card className="p-4 flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search deals..."
              className="pl-10"
            />
          </div>
          <Select
            className="w-40"
            value={tempFilter}
            onChange={(e) => setTempFilter(e.target.value)}
          >
            <option value="">All Temps</option>
            <option value="Hot">Hot</option>
            <option value="Warm">Warm</option>
            <option value="Cold">Cold</option>
          </Select>
          <Select
            className="w-44"
            value={repFilter}
            onChange={(e) => setRepFilter(e.target.value)}
          >
            <option value="">All Reps</option>
            {reps.map((r) => (
              <option key={r.id} value={r.id}>
                {r.full_name}
              </option>
            ))}
          </Select>
        </Card>

        {loading ? (
          <LoadingSpinner label="Loading Kanban pipeline..." />
        ) : (
          <div className="flex gap-4 overflow-x-auto pb-4">
            {(board?.stages || []).map((col: any) => (
              <div
                key={col.name}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => handleDrop(col.name)}
                className="w-72 shrink-0 rounded-2xl bg-slate-100/70 dark:bg-[#0d111a] border border-slate-200/80 dark:border-slate-800/80 flex flex-col max-h-[68vh]"
              >
                <div className="p-3.5 border-b border-slate-200 dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span
                        className="w-2.5 h-2.5 rounded-full"
                        style={{ backgroundColor: col.color }}
                      />
                      <h3 className="text-xs font-bold uppercase tracking-wider">
                        {col.name}
                      </h3>
                    </div>
                    <Badge>{col.count}</Badge>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1 flex items-center gap-1">
                    <DollarSign className="w-3 h-3" />
                    {col.total_value.toLocaleString()}
                  </p>
                </div>

                <div className="p-2.5 space-y-2.5 overflow-y-auto flex-1">
                  {col.leads.length === 0 ? (
                    <div className="py-8 text-center text-[11px] text-slate-400 border border-dashed border-slate-300 dark:border-slate-800 rounded-xl">
                      Drop lead here
                    </div>
                  ) : (
                    col.leads.map((lead: any) => (
                      <div
                        key={lead.id}
                        draggable
                        onDragStart={() => setDragLeadId(lead.id)}
                        className="p-3 rounded-xl bg-white dark:bg-[#111520] border border-slate-200/80 dark:border-slate-800 hover:border-indigo-500/50 cursor-grab active:cursor-grabbing shadow-sm transition"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <Link
                            href={`/leads/${lead.id}`}
                            className="text-xs font-semibold hover:text-indigo-400"
                          >
                            {lead.name}
                          </Link>
                          <div className="flex items-center gap-1">
                            <button
                              onClick={() => openDealHistoryModal(lead)}
                              title="Edit deal & stage history"
                              className="text-slate-400 hover:text-indigo-400"
                            >
                              <History className="w-3.5 h-3.5" />
                            </button>
                            <GripVertical className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                          </div>
                        </div>
                        <p className="text-[11px] text-slate-400 truncate mt-0.5">
                          {lead.job_title || "N/A"} · {lead.company || "No company"}
                        </p>
                        {lead.expected_close_date && (
                          <p className="text-[10px] text-slate-400 mt-1 flex items-center gap-1">
                            <Calendar className="w-3 h-3" /> Close:{" "}
                            {new Date(lead.expected_close_date).toLocaleDateString()}
                          </p>
                        )}
                        <div className="mt-2.5 flex items-center justify-between">
                          <Badge
                            tone={
                              lead.status === "Hot"
                                ? "hot"
                                : lead.status === "Warm"
                                ? "warm"
                                : "cold"
                            }
                          >
                            {lead.score} · {lead.status}
                          </Badge>
                          <span className="text-xs font-semibold text-emerald-400">
                            ${(lead.deal_value || 0).toLocaleString()}
                          </span>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <Modal
        open={Boolean(moveModal)}
        onClose={() => setMoveModal(null)}
        title={`Deal Details & Stage — ${moveModal?.lead?.name || ""}`}
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Stage</label>
            <Select
              value={moveModal?.targetStage || "New Lead"}
              onChange={(e) =>
                moveModal &&
                setMoveModal({ ...moveModal, targetStage: e.target.value })
              }
            >
              {(board?.stages || []).map((s: any) => (
                <option key={s.name} value={s.name}>
                  {s.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Deal Value ($)</label>
              <Input
                type="number"
                value={dealValue}
                onChange={(e) => setDealValue(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Expected Closing Date
              </label>
              <Input
                type="date"
                value={closeDate}
                onChange={(e) => setCloseDate(e.target.value)}
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              {moveModal?.targetStage === "Won"
                ? "Won Reason"
                : moveModal?.targetStage === "Lost"
                ? "Lost Reason"
                : "Stage Change Note"}
            </label>
            <Textarea
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Document key context or closing reason..."
            />
          </div>

          {moveModal?.history && moveModal.history.length > 0 && (
            <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-1.5">
              <p className="text-xs font-semibold text-slate-400 uppercase">
                Stage History ({moveModal.history.length})
              </p>
              <div className="max-h-32 overflow-y-auto space-y-1.5 text-xs">
                {moveModal.history.map((h: any) => (
                  <div key={h.id} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-900">
                    <span className="font-semibold">
                      {h.from_stage || "Start"} → {h.to_stage}
                    </span>{" "}
                    <span className="text-slate-400">
                      ({new Date(h.changed_at).toLocaleDateString()})
                    </span>
                    {h.reason && <p className="text-slate-400">{h.reason}</p>}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setMoveModal(null)}>
              Cancel
            </Button>
            <Button
              loading={saving}
              onClick={() =>
                moveModal &&
                executeStageMove(
                  moveModal.lead.id,
                  moveModal.targetStage,
                  Number(dealValue || 0),
                  closeDate,
                  reason
                )
              }
            >
              Save Stage Update
            </Button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
}
