"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Ban,
  CheckCircle2,
  Edit3,
  Mail,
  MessageSquarePlus,
  RefreshCw,
  Sparkles,
  Trash2,
  TrendingUp,
  XCircle,
} from "lucide-react";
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

export default function LeadDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { toast } = useApp();
  const [profile, setProfile] = useState<any>(null);
  const [reps, setReps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [savingNote, setSavingNote] = useState(false);
  const [scoring, setScoring] = useState(false);
  const [predicting, setPredicting] = useState(false);

  // Edit Lead Modal state
  const [editOpen, setEditOpen] = useState(false);
  const [editForm, setEditForm] = useState<any>({});
  const [savingEdit, setSavingEdit] = useState(false);

  const loadProfile = useCallback(async () => {
    try {
      const [res, users] = await Promise.all([
        apiRequest(`/api/leads/${id}/profile`),
        apiRequest<any[]>("/api/users").catch(() => []),
      ]);
      setProfile(res);
      setReps(users || []);
    } catch (err: any) {
      toast(err.message || "Failed to load lead profile", "error");
    } finally {
      setLoading(false);
    }
  }, [id, toast]);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const openEditModal = () => {
    if (!profile?.lead) return;
    const l = profile.lead;
    setEditForm({
      name: l.name || "",
      email: l.email || "",
      phone: l.phone || "",
      company: l.company || "",
      job_title: l.job_title || "",
      company_size: l.company_size !== null && l.company_size !== undefined ? String(l.company_size) : "",
      industry: l.industry || "",
      website: l.website || "",
      location: l.location || "",
      lead_source: l.lead_source || "",
      budget: l.budget !== null && l.budget !== undefined ? String(l.budget) : "",
      deal_value: String(l.deal_value || 0),
      assigned_to_id: l.assigned_to_id ? String(l.assigned_to_id) : "",
      expected_close_date: l.expected_close_date ? l.expected_close_date.slice(0, 10) : "",
      business_requirements: l.business_requirements || "",
    });
    setEditOpen(true);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingEdit(true);
    try {
      const payload: any = {
        name: editForm.name,
        email: editForm.email || null,
        phone: editForm.phone || null,
        company: editForm.company || null,
        job_title: editForm.job_title || null,
        company_size: editForm.company_size !== "" ? Number(editForm.company_size) : null,
        industry: editForm.industry || null,
        website: editForm.website || null,
        location: editForm.location || null,
        lead_source: editForm.lead_source || null,
        budget: editForm.budget !== "" ? Number(editForm.budget) : null,
        deal_value: editForm.deal_value !== "" ? Number(editForm.deal_value) : 0,
        assigned_to_id: editForm.assigned_to_id ? Number(editForm.assigned_to_id) : null,
        expected_close_date: editForm.expected_close_date
          ? new Date(editForm.expected_close_date).toISOString()
          : null,
        business_requirements: editForm.business_requirements || null,
      };
      await apiRequest(`/api/leads/${id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      toast("Lead updated and re-scored", "success");
      setEditOpen(false);
      await loadProfile();
    } catch (err: any) {
      toast(err.message || "Update failed", "error");
    } finally {
      setSavingEdit(false);
    }
  };

  const handleRescore = async () => {
    setScoring(true);
    try {
      await apiRequest(`/api/scoring/evaluate/${id}?include_ai_summary=true`, {
        method: "POST",
      });
      toast("Lead re-evaluated with AI summary", "success");
      await loadProfile();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setScoring(false);
    }
  };

  const handlePredict = async () => {
    setPredicting(true);
    try {
      await apiRequest(`/api/predictions/lead/${id}`, { method: "POST" });
      toast("Conversion prediction updated", "success");
      await loadProfile();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setPredicting(false);
    }
  };

  const handleStageChange = async (newStage: string) => {
    try {
      await apiRequest(`/api/pipeline/${id}/stage`, {
        method: "PUT",
        body: JSON.stringify({ to_stage: newStage }),
      });
      toast(`Moved to ${newStage}`, "success");
      loadProfile();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteContent.trim()) return;
    setSavingNote(true);
    try {
      await apiRequest(`/api/leads/${id}/notes`, {
        method: "POST",
        body: JSON.stringify({
          title: noteTitle.trim() || "Sales Note",
          content: noteContent.trim(),
          interaction_type: "note",
        }),
      });
      setNoteTitle("");
      setNoteContent("");
      toast("Note added to timeline", "success");
      loadProfile();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setSavingNote(false);
    }
  };

  const handleOptOut = async () => {
    if (!confirm("Mark this lead as opted out and cancel pending follow-ups?")) return;
    await apiRequest(`/api/integrations/unsubscribe/${id}`, { method: "POST" });
    toast("Lead marked as opted out", "info");
    loadProfile();
  };

  const handleDelete = async () => {
    if (!confirm("Permanently delete this lead?")) return;
    await apiRequest(`/api/leads/${id}`, { method: "DELETE" });
    toast("Lead deleted", "info");
    router.replace("/leads");
  };

  if (loading) {
    return (
      <AppShell title="Customer Intelligence Profile">
        <LoadingSpinner />
      </AppShell>
    );
  }
  if (!profile) {
    return (
      <AppShell title="Lead Not Found">
        <Card className="p-8 text-center">
          <p className="text-sm text-slate-400">This lead could not be loaded.</p>
          <Link href="/leads" className="mt-4 inline-block">
            <Button>Back to Leads</Button>
          </Link>
        </Card>
      </AppShell>
    );
  }

  const { lead, score_breakdown: sb, latest_prediction: pred, timeline } = profile;

  return (
    <AppShell
      title={lead.name}
      subtitle={`${lead.job_title || "No title"} · ${lead.company || "No company"} · ${lead.email || "No email"}`}
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/leads">
            <Button size="sm" variant="ghost">
              <ArrowLeft className="w-4 h-4" /> Back
            </Button>
          </Link>
          <Button size="sm" variant="outline" onClick={openEditModal}>
            <Edit3 className="w-4 h-4" /> Edit Lead
          </Button>
          <Link href={`/outreach?leadId=${lead.id}`}>
            <Button size="sm" variant="secondary">
              <Mail className="w-4 h-4" /> Outreach
            </Button>
          </Link>
          <Button size="sm" onClick={handleRescore} loading={scoring}>
            <RefreshCw className="w-4 h-4" /> AI Re-score
          </Button>
        </div>
      }
    >
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="space-y-6">
          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div>
                <p className="text-xs text-slate-400 uppercase font-semibold">
                  Lead Score
                </p>
                <p className="text-4xl font-bold text-indigo-500 mt-1">
                  {lead.score}
                  <span className="text-base text-slate-400 font-normal">/100</span>
                </p>
              </div>
              <div className="text-right space-y-1">
                <Badge
                  tone={
                    lead.status === "Hot"
                      ? "hot"
                      : lead.status === "Warm"
                      ? "warm"
                      : "cold"
                  }
                >
                  {lead.status}
                </Badge>
                <p className="text-xs text-slate-400">{lead.qualification_status}</p>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2.5 text-xs mb-4">
              <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900">
                <span className="text-slate-400">Intent:</span>{" "}
                <strong>{lead.purchase_intent}</strong>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900">
                <span className="text-slate-400">Priority:</span>{" "}
                <strong>{lead.priority}</strong>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900">
                <span className="text-slate-400">Fit:</span>{" "}
                <strong>{sb?.customer_fit || "N/A"}</strong>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900">
                <span className="text-slate-400">Deal Value:</span>{" "}
                <strong>${(lead.deal_value || 0).toLocaleString()}</strong>
              </div>
            </div>

            <div className="mb-4">
              <label className="block text-xs text-slate-400 mb-1">
                Pipeline Stage
              </label>
              <Select
                value={lead.pipeline_stage}
                onChange={(e) => handleStageChange(e.target.value)}
              >
                {[
                  "New Lead",
                  "Qualified",
                  "Contacted",
                  "Interested",
                  "Meeting Scheduled",
                  "Negotiation",
                  "Won",
                  "Lost",
                ].map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </Select>
            </div>

            {lead.recommended_action && (
              <div className="p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/25 text-xs">
                <p className="font-semibold text-indigo-400 mb-0.5 flex items-center gap-1">
                  <Sparkles className="w-3.5 h-3.5" /> Recommended Next Action
                </p>
                <p>{lead.recommended_action}</p>
              </div>
            )}
          </Card>

          <Card className="p-6 space-y-3">
            <h3 className="text-sm font-semibold">Explainable Scoring Factors</h3>
            <div className="space-y-2">
              {(sb?.positive_factors || []).map((f: any, i: number) => (
                <div
                  key={i}
                  className="p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs flex items-start gap-2"
                >
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-semibold text-emerald-400">
                      +{f.points} pts
                    </span>{" "}
                    — {f.explanation}
                  </div>
                </div>
              ))}
              {(sb?.negative_factors || []).map((f: any, i: number) => (
                <div
                  key={i}
                  className="p-2.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs flex items-start gap-2"
                >
                  <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-semibold text-rose-400">
                      {f.points} pts
                    </span>{" "}
                    — {f.explanation}
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold flex items-center gap-1.5">
                <TrendingUp className="w-4 h-4 text-cyan-400" /> Conversion Prediction
              </h3>
              <Button size="sm" variant="outline" onClick={handlePredict} loading={predicting}>
                Run
              </Button>
            </div>
            {pred ? (
              <div className="space-y-2 text-xs">
                <p className="text-2xl font-bold text-cyan-400">
                  {Math.round(pred.conversion_probability * 100)}%
                </p>
                <p className="text-slate-400">
                  Model: <strong>{pred.model_name}</strong>
                </p>
                <p className="text-slate-400">{pred.confidence_level}</p>
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Click Run to compute conversion probability.
              </p>
            )}
          </Card>

          <Card className="p-5 flex gap-2">
            <Button
              variant="outline"
              size="sm"
              className="flex-1"
              onClick={handleOptOut}
              disabled={lead.opted_out}
            >
              <Ban className="w-3.5 h-3.5" />{" "}
              {lead.opted_out ? "Opted Out" : "Opt-Out"}
            </Button>
            <Button variant="danger" size="sm" onClick={handleDelete}>
              <Trash2 className="w-3.5 h-3.5" /> Delete
            </Button>
          </Card>
        </div>

        <div className="lg:col-span-2 space-y-6">
          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-2">AI Customer Summary</h3>
            <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
              {lead.ai_summary || "Click AI Re-score to generate a factual customer summary."}
            </p>
            <div className="mt-4 pt-4 border-t border-slate-200 dark:border-slate-800 grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
              <div>
                <p className="text-slate-400">Phone</p>
                <p className="font-medium mt-0.5">{lead.phone || "—"}</p>
              </div>
              <div>
                <p className="text-slate-400">Fleet / Size</p>
                <p className="font-medium mt-0.5">{lead.company_size ?? "—"}</p>
              </div>
              <div>
                <p className="text-slate-400">Industry</p>
                <p className="font-medium mt-0.5">{lead.industry || "—"}</p>
              </div>
              <div>
                <p className="text-slate-400">Assigned Rep</p>
                <p className="font-medium mt-0.5">{lead.assigned_to_name || "Unassigned"}</p>
              </div>
              <div>
                <p className="text-slate-400">Location</p>
                <p className="font-medium mt-0.5">{lead.location || "—"}</p>
              </div>
              <div>
                <p className="text-slate-400">Budget</p>
                <p className="font-medium mt-0.5">
                  {lead.budget ? `$${lead.budget.toLocaleString()}` : "—"}
                </p>
              </div>
              <div>
                <p className="text-slate-400">Expected Close</p>
                <p className="font-medium mt-0.5">
                  {lead.expected_close_date
                    ? new Date(lead.expected_close_date).toLocaleDateString()
                    : "—"}
                </p>
              </div>
              <div>
                <p className="text-slate-400">Source</p>
                <p className="font-medium mt-0.5">{lead.lead_source || "—"}</p>
              </div>
            </div>
            {lead.business_requirements && (
              <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 text-xs">
                <p className="text-slate-400 mb-1">Business Requirements</p>
                <p className="text-slate-300">{lead.business_requirements}</p>
              </div>
            )}
          </Card>

          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
              <MessageSquarePlus className="w-4 h-4 text-indigo-400" /> Add Customer Note
            </h3>
            <form onSubmit={handleAddNote} className="space-y-3">
              <Input
                value={noteTitle}
                onChange={(e) => setNoteTitle(e.target.value)}
                placeholder="Note title (e.g., Discovery Call Recap)"
              />
              <Textarea
                rows={3}
                value={noteContent}
                onChange={(e) => setNoteContent(e.target.value)}
                placeholder="Log customer pain points, budget discussion, or commitments..."
              />
              <Button type="submit" size="sm" loading={savingNote}>
                Save Note
              </Button>
            </form>
          </Card>

          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-4">
              Unified Customer Timeline ({timeline.length})
            </h3>
            <div className="space-y-4">
              {timeline.length === 0 ? (
                <p className="text-xs text-slate-400">No recorded events yet.</p>
              ) : (
                timeline.map((ev: any, idx: number) => (
                  <div
                    key={idx}
                    className="pl-4 border-l-2 border-indigo-500/40 space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold">{ev.title}</span>
                      <span className="text-[11px] text-slate-400">
                        {new Date(ev.timestamp).toLocaleString()}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400 whitespace-pre-wrap">
                      {ev.description}
                    </p>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>
      </div>

      {/* Edit Lead Modal */}
      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title={`Edit Lead — ${lead.name}`}
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleSaveEdit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Full Name *</label>
              <Input
                required
                value={editForm.name || ""}
                onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Email</label>
              <Input
                type="email"
                value={editForm.email || ""}
                onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Phone</label>
              <Input
                value={editForm.phone || ""}
                onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Company</label>
              <Input
                value={editForm.company || ""}
                onChange={(e) => setEditForm({ ...editForm, company: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Job Title</label>
              <Input
                value={editForm.job_title || ""}
                onChange={(e) => setEditForm({ ...editForm, job_title: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Company / Fleet Size</label>
              <Input
                type="number"
                min={0}
                value={editForm.company_size || ""}
                onChange={(e) => setEditForm({ ...editForm, company_size: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Industry</label>
              <Input
                value={editForm.industry || ""}
                onChange={(e) => setEditForm({ ...editForm, industry: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Location</label>
              <Input
                value={editForm.location || ""}
                onChange={(e) => setEditForm({ ...editForm, location: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Deal Value ($)</label>
              <Input
                type="number"
                min={0}
                value={editForm.deal_value || ""}
                onChange={(e) => setEditForm({ ...editForm, deal_value: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Budget ($)</label>
              <Input
                type="number"
                min={0}
                value={editForm.budget || ""}
                onChange={(e) => setEditForm({ ...editForm, budget: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Assigned Sales Rep</label>
              <Select
                value={editForm.assigned_to_id || ""}
                onChange={(e) =>
                  setEditForm({ ...editForm, assigned_to_id: e.target.value })
                }
              >
                <option value="">Unassigned</option>
                {reps.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.full_name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Expected Close Date</label>
              <Input
                type="date"
                value={editForm.expected_close_date || ""}
                onChange={(e) =>
                  setEditForm({ ...editForm, expected_close_date: e.target.value })
                }
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Business Requirements</label>
            <Textarea
              rows={3}
              value={editForm.business_requirements || ""}
              onChange={(e) =>
                setEditForm({ ...editForm, business_requirements: e.target.value })
              }
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setEditOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={savingEdit}>
              Save Changes
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
