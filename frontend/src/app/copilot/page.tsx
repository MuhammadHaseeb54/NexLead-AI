"use client";

import React, { useEffect, useState } from "react";
import { Bot, MessageSquare, Plus, Send, Sparkles, Trash2, Wrench } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Select } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

const SUGGESTED_PROMPTS = [
  "Which leads should I contact today?",
  "Summarize campaign and pipeline performance.",
  "Find all hot Owner Operator leads.",
  "How should I respond to a customer saying our fee is too high?",
];

export default function CopilotPage() {
  const { toast } = useApp();
  const [conversations, setConversations] = useState<any[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [leads, setLeads] = useState<any[]>([]);
  const [selectedLeadId, setSelectedLeadId] = useState<string>("");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const loadConversations = async () => {
    const list = await apiRequest<any[]>("/api/copilot/conversations");
    setConversations(list);
  };

  useEffect(() => {
    loadConversations();
    apiRequest("/api/leads?page=1&page_size=50&sort_by=score&sort_dir=desc")
      .then((res) => setLeads(res.items || []))
      .catch(() => {});
  }, []);

  const openConversation = async (convId: number) => {
    setActiveConvId(convId);
    const data = await apiRequest<any>(`/api/copilot/conversations/${convId}`);
    setMessages(data.messages || []);
  };

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text) return;
    setInput("");
    setSending(true);
    setMessages((prev) => [
      ...prev,
      { id: Date.now(), role: "user", content: text, tools_used: [] },
    ]);

    try {
      const res = await apiRequest<any>("/api/copilot/chat", {
        method: "POST",
        body: JSON.stringify({
          message: text,
          conversation_id: activeConvId,
          lead_id: selectedLeadId ? Number(selectedLeadId) : null,
        }),
      });
      setActiveConvId(res.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: res.message_id,
          role: "assistant",
          content: res.reply,
          tools_used: res.tools_used || [],
          model: res.model,
        },
      ]);
      loadConversations();
    } catch (err: any) {
      toast(err.message || "Copilot request failed", "error");
    } finally {
      setSending(false);
    }
  };

  const deleteConv = async (id: number) => {
    await apiRequest(`/api/copilot/conversations/${id}`, { method: "DELETE" });
    if (activeConvId === id) {
      setActiveConvId(null);
      setMessages([]);
    }
    loadConversations();
  };

  return (
    <AppShell
      title="AI Sales Copilot"
      subtitle="Conversational assistant backed by live RBAC-checked CRM database tools"
    >
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 h-[76vh]">
        {/* Left Conversation Sidebar */}
        <Card className="p-4 flex flex-col overflow-hidden">
          <Button
            size="sm"
            className="w-full mb-4"
            onClick={() => {
              setActiveConvId(null);
              setMessages([]);
            }}
          >
            <Plus className="w-4 h-4" /> New Session
          </Button>
          <p className="text-[11px] font-semibold text-slate-400 uppercase mb-2">
            Recent Conversations
          </p>
          <div className="flex-1 overflow-y-auto space-y-1.5">
            {conversations.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-6">
                No conversations yet.
              </p>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => openConversation(c.id)}
                  className={`group flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-xs cursor-pointer transition ${
                    activeConvId === c.id
                      ? "bg-indigo-500/15 text-indigo-400 border border-indigo-500/30"
                      : "hover:bg-slate-100 dark:hover:bg-slate-800/60"
                  }`}
                >
                  <span className="truncate flex items-center gap-2">
                    <MessageSquare className="w-3.5 h-3.5 shrink-0" />
                    {c.title}
                  </span>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteConv(c.id);
                    }}
                    className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-rose-400"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </Card>

        {/* Main Chat Area */}
        <Card className="lg:col-span-3 flex flex-col overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Bot className="w-5 h-5 text-indigo-400" />
              <span className="text-sm font-semibold">Live CRM Tool-Calling Copilot</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-400">Focus Lead:</span>
              <Select
                className="w-56 text-xs py-1.5"
                value={selectedLeadId}
                onChange={(e) => setSelectedLeadId(e.target.value)}
              >
                <option value="">Auto-detect from prompt</option>
                {leads.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name} ({l.score} · {l.status})
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-5 space-y-4">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto">
                <div className="w-12 h-12 rounded-2xl bg-indigo-500/15 text-indigo-400 flex items-center justify-center mb-4">
                  <Sparkles className="w-6 h-6" />
                </div>
                <h3 className="text-base font-semibold">
                  Ask anything about your leads, pipeline, or sales strategy
                </h3>
                <p className="text-xs text-slate-400 mt-1 mb-6">
                  Every answer queries real database records via permission-checked CRM tools.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full">
                  {SUGGESTED_PROMPTS.map((p) => (
                    <button
                      key={p}
                      onClick={() => sendMessage(p)}
                      className="text-left p-3 rounded-xl border border-slate-200 dark:border-slate-800 hover:border-indigo-500/50 text-xs transition"
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                      m.role === "user"
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700"
                    }`}
                  >
                    {m.content}
                    {m.tools_used && m.tools_used.length > 0 && (
                      <div className="mt-2.5 pt-2 border-t border-slate-300/30 dark:border-slate-700 flex flex-wrap gap-1.5">
                        {m.tools_used.map((t: string, i: number) => (
                          <Badge key={i} tone="cyan">
                            <Wrench className="w-3 h-3" /> {t}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="p-4 border-t border-slate-200 dark:border-slate-800 flex gap-2"
          >
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask e.g. 'Why is John Malone considered hot?' or 'Draft a follow-up email'..."
              disabled={sending}
            />
            <Button type="submit" loading={sending}>
              <Send className="w-4 h-4" /> Send
            </Button>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}
