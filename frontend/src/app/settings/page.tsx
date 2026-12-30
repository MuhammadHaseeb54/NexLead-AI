"use client";

import React, { useEffect, useState } from "react";
import { Check, Lock, Moon, Palette, Save, Sun, User } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Button, Card, Input } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { COLOR_MODES, useApp } from "@/lib/auth-context";

export default function SettingsPage() {
  const { user, refreshUser, theme, setTheme, colorMode, setColorMode, toast } =
    useApp();
  const [fullName, setFullName] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [phone, setPhone] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [savingPw, setSavingPw] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || "");
      setJobTitle(user.job_title || "");
      setPhone(user.phone || "");
    }
  }, [user]);

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await apiRequest("/api/auth/me", {
        method: "PUT",
        body: JSON.stringify({ full_name: fullName, job_title: jobTitle, phone }),
      });
      await refreshUser();
      toast("Profile updated", "success");
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingPw(true);
    try {
      await apiRequest("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      setCurrentPassword("");
      setNewPassword("");
      toast("Password changed successfully", "success");
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setSavingPw(false);
    }
  };

  return (
    <AppShell
      title="User Settings & Appearance"
      subtitle="Customize your NexLead AI profile, password, Light/Dark mode, and colorful workspace palette"
    >
      <div className="space-y-6 max-w-5xl">
        {/* Multi-Color Mode Gallery (Works in BOTH Light & Dark Modes) */}
        <Card className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
            <div>
              <h3 className="text-sm font-bold flex items-center gap-2">
                <Palette className="w-4 h-4 theme-accent-text" /> Colorful Workspace Modes
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Every colorful palette works in both <strong>Light Mode</strong> and{" "}
                <strong>Dark Mode</strong> — pick your surface brightness and accent color below.
              </p>
            </div>
            <div className="inline-flex rounded-xl p-1 bg-slate-100 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-xs">
              <button
                onClick={() => {
                  setTheme("light");
                  toast("Switched to Light Mode", "info");
                }}
                className={`px-3 py-1.5 rounded-lg font-semibold flex items-center gap-1.5 transition ${
                  theme === "light"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <Sun className="w-3.5 h-3.5" /> Light Mode
              </button>
              <button
                onClick={() => {
                  setTheme("dark");
                  toast("Switched to Dark Mode", "info");
                }}
                className={`px-3 py-1.5 rounded-lg font-semibold flex items-center gap-1.5 transition ${
                  theme === "dark"
                    ? "bg-slate-950 text-white shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <Moon className="w-3.5 h-3.5" /> Dark Mode
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {COLOR_MODES.map((m) => {
              const active = m.id === colorMode;
              const previewBg = theme === "dark" ? m.darkBg : m.lightBg;
              return (
                <button
                  key={m.id}
                  onClick={() => {
                    setColorMode(m.id);
                    toast(
                      `Applied ${m.name} in ${theme === "light" ? "Light" : "Dark"} Mode`,
                      "success"
                    );
                  }}
                  className={`p-3.5 rounded-2xl border text-left transition-all ${
                    active
                      ? "theme-nav-active ring-2 ring-offset-0"
                      : "border-slate-200/80 dark:border-slate-800 hover:border-slate-400 dark:hover:border-slate-600"
                  }`}
                >
                  <div
                    className="h-14 rounded-xl mb-3 p-2.5 flex flex-col justify-between border border-slate-300/60 dark:border-white/10"
                    style={{ backgroundColor: previewBg }}
                  >
                    <div className="flex items-center justify-between">
                      <span
                        className="h-2.5 w-12 rounded-full"
                        style={{
                          backgroundImage: `linear-gradient(90deg, ${m.swatchFrom}, ${m.swatchTo})`,
                        }}
                      />
                      {active && (
                        <span className="w-4 h-4 rounded-full bg-slate-900 text-white dark:bg-white dark:text-slate-900 flex items-center justify-center">
                          <Check className="w-3 h-3" />
                        </span>
                      )}
                    </div>
                    <div className="flex gap-1.5">
                      <span
                        className="h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: m.swatchFrom }}
                      />
                      <span
                        className="h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: m.swatchTo }}
                      />
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-xs font-bold truncate">{m.name}</span>
                    <span className="text-[10px] uppercase text-slate-500 dark:text-slate-400">
                      {theme}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-1">
                    {m.description}
                  </p>
                </button>
              );
            })}
          </div>
        </Card>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card className="p-6">
            <h3 className="text-sm font-bold mb-4 flex items-center gap-2">
              <User className="w-4 h-4 theme-accent-text" /> Account Profile
            </h3>
            <form onSubmit={handleProfileSave} className="space-y-4">
              <div>
                <label className="block text-xs text-slate-500 dark:text-slate-400 mb-1">
                  Full Name
                </label>
                <Input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-xs text-slate-500 dark:text-slate-400 mb-1">
                  Email
                </label>
                <Input value={user?.email || ""} disabled />
              </div>
              <div>
                <label className="block text-xs text-slate-500 dark:text-slate-400 mb-1">
                  Job Title
                </label>
                <Input
                  value={jobTitle}
                  onChange={(e) => setJobTitle(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs text-slate-500 dark:text-slate-400 mb-1">
                  Phone
                </label>
                <Input value={phone} onChange={(e) => setPhone(e.target.value)} />
              </div>
              <Button type="submit" loading={savingProfile}>
                <Save className="w-4 h-4" /> Save Profile
              </Button>
            </form>
          </Card>

          <Card className="p-6 h-fit">
            <h3 className="text-sm font-bold mb-4 flex items-center gap-2">
              <Lock className="w-4 h-4 text-cyan-500" /> Change Password
            </h3>
            <form onSubmit={handlePasswordChange} className="space-y-4">
              <Input
                type="password"
                required
                placeholder="Current Password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
              />
              <Input
                type="password"
                required
                minLength={6}
                placeholder="New Password (min 6 chars)"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <Button type="submit" loading={savingPw}>
                Update Password
              </Button>
            </form>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
