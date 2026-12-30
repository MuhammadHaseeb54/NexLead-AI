"use client";

import React, { useEffect, useState } from "react";
import {
  BellRing,
  CalendarClock,
  CheckCircle2,
  ListPlus,
  Play,
  Plus,
  Send,
  Sparkles,
  Trash2,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSpinner,
  Modal,
  Select,
  Textarea,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

export default function ActivitiesPage() {
  const { toast } = useApp();
  const [activities, setActivities] = useState<any[]>([]);
  const [sequences, setSequences] = useState<any[]>([]);
  const [leads, setLeads] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [createOpen, setCreateOpen] = useState(false);
  const [enrollOpen, setEnrollOpen] = useState(false);
  const [seqModalOpen, setSeqModalOpen] = useState(false);
  const [leadId, setLeadId] = useState("");
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [dueDate, setDueDate] = useState(
    new Date(Date.now() + 86400000).toISOString().slice(0, 16)
  );
  const [seqId, setSeqId] = useState("");

  // Custom Sequence Builder state
  const [newSeqName, setNewSeqName] = useState("");
  const [newSeqDesc, setNewSeqDesc] = useState("");
  const [newSeqSteps, setNewSeqSteps] = useState([
    { day_offset: 1, channel: "email", title: "Day 1: Initial Outreach", template_prompt: "Personalized introduction" },
    { day_offset: 3, channel: "email", title: "Day 3: First Follow-up", template_prompt: "Share key value & proof point" },
    { day_offset: 5, channel: "email", title: "Day 5: Service Breakdown", template_prompt: "Outline pricing and onboarding" },
    { day_offset: 7, channel: "email", title: "Day 7: Final Check-in", template_prompt: "Offer 10-min call or polite close" },
  ]);

  const load = async () => {
    setLoading(true);
    try {
      const [acts, seqs, lds] = await Promise.all([
        apiRequest<any[]>("/api/activities"),
        apiRequest<any[]>("/api/sequences"),
        apiRequest<any>("/api/leads?page=1&page_size=100"),
      ]);
      setActivities(acts);
      setSequences(seqs);
      setLeads(lds.items || []);
      if (lds.items?.length && !leadId) setLeadId(String(lds.items[0].id));
      if (seqs.length && !seqId) setSeqId(String(seqs[0].id));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/api/activities", {
        method: "POST",
        body: JSON.stringify({
          lead_id: Number(leadId),
          title,
          description: desc,
          due_date: new Date(dueDate).toISOString(),
          requires_approval: true,
        }),
      });
      toast("Follow-up scheduled", "success");
      setCreateOpen(false);
      setTitle("");
      setDesc("");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleCreateSequence = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/api/sequences", {
        method: "POST",
        body: JSON.stringify({
          name: newSeqName,
          description: newSeqDesc,
          steps: newSeqSteps.map((s) => ({
            ...s,
            day_offset: Number(s.day_offset),
          })),
        }),
      });
      toast("Custom follow-up sequence created", "success");
      setSeqModalOpen(false);
      setNewSeqName("");
      setNewSeqDesc("");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleDeleteSequence = async (id: number) => {
    if (!confirm("Delete this sequence template?")) return;
    await apiRequest(`/api/sequences/${id}`, { method: "DELETE" });
    toast("Sequence deleted", "info");
    load();
  };

  const handleEnroll = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiRequest<any>(`/api/sequences/${seqId}/enroll`, {
        method: "POST",
        body: JSON.stringify({ lead_id: Number(leadId) }),
      });
      toast(`Enrolled lead in ${res.scheduled_count}-step follow-up sequence`, "success");
      setEnrollOpen(false);
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleApprove = async (id: number) => {
    try {
      await apiRequest(`/api/activities/${id}/approve`, { method: "POST" });
      toast("Follow-up approved for outreach", "success");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleSendApproved = async (id: number) => {
    try {
      const res = await apiRequest<any>(`/api/activities/${id}/send`, {
        method: "POST",
      });
      toast(res.delivery?.note || "Follow-up dispatched", "success");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleDraft = async (id: number) => {
    try {
      await apiRequest(`/api/activities/${id}/generate-draft`, { method: "POST" });
      toast("AI follow-up draft generated", "success");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleStatus = async (id: number, status: string, responded?: boolean) => {
    await apiRequest(`/api/activities/${id}`, {
      method: "PUT",
      body: JSON.stringify({
        status,
        ...(responded !== undefined ? { customer_responded: responded } : {}),
      }),
    });
    toast(`Updated status to ${status}`, "success");
    load();
  };

  const checkReminders = async () => {
    const res = await apiRequest<any>("/api/activities/check-reminders", {
      method: "POST",
    });
    toast(`Checked ${res.checked} due items; ${res.notifications_created} new alerts`, "info");
  };

  return (
    <AppShell
      title="Follow-Up Automation & Activities"
      subtitle="Configurable multi-day sequences (Day 1/3/5/7), approval gates, email dispatch, and customer response tracking"
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" onClick={checkReminders}>
            <BellRing className="w-4 h-4" /> Reminders
          </Button>
          <Button size="sm" variant="outline" onClick={() => setSeqModalOpen(true)}>
            <ListPlus className="w-4 h-4" /> New Sequence
          </Button>
          <Button size="sm" variant="secondary" onClick={() => setEnrollOpen(true)}>
            <Play className="w-4 h-4" /> Enroll Lead
          </Button>
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="w-4 h-4" /> Schedule
          </Button>
        </div>
      }
    >
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sequences.map((s) => (
            <Card key={s.id} className="p-5">
              <div className="flex items-center justify-between mb-2">
                <h3 className="text-sm font-bold">{s.name}</h3>
                <div className="flex items-center gap-2">
                  <Badge tone="indigo">{s.steps?.length || 0} Steps</Badge>
                  <button
                    onClick={() => handleDeleteSequence(s.id)}
                    className="text-slate-400 hover:text-rose-400"
                    title="Delete sequence"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              <p className="text-xs text-slate-400 mb-3">{s.description}</p>
              <div className="flex flex-wrap gap-1.5">
                {(s.steps || []).map((st: any, idx: number) => (
                  <Badge key={idx} tone="cyan">
                    Day {st.day_offset}: {st.title.replace(/^Day \d+:\s*/i, "")}
                  </Badge>
                ))}
              </div>
            </Card>
          ))}
        </div>

        <Card className="overflow-hidden">
          {loading ? (
            <LoadingSpinner />
          ) : activities.length === 0 ? (
            <EmptyState
              icon={<CalendarClock className="w-7 h-7" />}
              title="No follow-ups scheduled"
              description="Enroll a lead into a nurture sequence or create a manual follow-up with approval gating."
              action={<Button onClick={() => setEnrollOpen(true)}>Enroll Lead in Sequence</Button>}
            />
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {activities.map((a) => (
                <div key={a.id} className="p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-sm">{a.title}</span>
                      <Badge
                        tone={
                          a.status === "completed" || a.status === "sent"
                            ? "success"
                            : a.status === "approved"
                            ? "cyan"
                            : a.status === "cancelled"
                            ? "cold"
                            : a.is_overdue
                            ? "hot"
                            : "warm"
                        }
                      >
                        {a.status}
                      </Badge>
                      {a.customer_responded && (
                        <Badge tone="success">Customer Responded</Badge>
                      )}
                    </div>
                    <p className="text-xs text-slate-400">
                      Lead: <strong>{a.lead_name}</strong> ({a.lead_email || "No email"}) · Due{" "}
                      {new Date(a.due_date).toLocaleString()}
                    </p>
                    {a.draft_message && (
                      <p className="mt-2 p-3 rounded-xl bg-slate-50 dark:bg-slate-900 text-xs text-slate-300 whitespace-pre-wrap max-w-2xl">
                        {a.draft_message}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Button size="sm" variant="ghost" onClick={() => handleDraft(a.id)}>
                      <Sparkles className="w-3.5 h-3.5" /> AI Draft
                    </Button>
                    {a.status === "pending" && (
                      <Button size="sm" variant="secondary" onClick={() => handleApprove(a.id)}>
                        Approve
                      </Button>
                    )}
                    {a.status === "approved" && (
                      <Button size="sm" onClick={() => handleSendApproved(a.id)}>
                        <Send className="w-3.5 h-3.5" /> Send Email
                      </Button>
                    )}
                    {a.status !== "completed" && a.status !== "cancelled" && a.status !== "sent" && (
                      <>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleStatus(a.id, "completed", true)}
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" /> Complete
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleStatus(a.id, "cancelled")}
                        >
                          <XCircle className="w-3.5 h-3.5 text-rose-400" /> Cancel
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Create Manual Follow-Up */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Schedule Follow-Up">
        <form onSubmit={handleCreate} className="space-y-4">
          <Select value={leadId} onChange={(e) => setLeadId(e.target.value)}>
            {leads.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name} ({l.email || "No email"})
              </option>
            ))}
          </Select>
          <Input
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Follow-up title"
          />
          <Input
            type="datetime-local"
            required
            value={dueDate}
            onChange={(e) => setDueDate(e.target.value)}
          />
          <Textarea
            rows={3}
            value={desc}
            onChange={(e) => setDesc(e.target.value)}
            placeholder="Context / agenda"
          />
          <Button type="submit" className="w-full">
            Schedule (Approval Gated)
          </Button>
        </form>
      </Modal>

      {/* Enroll Lead in Sequence */}
      <Modal open={enrollOpen} onClose={() => setEnrollOpen(false)} title="Enroll Lead in Sequence">
        <form onSubmit={handleEnroll} className="space-y-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Lead</label>
            <Select value={leadId} onChange={(e) => setLeadId(e.target.value)}>
              {leads.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} ({l.status})
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Sequence Template</label>
            <Select value={seqId} onChange={(e) => setSeqId(e.target.value)}>
              {sequences.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
          </div>
          <Button type="submit" className="w-full">
            Enroll & Generate Schedule
          </Button>
        </form>
      </Modal>

      {/* Custom Multi-Day Sequence Builder */}
      <Modal
        open={seqModalOpen}
        onClose={() => setSeqModalOpen(false)}
        title="Create Custom Follow-Up Sequence"
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleCreateSequence} className="space-y-4">
          <Input
            required
            placeholder="Sequence Name (e.g., Enterprise 10-Day Nurture)"
            value={newSeqName}
            onChange={(e) => setNewSeqName(e.target.value)}
          />
          <Input
            placeholder="Description"
            value={newSeqDesc}
            onChange={(e) => setNewSeqDesc(e.target.value)}
          />
          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-semibold text-slate-400 uppercase">
                Sequence Steps ({newSeqSteps.length})
              </p>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() =>
                  setNewSeqSteps([
                    ...newSeqSteps,
                    {
                      day_offset: (newSeqSteps[newSeqSteps.length - 1]?.day_offset || 0) + 2,
                      channel: "email",
                      title: `Day ${(newSeqSteps[newSeqSteps.length - 1]?.day_offset || 0) + 2}: Follow-up`,
                      template_prompt: "Check in with tailored value",
                    },
                  ])
                }
              >
                <Plus className="w-3.5 h-3.5" /> Add Step
              </Button>
            </div>
            {newSeqSteps.map((st, idx) => (
              <div
                key={idx}
                className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 grid grid-cols-12 gap-2 items-center"
              >
                <Input
                  className="col-span-2"
                  type="number"
                  min={0}
                  max={90}
                  value={st.day_offset}
                  onChange={(e) => {
                    const cp = [...newSeqSteps];
                    cp[idx] = { ...cp[idx], day_offset: Number(e.target.value) };
                    setNewSeqSteps(cp);
                  }}
                />
                <Input
                  className="col-span-4"
                  value={st.title}
                  onChange={(e) => {
                    const cp = [...newSeqSteps];
                    cp[idx] = { ...cp[idx], title: e.target.value };
                    setNewSeqSteps(cp);
                  }}
                  placeholder="Step title"
                />
                <Input
                  className="col-span-5"
                  value={st.template_prompt}
                  onChange={(e) => {
                    const cp = [...newSeqSteps];
                    cp[idx] = { ...cp[idx], template_prompt: e.target.value };
                    setNewSeqSteps(cp);
                  }}
                  placeholder="Messaging focus"
                />
                <button
                  type="button"
                  disabled={newSeqSteps.length <= 1}
                  onClick={() =>
                    setNewSeqSteps(newSeqSteps.filter((_, i) => i !== idx))
                  }
                  className="col-span-1 text-slate-400 hover:text-rose-400 disabled:opacity-30"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
          <Button type="submit" className="w-full">
            Save Sequence Template
          </Button>
        </form>
      </Modal>
    </AppShell>
  );
}
