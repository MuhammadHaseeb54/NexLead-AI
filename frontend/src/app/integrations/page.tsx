"use client";

import React, { useEffect, useState } from "react";
import { Ban, CheckCircle2, Mail, Plug, RotateCcw, Send, ShieldAlert } from "lucide-react";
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

export default function IntegrationsPage() {
  const { user, toast } = useApp();
  const [items, setItems] = useState<any[]>([]);
  const [deliveries, setDeliveries] = useState<any[]>([]);
  const [unsubscribed, setUnsubscribed] = useState<any[]>([]);
  const [leads, setLeads] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Configure modal
  const [selected, setSelected] = useState<any>(null);
  const [accountEmail, setAccountEmail] = useState("");
  const [mode, setMode] = useState<"sandbox" | "live">("sandbox");
  const [smtpHost, setSmtpHost] = useState("");
  const [smtpPort, setSmtpPort] = useState("587");
  const [smtpUser, setSmtpUser] = useState("");
  const [smtpPass, setSmtpPass] = useState("");
  const [saving, setSaving] = useState(false);

  // Test Email modal
  const [testOpen, setTestOpen] = useState(false);
  const [testLeadId, setTestLeadId] = useState("");
  const [testProvider, setTestProvider] = useState("smtp");
  const [testSubject, setTestSubject] = useState("Quick follow-up from NexLead AI");
  const [testBody, setTestBody] = useState("Hi, checking in to see if you'd like to discuss our services this week.");
  const [testApproved, setTestApproved] = useState(false);
  const [sendingTest, setSendingTest] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [intList, delList, unsubList, lds] = await Promise.all([
        apiRequest<any[]>("/api/integrations"),
        apiRequest<any[]>("/api/integrations/deliveries"),
        apiRequest<any[]>("/api/integrations/unsubscribed"),
        apiRequest<any>("/api/leads?page=1&page_size=50"),
      ]);
      setItems(intList || []);
      setDeliveries(delList || []);
      setUnsubscribed(unsubList || []);
      const leadItems = lds?.items || [];
      setLeads(leadItems);
      if (leadItems.length && !testLeadId) setTestLeadId(String(leadItems[0].id));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openConfig = (item: any) => {
    setSelected(item);
    setAccountEmail(item.account_email || "");
    setMode(item.settings?.mode === "live" ? "live" : "sandbox");
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    setSaving(true);
    try {
      const credentials: any = {};
      if (selected.provider === "smtp" && smtpHost) {
        credentials.smtp_host = smtpHost;
        credentials.smtp_port = Number(smtpPort || 587);
        credentials.smtp_user = smtpUser;
        credentials.smtp_password = smtpPass;
      }
      await apiRequest("/api/integrations/configure", {
        method: "POST",
        body: JSON.stringify({
          provider: selected.provider,
          account_email: accountEmail || null,
          mode,
          credentials,
        }),
      });
      toast(`${selected.display_name} updated (${mode} mode)`, "success");
      setSelected(null);
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setSaving(false);
    }
  };

  const handleDisconnect = async (provider: string) => {
    await apiRequest(`/api/integrations/${provider}/disconnect`, { method: "POST" });
    toast("Integration disconnected", "info");
    load();
  };

  const handleSendTest = async (e: React.FormEvent) => {
    e.preventDefault();
    setSendingTest(true);
    try {
      const res = await apiRequest<any>("/api/integrations/send-email", {
        method: "POST",
        body: JSON.stringify({
          lead_id: Number(testLeadId),
          subject: testSubject,
          body: testBody,
          provider: testProvider,
          approved: testApproved,
        }),
      });
      toast(res.note || "Email processed", "success");
      setTestOpen(false);
      setTestApproved(false);
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setSendingTest(false);
    }
  };

  const handleResubscribe = async (leadId: number) => {
    await apiRequest(`/api/integrations/resubscribe/${leadId}`, { method: "POST" });
    toast("Lead re-subscribed", "success");
    load();
  };

  return (
    <AppShell
      title="External Integrations"
      subtitle="Gmail, Outlook, Google Calendar, and SMTP — with delivery tracking, error logs, and unsubscribe compliance"
      actions={
        <Button size="sm" onClick={() => setTestOpen(true)}>
          <Send className="w-4 h-4" /> Test Email Delivery
        </Button>
      }
    >
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="space-y-6">
          <Card className="p-4 border-indigo-500/30 bg-indigo-500/5 text-xs text-slate-300 flex items-center gap-3">
            <ShieldAlert className="w-5 h-5 text-indigo-400 shrink-0" />
            <span>
              External messaging always requires explicit user approval and respects lead
              opt-out flags. Without live OAuth/SMTP credentials, integrations run transparently
              in <strong>Sandbox Mock Mode</strong> without falsely claiming external delivery.
            </span>
          </Card>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {items.map((item) => (
              <Card key={item.id} className="p-6 flex flex-col justify-between gap-4">
                <div className="space-y-2">
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-2.5">
                      <div className="p-2.5 rounded-xl bg-indigo-500/10 text-indigo-400">
                        <Plug className="w-5 h-5" />
                      </div>
                      <div>
                        <h3 className="text-sm font-bold">{item.display_name}</h3>
                        <p className="text-xs text-slate-400">
                          {item.account_email || "No account connected"}
                        </p>
                      </div>
                    </div>
                    <Badge
                      tone={
                        item.status === "connected"
                          ? "success"
                          : item.status === "sandbox"
                          ? "cyan"
                          : "cold"
                      }
                    >
                      {item.status}
                    </Badge>
                  </div>

                  <p className="text-xs text-slate-400">
                    Env credentials:{" "}
                    {item.env_credentials_present ? (
                      <span className="text-emerald-400 font-medium inline-flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Detected
                      </span>
                    ) : (
                      <span>
                        Not set ({(item.required_env_vars || []).join(", ")})
                      </span>
                    )}
                  </p>
                  {item.last_error && (
                    <p className="text-xs text-rose-400">{item.last_error}</p>
                  )}
                </div>

                {user?.role === "admin" && (
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      className="flex-1"
                      onClick={() => openConfig(item)}
                    >
                      Configure
                    </Button>
                    {item.status !== "disconnected" && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleDisconnect(item.provider)}
                      >
                        Disconnect
                      </Button>
                    )}
                  </div>
                )}
              </Card>
            ))}
          </div>

          {/* Delivery Status & Error Tracking */}
          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-4 flex items-center gap-2">
              <Mail className="w-4 h-4 text-cyan-400" /> Message Delivery Status & Error Logs (
              {deliveries.length})
            </h3>
            {deliveries.length === 0 ? (
              <p className="text-xs text-slate-400">No email deliveries recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-slate-200 dark:border-slate-800">
                    <tr>
                      <th className="pb-2">Recipient</th>
                      <th className="pb-2">Subject</th>
                      <th className="pb-2">Provider / Mode</th>
                      <th className="pb-2">Status</th>
                      <th className="pb-2">Details / Error</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {deliveries.map((d) => (
                      <tr key={d.id}>
                        <td className="py-2.5">
                          <span className="font-semibold">{d.lead_name}</span>
                          <p className="text-slate-400">{d.recipient}</p>
                        </td>
                        <td className="py-2.5">{d.subject || "—"}</td>
                        <td className="py-2.5">
                          <Badge tone={d.real_email_sent ? "success" : "cyan"}>
                            {d.provider} · {d.delivery_mode}
                          </Badge>
                        </td>
                        <td className="py-2.5">
                          <Badge tone={d.status === "sent" ? "success" : "hot"}>
                            {d.status}
                          </Badge>
                        </td>
                        <td className="py-2.5 text-slate-400 max-w-xs truncate">
                          {d.error || d.note}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          {/* Unsubscribe Management */}
          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-4 flex items-center gap-2">
              <Ban className="w-4 h-4 text-rose-400" /> Unsubscribe / Opt-Out Compliance List (
              {unsubscribed.length})
            </h3>
            {unsubscribed.length === 0 ? (
              <p className="text-xs text-slate-400">
                No leads have opted out. Any opted-out lead is automatically blocked from
                outbound emails and follow-up sequences.
              </p>
            ) : (
              <div className="space-y-2">
                {unsubscribed.map((l) => (
                  <div
                    key={l.id}
                    className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs"
                  >
                    <div>
                      <span className="font-semibold">{l.name}</span> ({l.email || "No email"})
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleResubscribe(l.id)}
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Re-Subscribe
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Configure Modal */}
      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={`Configure ${selected?.display_name || ""}`}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Mode</label>
            <Select
              value={mode}
              onChange={(e) => setMode(e.target.value as "sandbox" | "live")}
            >
              <option value="sandbox">Sandbox Mock Adapter (Safe Testing)</option>
              <option value="live">Live Delivery (Requires Credentials)</option>
            </Select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Connected Account Email
            </label>
            <Input
              type="email"
              value={accountEmail}
              onChange={(e) => setAccountEmail(e.target.value)}
              placeholder="sales@company.com"
            />
          </div>
          {selected?.provider === "smtp" && mode === "live" && (
            <div className="space-y-3 pt-2 border-t border-slate-800">
              <Input
                placeholder="SMTP Host (e.g., smtp.gmail.com)"
                value={smtpHost}
                onChange={(e) => setSmtpHost(e.target.value)}
              />
              <Input
                placeholder="SMTP Port (587)"
                value={smtpPort}
                onChange={(e) => setSmtpPort(e.target.value)}
              />
              <Input
                placeholder="SMTP Username"
                value={smtpUser}
                onChange={(e) => setSmtpUser(e.target.value)}
              />
              <Input
                type="password"
                placeholder="SMTP Password / App Password"
                value={smtpPass}
                onChange={(e) => setSmtpPass(e.target.value)}
              />
            </div>
          )}
          <Button type="submit" loading={saving} className="w-full">
            Save Integration Settings
          </Button>
        </form>
      </Modal>

      {/* Test Send Email Modal */}
      <Modal
        open={testOpen}
        onClose={() => setTestOpen(false)}
        title="Test Approval-Gated Email Delivery"
      >
        <form onSubmit={handleSendTest} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <Select value={testLeadId} onChange={(e) => setTestLeadId(e.target.value)}>
              {leads.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} ({l.email || "No email"})
                </option>
              ))}
            </Select>
            <Select value={testProvider} onChange={(e) => setTestProvider(e.target.value)}>
              <option value="smtp">SMTP</option>
              <option value="gmail">Gmail</option>
              <option value="outlook">Outlook</option>
            </Select>
          </div>
          <Input
            required
            value={testSubject}
            onChange={(e) => setTestSubject(e.target.value)}
            placeholder="Email subject"
          />
          <Textarea
            rows={4}
            required
            value={testBody}
            onChange={(e) => setTestBody(e.target.value)}
          />
          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={testApproved}
              onChange={(e) => setTestApproved(e.target.checked)}
            />
            I explicitly approve dispatching this message (runs in Sandbox if live credentials are unset).
          </label>
          <Button type="submit" loading={sendingTest} className="w-full">
            Dispatch Email
          </Button>
        </form>
      </Modal>
    </AppShell>
  );
}
