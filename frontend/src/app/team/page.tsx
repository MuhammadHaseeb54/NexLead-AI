"use client";

import React, { useEffect, useState } from "react";
import { Plus, Shield, ShieldCheck, Trash2, Users } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  Input,
  LoadingSpinner,
  Modal,
  Select,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

export default function TeamPage() {
  const { user, toast } = useApp();
  const [tab, setTab] = useState<"members" | "audit">("members");
  const [users, setUsers] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("sales_rep");
  const [jobTitle, setJobTitle] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const userList = await apiRequest<any[]>("/api/users");
      setUsers(userList);
      if (user?.role === "admin") {
        const logs = await apiRequest<any[]>("/api/audit-logs?limit=100").catch(() => []);
        setAuditLogs(logs);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [user?.role]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/api/users", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          email,
          password,
          role,
          job_title: jobTitle,
        }),
      });
      toast("Team member added", "success");
      setOpen(false);
      setFullName("");
      setEmail("");
      setPassword("");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const toggleActive = async (u: any) => {
    try {
      await apiRequest(`/api/users/${u.id}`, {
        method: "PUT",
        body: JSON.stringify({ is_active: !u.is_active }),
      });
      toast("User status updated", "success");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this user account?")) return;
    try {
      await apiRequest(`/api/users/${id}`, { method: "DELETE" });
      toast("User deleted", "info");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  return (
    <AppShell
      title="Team Management & Security Audit"
      subtitle="Manage sales representatives, administrators, RBAC permissions, and compliance audit logs"
      actions={
        user?.role === "admin" ? (
          <Button size="sm" onClick={() => setOpen(true)}>
            <Plus className="w-4 h-4" /> Add Member
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-4">
        {user?.role === "admin" && (
          <div className="flex gap-2">
            <Button
              size="sm"
              variant={tab === "members" ? "primary" : "outline"}
              onClick={() => setTab("members")}
            >
              <Users className="w-4 h-4" /> Team Members ({users.length})
            </Button>
            <Button
              size="sm"
              variant={tab === "audit" ? "primary" : "outline"}
              onClick={() => setTab("audit")}
            >
              <ShieldCheck className="w-4 h-4" /> Audit Logs ({auditLogs.length})
            </Button>
          </div>
        )}

        <Card className="overflow-hidden">
          {loading ? (
            <LoadingSpinner />
          ) : tab === "members" ? (
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-slate-900/60 border-b border-slate-200 dark:border-slate-800 text-xs text-slate-400">
                <tr>
                  <th className="p-4">Name</th>
                  <th className="p-4">Email</th>
                  <th className="p-4">Role</th>
                  <th className="p-4">Status</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="p-4">
                      <p className="font-semibold">{u.full_name}</p>
                      <p className="text-xs text-slate-400">{u.job_title || "Team Member"}</p>
                    </td>
                    <td className="p-4 text-xs">{u.email}</td>
                    <td className="p-4">
                      <Badge tone={u.role === "admin" ? "indigo" : "cyan"}>
                        <Shield className="w-3 h-3" /> {u.role}
                      </Badge>
                    </td>
                    <td className="p-4">
                      <Badge tone={u.is_active ? "success" : "cold"}>
                        {u.is_active ? "Active" : "Inactive"}
                      </Badge>
                    </td>
                    <td className="p-4 text-right space-x-2">
                      {user?.role === "admin" && u.id !== user.id && (
                        <>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => toggleActive(u)}
                          >
                            {u.is_active ? "Disable" : "Enable"}
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => handleDelete(u.id)}
                          >
                            <Trash2 className="w-4 h-4 text-rose-400" />
                          </Button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-900/60 border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  <tr>
                    <th className="p-4">Action</th>
                    <th className="p-4">Resource</th>
                    <th className="p-4">User ID</th>
                    <th className="p-4">IP</th>
                    <th className="p-4">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {auditLogs.map((l) => (
                    <tr key={l.id}>
                      <td className="p-4">
                        <Badge tone="indigo">{l.action}</Badge>
                      </td>
                      <td className="p-4">
                        {l.resource_type} {l.resource_id ? `#${l.resource_id}` : ""}
                      </td>
                      <td className="p-4">{l.user_id ?? "—"}</td>
                      <td className="p-4 text-slate-400">{l.ip_address || "—"}</td>
                      <td className="p-4 text-slate-400">
                        {new Date(l.created_at).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Add Team Member">
        <form onSubmit={handleCreate} className="space-y-4">
          <Input
            required
            placeholder="Full Name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
          <Input
            type="email"
            required
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <Input
            type="password"
            required
            minLength={6}
            placeholder="Temporary Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <div className="grid grid-cols-2 gap-3">
            <Select value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="sales_rep">Sales Rep</option>
              <option value="admin">Admin</option>
            </Select>
            <Input
              placeholder="Job Title"
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
            />
          </div>
          <Button type="submit" className="w-full">
            Create Account
          </Button>
        </form>
      </Modal>
    </AppShell>
  );
}
