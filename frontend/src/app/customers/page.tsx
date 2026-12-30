"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, Mail, Search, UserCheck } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSpinner,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";

export default function CustomersPage() {
  const [leads, setLeads] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest("/api/leads?page=1&page_size=100&sort_by=deal_value&sort_dir=desc")
      .then((res) => setLeads(res.items || []))
      .finally(() => setLoading(false));
  }, []);

  const filtered = leads.filter((l) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      (l.name || "").toLowerCase().includes(q) ||
      (l.company || "").toLowerCase().includes(q) ||
      (l.industry || "").toLowerCase().includes(q)
    );
  });

  return (
    <AppShell
      title="Customer Profiles"
      subtitle="360-degree intelligence view of active accounts, won customers, and qualified prospects"
    >
      <div className="space-y-4">
        <Card className="p-4">
          <div className="relative max-w-md">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter customer accounts by name, company, industry..."
              className="pl-10"
            />
          </div>
        </Card>

        {loading ? (
          <LoadingSpinner />
        ) : filtered.length === 0 ? (
          <Card>
            <EmptyState
              icon={<UserCheck className="w-7 h-7" />}
              title="No customer profiles found"
              description="Create or import leads to populate your customer intelligence directory."
            />
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {filtered.map((c) => (
              <Card
                key={c.id}
                className="p-5 flex flex-col justify-between hover:border-indigo-500/40 transition"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <Link
                        href={`/leads/${c.id}`}
                        className="font-semibold text-base hover:text-indigo-400"
                      >
                        {c.name}
                      </Link>
                      <p className="text-xs text-slate-400 flex items-center gap-1 mt-0.5">
                        <Building2 className="w-3.5 h-3.5" />
                        {c.company || "Independent"} · {c.job_title || "N/A"}
                      </p>
                    </div>
                    <Badge
                      tone={
                        c.pipeline_stage === "Won"
                          ? "success"
                          : c.status === "Hot"
                          ? "hot"
                          : c.status === "Warm"
                          ? "warm"
                          : "cold"
                      }
                    >
                      {c.pipeline_stage}
                    </Badge>
                  </div>

                  <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
                    <div className="p-2 rounded-xl bg-slate-50 dark:bg-slate-900">
                      <p className="text-[10px] text-slate-400">SCORE</p>
                      <p className="font-bold text-indigo-400">{c.score}/100</p>
                    </div>
                    <div className="p-2 rounded-xl bg-slate-50 dark:bg-slate-900">
                      <p className="text-[10px] text-slate-400">INTENT</p>
                      <p className="font-semibold">{c.purchase_intent}</p>
                    </div>
                    <div className="p-2 rounded-xl bg-slate-50 dark:bg-slate-900">
                      <p className="text-[10px] text-slate-400">VALUE</p>
                      <p className="font-semibold">
                        ${(c.deal_value || 0).toLocaleString()}
                      </p>
                    </div>
                  </div>

                  {c.recommended_action && (
                    <p className="mt-3 text-xs text-slate-400 line-clamp-2">
                      {c.recommended_action}
                    </p>
                  )}
                </div>

                <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between">
                  <Link href={`/outreach?leadId=${c.id}`}>
                    <Button size="sm" variant="ghost">
                      <Mail className="w-3.5 h-3.5" /> Outreach
                    </Button>
                  </Link>
                  <Link href={`/leads/${c.id}`}>
                    <Button size="sm" variant="outline">
                      360° Profile
                    </Button>
                  </Link>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
