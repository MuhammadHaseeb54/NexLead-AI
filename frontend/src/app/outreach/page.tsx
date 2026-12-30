"use client";

import React, { useEffect, useState } from "react";
import { Check, Copy, Mail, Save, Send, Sparkles } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  Input,
  Select,
  Textarea,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

const CHANNELS = [
  ["cold_email", "Cold Email"],
  ["follow_up_email", "Follow-Up Email"],
  ["linkedin", "LinkedIn Message"],
  ["whatsapp", "WhatsApp Message"],
  ["meeting_request", "Meeting Request"],
  ["product_intro", "Product Introduction"],
  ["service_recommendation", "Service Recommendation"],
  ["re_engagement", "Re-engagement Message"],
  ["sales_proposal", "Sales Proposal"],
];

export default function OutreachPage() {
  const { toast } = useApp();
  const [leads, setLeads] = useState<any[]>([]);
  const [leadId, setLeadId] = useState<string>("");
  const [channel, setChannel] = useState("cold_email");
  const [tone, setTone] = useState("professional");
  const [length, setLength] = useState("medium");
  const [variationsCount, setVariationsCount] = useState(2);
  const [customNotes, setCustomNotes] = useState("");
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [editableVars, setEditableVars] = useState<any[]>([]);
  const [history, setHistory] = useState<any[]>([]);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  const loadHistory = async (lid?: string) => {
    const q = lid ? `?lead_id=${lid}` : "";
    const h = await apiRequest<any[]>(`/api/outreach/history${q}`);
    setHistory(h);
  };

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const qsLead = params.get("leadId");
    apiRequest("/api/leads?page=1&page_size=100&sort_by=score&sort_dir=desc").then(
      (res) => {
        const items = res.items || [];
        setLeads(items);
        const initial = qsLead || (items[0] ? String(items[0].id) : "");
        setLeadId(initial);
        loadHistory(initial);
      }
    );
  }, []);

  const handleGenerate = async () => {
    if (!leadId) return toast("Select a lead first", "error");
    setGenerating(true);
    try {
      const res = await apiRequest("/api/outreach/generate", {
        method: "POST",
        body: JSON.stringify({
          lead_id: Number(leadId),
          channel,
          tone,
          length,
          variations: variationsCount,
          custom_instructions: customNotes.trim() || null,
        }),
      });
      setResult(res);
      setEditableVars(res.variations || []);
      toast(`Generated ${res.variations?.length || 0} personalized variation(s)`, "success");
    } catch (err: any) {
      toast(err.message || "Generation failed", "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleSave = async (v: any) => {
    try {
      await apiRequest("/api/outreach/save", {
        method: "POST",
        body: JSON.stringify({
          lead_id: Number(leadId),
          channel,
          tone,
          length,
          subject: v.subject,
          content: v.body,
          cta: v.cta,
          status: "saved",
        }),
      });
      toast("Message saved to lead communication history", "success");
      loadHistory(leadId);
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleSendViaIntegration = async (v: any) => {
    if (
      !confirm(
        "Approve sending this email via your configured email integration (uses Sandbox adapter if live SMTP is not connected)?"
      )
    ) {
      return;
    }
    try {
      const res = await apiRequest<any>("/api/integrations/send-email", {
        method: "POST",
        body: JSON.stringify({
          lead_id: Number(leadId),
          subject: v.subject || "Sales Outreach",
          body: v.body,
          provider: "smtp",
          approved: true,
        }),
      });
      toast(res.note || "Email processed", "success");
      loadHistory(leadId);
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  return (
    <AppShell
      title="Smart Outreach Generator"
      subtitle="Multi-channel AI communication engine grounded in lead profiles and verified business knowledge"
    >
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Controls */}
        <Card className="p-6 space-y-4 h-fit">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-indigo-400" /> Outreach Configuration
          </h3>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Target Lead</label>
            <Select
              value={leadId}
              onChange={(e) => {
                setLeadId(e.target.value);
                loadHistory(e.target.value);
              }}
            >
              {leads.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} — {l.job_title || "N/A"} ({l.score})
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Message Type</label>
            <Select value={channel} onChange={(e) => setChannel(e.target.value)}>
              {CHANNELS.map(([val, lbl]) => (
                <option key={val} value={val}>
                  {lbl}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Tone</label>
              <Select value={tone} onChange={(e) => setTone(e.target.value)}>
                <option value="professional">Professional</option>
                <option value="friendly">Friendly</option>
                <option value="persuasive">Persuasive</option>
                <option value="formal">Formal</option>
                <option value="conversational">Conversational</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Length</label>
              <Select value={length} onChange={(e) => setLength(e.target.value)}>
                <option value="short">Short</option>
                <option value="medium">Medium</option>
                <option value="detailed">Detailed</option>
              </Select>
            </div>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Variations</label>
            <Select
              value={String(variationsCount)}
              onChange={(e) => setVariationsCount(Number(e.target.value))}
            >
              <option value="1">1 Variation</option>
              <option value="2">2 Variations</option>
              <option value="3">3 Variations</option>
            </Select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Custom Angle / Context (optional)
            </label>
            <Textarea
              rows={2}
              value={customNotes}
              onChange={(e) => setCustomNotes(e.target.value)}
              placeholder="e.g., Mention zero forced dispatch and 24/7 rate negotiation"
            />
          </div>
          <Button onClick={handleGenerate} loading={generating} className="w-full">
            <Sparkles className="w-4 h-4" /> Generate Outreach
          </Button>
        </Card>

        {/* Generated Variations & Saved History */}
        <div className="lg:col-span-2 space-y-6">
          {editableVars.length > 0 && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold">
                  Generated Variations ({result?.model})
                </h3>
                <Badge tone={result?.ai_available ? "success" : "warning"}>
                  {result?.ai_available ? "Groq LLM" : "Grounded Template Fallback"}
                </Badge>
              </div>
              {editableVars.map((v, idx) => (
                <Card key={idx} className="p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <Badge tone="indigo">Variation #{idx + 1}</Badge>
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          navigator.clipboard.writeText(
                            `${v.subject ? `Subject: ${v.subject}\n\n` : ""}${v.body}`
                          );
                          setCopiedIdx(idx);
                          setTimeout(() => setCopiedIdx(null), 1500);
                        }}
                      >
                        {copiedIdx === idx ? (
                          <Check className="w-3.5 h-3.5 text-emerald-400" />
                        ) : (
                          <Copy className="w-3.5 h-3.5" />
                        )}
                        Copy
                      </Button>
                      <Button size="sm" variant="secondary" onClick={() => handleSave(v)}>
                        <Save className="w-3.5 h-3.5" /> Save
                      </Button>
                      <Button size="sm" onClick={() => handleSendViaIntegration(v)}>
                        <Send className="w-3.5 h-3.5" /> Approve & Send
                      </Button>
                    </div>
                  </div>
                  {v.subject !== null && v.subject !== undefined && (
                    <Input
                      value={v.subject}
                      onChange={(e) => {
                        const copy = [...editableVars];
                        copy[idx] = { ...copy[idx], subject: e.target.value };
                        setEditableVars(copy);
                      }}
                    />
                  )}
                  <Textarea
                    rows={6}
                    value={v.body}
                    onChange={(e) => {
                      const copy = [...editableVars];
                      copy[idx] = { ...copy[idx], body: e.target.value };
                      setEditableVars(copy);
                    }}
                  />
                  {v.pain_points?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 text-[11px]">
                      <span className="text-slate-400">Targeted pain points:</span>
                      {v.pain_points.map((pp: string, pi: number) => (
                        <Badge key={pi}>{pp}</Badge>
                      ))}
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}

          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-4 flex items-center gap-2">
              <Mail className="w-4 h-4 text-cyan-400" /> Saved Outreach History ({history.length})
            </h3>
            {history.length === 0 ? (
              <p className="text-xs text-slate-400">No saved messages for this lead yet.</p>
            ) : (
              <div className="space-y-3">
                {history.map((m) => (
                  <div
                    key={m.id}
                    className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-1.5"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <div className="flex items-center gap-2">
                        <Badge tone="indigo">{m.channel}</Badge>
                        <Badge tone={m.status === "sent" ? "success" : "default"}>
                          {m.status}
                        </Badge>
                      </div>
                      <span className="text-slate-400">
                        {new Date(m.timestamp).toLocaleString()}
                      </span>
                    </div>
                    {m.subject && <p className="text-xs font-semibold">{m.subject}</p>}
                    <p className="text-xs text-slate-500 dark:text-slate-300 whitespace-pre-wrap">
                      {m.content}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
