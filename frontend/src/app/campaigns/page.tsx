"use client";

import React, { useEffect, useState } from "react";
import { Edit3, Plus, Target, Trash2 } from "lucide-react";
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

export default function CampaignsPage() {
  const { toast } = useApp();
  const [campaigns, setCampaigns] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [channel, setChannel] = useState("Email & LinkedIn");
  const [statusVal, setStatusVal] = useState("active");
  const [budget, setBudget] = useState("2000");
  const [audience, setAudience] = useState("");
  const [desc, setDesc] = useState("");
  const [saving, setSaving] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      setCampaigns(await apiRequest<any[]>("/api/campaigns"));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openNew = () => {
    setEditingId(null);
    setName("");
    setChannel("Email & LinkedIn");
    setStatusVal("active");
    setBudget("2000");
    setAudience("");
    setDesc("");
    setOpen(true);
  };

  const openEdit = (c: any) => {
    setEditingId(c.id);
    setName(c.name || "");
    setChannel(c.channel || "Email");
    setStatusVal(c.status || "active");
    setBudget(String(c.budget || 0));
    setAudience(c.target_audience || "");
    setDesc(c.description || "");
    setOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        name,
        channel,
        budget: Number(budget || 0),
        target_audience: audience,
        description: desc,
        status: statusVal,
      };
      if (editingId) {
        await apiRequest(`/api/campaigns/${editingId}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        toast("Campaign updated", "success");
      } else {
        await apiRequest("/api/campaigns", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        toast("Campaign created", "success");
      }
      setOpen(false);
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this campaign?")) return;
    await apiRequest(`/api/campaigns/${id}`, { method: "DELETE" });
    toast("Campaign deleted", "info");
    load();
  };

  return (
    <AppShell
      title="Campaign Management"
      subtitle="Create, edit, and track outbound campaigns, lead volume, hot prospects, and conversion ROI"
      actions={
        <Button size="sm" onClick={openNew}>
          <Plus className="w-4 h-4" /> New Campaign
        </Button>
      }
    >
      {loading ? (
        <LoadingSpinner />
      ) : campaigns.length === 0 ? (
        <Card>
          <EmptyState
            icon={<Target className="w-7 h-7" />}
            title="No campaigns yet"
            description="Create a campaign to group CSV batches and measure conversion rates."
            action={<Button onClick={openNew}>Create Campaign</Button>}
          />
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {campaigns.map((c) => (
            <Card key={c.id} className="p-6 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold">{c.name}</h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    {c.channel} · Audience: {c.target_audience || "General"} · Budget: $
                    {(c.budget || 0).toLocaleString()}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge
                    tone={
                      c.status === "active"
                        ? "success"
                        : c.status === "paused"
                        ? "warning"
                        : "default"
                    }
                  >
                    {c.status}
                  </Badge>
                  <button
                    onClick={() => openEdit(c)}
                    className="text-slate-400 hover:text-indigo-400"
                    title="Edit campaign"
                  >
                    <Edit3 className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => handleDelete(c.id)}
                    className="text-slate-400 hover:text-rose-400"
                    title="Delete campaign"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
              {c.description && (
                <p className="text-xs text-slate-400">{c.description}</p>
              )}
              <div className="grid grid-cols-4 gap-2 text-xs">
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900">
                  <p className="text-slate-400 text-[10px]">LEADS</p>
                  <p className="font-bold text-base">{c.lead_count}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900">
                  <p className="text-slate-400 text-[10px]">HOT</p>
                  <p className="font-bold text-base text-rose-400">{c.hot_leads}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900">
                  <p className="text-slate-400 text-[10px]">WON</p>
                  <p className="font-bold text-base text-emerald-400">
                    {c.won_deals} ({c.conversion_rate}%)
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900">
                  <p className="text-slate-400 text-[10px]">PIPELINE</p>
                  <p className="font-bold text-sm">
                    ${(c.pipeline_value || 0).toLocaleString()}
                  </p>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title={editingId ? "Edit Sales Campaign" : "Create Sales Campaign"}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            required
            placeholder="Campaign name"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <div className="grid grid-cols-3 gap-3">
            <Select value={channel} onChange={(e) => setChannel(e.target.value)}>
              <option value="Email">Email</option>
              <option value="Email & LinkedIn">Email & LinkedIn</option>
              <option value="Phone & SMS">Phone & SMS</option>
              <option value="Multi-Channel">Multi-Channel</option>
            </Select>
            <Select value={statusVal} onChange={(e) => setStatusVal(e.target.value)}>
              <option value="draft">Draft</option>
              <option value="active">Active</option>
              <option value="paused">Paused</option>
              <option value="completed">Completed</option>
            </Select>
            <Input
              type="number"
              placeholder="Budget ($)"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
            />
          </div>
          <Input
            placeholder="Target audience (e.g., US Fleet Managers)"
            value={audience}
            onChange={(e) => setAudience(e.target.value)}
          />
          <Textarea
            rows={3}
            placeholder="Campaign goal & messaging summary"
            value={desc}
            onChange={(e) => setDesc(e.target.value)}
          />
          <Button type="submit" loading={saving} className="w-full">
            {editingId ? "Save Campaign Changes" : "Launch Campaign"}
          </Button>
        </form>
      </Modal>
    </AppShell>
  );
}
