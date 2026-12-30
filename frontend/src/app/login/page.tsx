"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Activity, Lock, Mail, Sparkles } from "lucide-react";
import { useApp } from "@/lib/auth-context";
import { Button, Card, Input } from "@/components/ui/primitives";

export default function LoginPage() {
  const { login, toast } = useApp();
  const router = useRouter();
  const [email, setEmail] = useState("admin@salespro.ai");
  const [password, setPassword] = useState("Admin123!");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      toast("Signed in successfully", "success");
      router.replace("/dashboard");
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 theme-login-bg">
      <Card className="w-full max-w-md p-8 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-xl theme-brand-badge flex items-center justify-center text-white">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">NexLead AI</h1>
            <p className="text-xs text-slate-400">
              AI Sales Intelligence & Automation Platform
            </p>
          </div>
        </div>

        <h2 className="text-lg font-semibold mb-1">Welcome back</h2>
        <p className="text-xs text-slate-400 mb-6">
          Sign in to access your leads, AI Copilot, pipeline, and analytics.
        </p>

        {error && (
          <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
              <Input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="pl-10"
                placeholder="you@company.com"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="pl-10"
                placeholder="••••••••"
              />
            </div>
          </div>

          <Button type="submit" loading={submitting} className="w-full py-2.5">
            Sign In
          </Button>
        </form>

        <div className="mt-5 p-3.5 rounded-xl bg-indigo-500/5 border border-indigo-500/20 text-xs text-slate-400 space-y-1">
          <p className="font-medium text-indigo-400 flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5" /> Default Demo Accounts
          </p>
          <p>Admin: admin@salespro.ai / Admin123!</p>
          <p>Sales Rep: rep@salespro.ai / Sales123!</p>
        </div>

        <p className="mt-6 text-center text-xs text-slate-400">
          Need an account?{" "}
          <Link
            href="/register"
            className="text-indigo-400 hover:underline font-medium"
          >
            Create one
          </Link>
        </p>
      </Card>
    </div>
  );
}
