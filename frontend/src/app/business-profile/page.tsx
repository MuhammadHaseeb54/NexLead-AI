"use client";

import React, { useEffect, useState } from "react";
import { Edit3, Plus, Power, RefreshCw, Save, Trash2 } from "lucide-react";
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

export default function BusinessProfilePage() {
  const { user, toast } = useApp();
  const [profile, setProfile] = useState<any>({});
  const [rules, setRules] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // New rule state
  const [field, setField] = useState("job_title");
  const [operator, setOperator] = useState("contains");
  const [value, setValue] = useState("");
  const [points, setPoints] = useState("20");
  const [weight, setWeight] = useState("1.0");
  const [explanation, setExplanation] = useState("");

  // Edit rule modal
  const [editingRule, setEditingRule] = useState<any>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [bk, rl] = await Promise.all([
        apiRequest("/api/business-profile"),
        apiRequest<any[]>("/api/scoring/rules"),
      ]);
      setProfile(bk || {});
      setRules(rl || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiRequest("/api/business-profile", {
        method: "PUT",
        body: JSON.stringify(profile),
      });
      toast("Business knowledge profile saved", "success");
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setSaving(false);
    }
  };

  const addRule = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/api/scoring/rules", {
        method: "POST",
        body: JSON.stringify({
          condition_field: field,
          operator,
          condition_value: value,
          score_change: Number(points),
          weight: Number(weight),
          explanation,
          is_active: true,
        }),
      });
      toast("Scoring rule created", "success");
      setValue("");
      setExplanation("");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const toggleRuleActive = async (rule: any) => {
    try {
      await apiRequest(`/api/scoring/rules/${rule.id}`, {
        method: "PUT",
        body: JSON.stringify({ is_active: !rule.is_active }),
      });
      toast(`Rule ${rule.is_active ? "disabled" : "enabled"}`, "info");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const saveEditedRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingRule) return;
    try {
      await apiRequest(`/api/scoring/rules/${editingRule.id}`, {
        method: "PUT",
        body: JSON.stringify({
          condition_field: editingRule.condition_field,
          operator: editingRule.operator,
          condition_value: editingRule.condition_value,
          score_change: Number(editingRule.score_change),
          weight: Number(editingRule.weight),
          explanation: editingRule.explanation,
          is_active: editingRule.is_active,
        }),
      });
      toast("Scoring rule updated", "success");
      setEditingRule(null);
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const deleteRule = async (id: number) => {
    if (!confirm("Delete this scoring rule?")) return;
    await apiRequest(`/api/scoring/rules/${id}`, { method: "DELETE" });
    toast("Rule deleted", "info");
    load();
  };

  const rescoreAll = async () => {
    const res = await apiRequest<any>("/api/scoring/evaluate-all", {
      method: "POST",
    });
    toast(`Re-evaluated ${res.evaluated_count} leads against updated rules`, "success");
  };

  const isAdmin = user?.role === "admin";

  return (
    <AppShell
      title="Business Profile & Scoring Rules"
      subtitle="Configure company world model for AI Outreach/RAG and weighted explainable scoring rules"
      actions={
        isAdmin ? (
          <Button size="sm" variant="outline" onClick={rescoreAll}>
            <RefreshCw className="w-4 h-4" /> Apply Rules to All Leads
          </Button>
        ) : undefined
      }
    >
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card className="p-6">
            <h3 className="text-sm font-bold mb-4">Company Knowledge Axioms</h3>
            <form onSubmit={saveProfile} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Company Name</label>
                  <Input
                    disabled={!isAdmin}
                    value={profile.company_name || ""}
                    onChange={(e) =>
                      setProfile({ ...profile, company_name: e.target.value })
                    }
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Industry / Niche</label>
                  <Input
                    disabled={!isAdmin}
                    value={profile.niche || ""}
                    onChange={(e) => setProfile({ ...profile, niche: e.target.value })}
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Services Offered</label>
                <Textarea
                  rows={2}
                  disabled={!isAdmin}
                  value={profile.services || ""}
                  onChange={(e) => setProfile({ ...profile, services: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Pricing Plans</label>
                <Textarea
                  rows={2}
                  disabled={!isAdmin}
                  value={profile.pricing_plans || ""}
                  onChange={(e) =>
                    setProfile({ ...profile, pricing_plans: e.target.value })
                  }
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">FAQs</label>
                <Textarea
                  rows={2}
                  disabled={!isAdmin}
                  value={profile.faqs || ""}
                  onChange={(e) => setProfile({ ...profile, faqs: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">
                  Objection Handling Playbook
                </label>
                <Textarea
                  rows={2}
                  disabled={!isAdmin}
                  value={profile.objections || ""}
                  onChange={(e) =>
                    setProfile({ ...profile, objections: e.target.value })
                  }
                />
              </div>
              {isAdmin && (
                <Button type="submit" loading={saving} className="w-full">
                  <Save className="w-4 h-4" /> Save Business Profile
                </Button>
              )}
            </form>
          </Card>

          <div className="space-y-6">
            {isAdmin && (
              <Card className="p-6">
                <h3 className="text-sm font-bold mb-4">Add Weighted Scoring Rule</h3>
                <form onSubmit={addRule} className="space-y-3">
                  <div className="grid grid-cols-3 gap-2">
                    <Select value={field} onChange={(e) => setField(e.target.value)}>
                      <option value="job_title">Job Title</option>
                      <option value="company_size">Company / Fleet Size</option>
                      <option value="industry">Industry</option>
                      <option value="email">Email</option>
                      <option value="budget">Budget</option>
                      <option value="lead_source">Lead Source</option>
                    </Select>
                    <Select value={operator} onChange={(e) => setOperator(e.target.value)}>
                      <option value="contains">Contains</option>
                      <option value="equals">Equals</option>
                      <option value="gte">&gt;=</option>
                      <option value="lte">&lt;=</option>
                      <option value="in">In list</option>
                    </Select>
                    <Input
                      required
                      placeholder="Value"
                      value={value}
                      onChange={(e) => setValue(e.target.value)}
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <Input
                      type="number"
                      required
                      placeholder="Points (-100 to 100)"
                      value={points}
                      onChange={(e) => setPoints(e.target.value)}
                    />
                    <Input
                      type="number"
                      step="0.1"
                      min="0.1"
                      max="5"
                      placeholder="Weight (e.g., 1.0)"
                      value={weight}
                      onChange={(e) => setWeight(e.target.value)}
                    />
                  </div>
                  <Input
                    required
                    placeholder="Transparent explanation shown to reps"
                    value={explanation}
                    onChange={(e) => setExplanation(e.target.value)}
                  />
                  <Button type="submit" className="w-full">
                    <Plus className="w-4 h-4" /> Add Rule
                  </Button>
                </form>
              </Card>
            )}

            <Card className="p-6">
              <h3 className="text-sm font-bold mb-3">
                Configured Scoring Rules ({rules.length})
              </h3>
              <div className="space-y-2 max-h-96 overflow-y-auto">
                {rules.map((r) => (
                  <div
                    key={r.id}
                    className={`p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-start justify-between gap-2 text-xs ${
                      r.is_active ? "" : "opacity-50"
                    }`}
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold">
                          {r.condition_field} {r.operator} &ldquo;{r.condition_value}&rdquo;
                        </span>
                        <Badge tone={r.score_change >= 0 ? "success" : "hot"}>
                          {r.score_change >= 0 ? `+${r.score_change}` : r.score_change} × {r.weight}
                        </Badge>
                        {!r.is_active && <Badge tone="cold">Paused</Badge>}
                      </div>
                      <p className="text-slate-400 mt-1">{r.explanation}</p>
                    </div>
                    {isAdmin && (
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          onClick={() => toggleRuleActive(r)}
                          title={r.is_active ? "Disable rule" : "Enable rule"}
                          className="text-slate-400 hover:text-amber-400"
                        >
                          <Power className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => setEditingRule({ ...r })}
                          title="Edit rule"
                          className="text-slate-400 hover:text-indigo-400"
                        >
                          <Edit3 className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => deleteRule(r.id)}
                          title="Delete rule"
                          className="text-slate-400 hover:text-rose-400"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}

      <Modal
        open={Boolean(editingRule)}
        onClose={() => setEditingRule(null)}
        title="Edit Scoring Rule"
      >
        {editingRule && (
          <form onSubmit={saveEditedRule} className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <Select
                value={editingRule.condition_field}
                onChange={(e) =>
                  setEditingRule({ ...editingRule, condition_field: e.target.value })
                }
              >
                <option value="job_title">Job Title</option>
                <option value="company_size">Company / Fleet Size</option>
                <option value="industry">Industry</option>
                <option value="email">Email</option>
                <option value="budget">Budget</option>
                <option value="lead_source">Lead Source</option>
              </Select>
              <Select
                value={editingRule.operator}
                onChange={(e) =>
                  setEditingRule({ ...editingRule, operator: e.target.value })
                }
              >
                <option value="contains">Contains</option>
                <option value="equals">Equals</option>
                <option value="gte">&gt;=</option>
                <option value="lte">&lt;=</option>
                <option value="in">In list</option>
              </Select>
              <Input
                required
                value={editingRule.condition_value}
                onChange={(e) =>
                  setEditingRule({ ...editingRule, condition_value: e.target.value })
                }
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Input
                type="number"
                required
                value={editingRule.score_change}
                onChange={(e) =>
                  setEditingRule({ ...editingRule, score_change: e.target.value })
                }
              />
              <Input
                type="number"
                step="0.1"
                min="0.1"
                max="5"
                value={editingRule.weight}
                onChange={(e) =>
                  setEditingRule({ ...editingRule, weight: e.target.value })
                }
              />
            </div>
            <Input
              required
              value={editingRule.explanation}
              onChange={(e) =>
                setEditingRule({ ...editingRule, explanation: e.target.value })
              }
            />
            <Button type="submit" className="w-full">
              Save Rule Changes
            </Button>
          </form>
        )}
      </Modal>
    </AppShell>
  );
}
