"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Bot,
  DollarSign,
  Flame,
  Plus,
  Target,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  LoadingSpinner,
  StatCard,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";

export default function DashboardPage() {
  const [overview, setOverview] = useState<any>(null);
  const [charts, setCharts] = useState<any>(null);
  const [topLeads, setTopLeads] = useState<any[]>([]);
  const [activities, setActivities] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiRequest("/api/analytics/overview"),
      apiRequest("/api/analytics/leads"),
      apiRequest("/api/leads?page=1&page_size=6&sort_by=score&sort_dir=desc"),
      apiRequest("/api/activities"),
    ])
      .then(([ov, ch, ld, act]) => {
        setOverview(ov);
        setCharts(ch);
        setTopLeads(ld.items || []);
        setActivities((act || []).slice(0, 5));
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell
      title="Executive Dashboard"
      subtitle="Real-time CRM intelligence, pipeline health, and priority sales actions"
      actions={
        <div className="flex items-center gap-2">
          <Link href="/copilot">
            <Button variant="outline" size="sm">
              <Bot className="w-4 h-4" /> Ask Copilot
            </Button>
          </Link>
          <Link href="/leads/new">
            <Button size="sm">
              <Plus className="w-4 h-4" /> New Lead
            </Button>
          </Link>
        </div>
      }
    >
      {loading ? (
        <LoadingSpinner label="Aggregating live CRM metrics..." />
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <StatCard
              label="Total Leads"
              value={overview?.total_leads ?? 0}
              subtext={`Avg score: ${overview?.average_lead_score ?? 0}/100`}
              icon={<Users className="w-5 h-5" />}
              accent="indigo"
            />
            <StatCard
              label="Hot Prospects"
              value={overview?.hot_leads ?? 0}
              subtext={`Readiness: ${overview?.readiness_rate ?? 0}% | Warm: ${overview?.warm_leads ?? 0}`}
              icon={<Flame className="w-5 h-5" />}
              accent="rose"
            />
            <StatCard
              label="Active Pipeline"
              value={`$${(overview?.pipeline_value ?? 0).toLocaleString()}`}
              subtext={`${overview?.total_opportunities ?? 0} active opportunities`}
              icon={<DollarSign className="w-5 h-5" />}
              accent="cyan"
            />
            <StatCard
              label="Conversion Rate"
              value={`${overview?.conversion_rate ?? 0}%`}
              subtext={`Won: ${overview?.won_deals ?? 0} ($${(overview?.won_revenue ?? 0).toLocaleString()})`}
              icon={<TrendingUp className="w-5 h-5" />}
              accent="emerald"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card className="p-6 lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-sm font-semibold">
                    Pipeline Stage Distribution
                  </h2>
                  <p className="text-xs text-slate-400">
                    Live count of leads across all 8 CRM stages
                  </p>
                </div>
                <Link
                  href="/pipeline"
                  className="text-xs text-indigo-400 hover:underline flex items-center gap-1"
                >
                  Open Kanban <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts?.pipeline_distribution || []}>
                    <XAxis
                      dataKey="stage"
                      tick={{ fontSize: 11, fill: "#94a3b8" }}
                      interval={0}
                      angle={-15}
                      textAnchor="end"
                      height={50}
                    />
                    <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0f172a",
                        border: "1px solid #1e293b",
                        borderRadius: "12px",
                        fontSize: "12px",
                      }}
                    />
                    <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                      {(charts?.pipeline_distribution || []).map(
                        (entry: any, i: number) => (
                          <Cell key={i} fill={entry.color || "#6366f1"} />
                        )
                      )}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-6">
              <h2 className="text-sm font-semibold mb-1">Lead Temperature</h2>
              <p className="text-xs text-slate-400 mb-4">
                Hot, Warm, and Cold segmentation
              </p>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={charts?.temperature_distribution || []}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={52}
                      outerRadius={80}
                      paddingAngle={4}
                    >
                      {(charts?.temperature_distribution || []).map(
                        (entry: any, i: number) => (
                          <Cell key={i} fill={entry.color} />
                        )
                      )}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0f172a",
                        border: "1px solid #1e293b",
                        borderRadius: "12px",
                        fontSize: "12px",
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex justify-center gap-4 text-xs mt-2">
                {(charts?.temperature_distribution || []).map((t: any) => (
                  <div key={t.name} className="flex items-center gap-1.5">
                    <span
                      className="w-2.5 h-2.5 rounded-full"
                      style={{ backgroundColor: t.color }}
                    />
                    <span className="text-slate-400">
                      {t.name}: <strong className="text-slate-100">{t.value}</strong>
                    </span>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card className="p-6 lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold">
                  Highest-Priority Leads to Contact
                </h2>
                <Link
                  href="/leads"
                  className="text-xs text-indigo-400 hover:underline flex items-center gap-1"
                >
                  View all leads <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-xs text-slate-400">
                      <th className="pb-3 font-medium">Lead</th>
                      <th className="pb-3 font-medium">Score</th>
                      <th className="pb-3 font-medium">Stage</th>
                      <th className="pb-3 font-medium text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                    {topLeads.map((l) => (
                      <tr key={l.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/30">
                        <td className="py-3">
                          <Link
                            href={`/leads/${l.id}`}
                            className="font-medium hover:text-indigo-400"
                          >
                            {l.name}
                          </Link>
                          <p className="text-xs text-slate-400">
                            {l.job_title || "N/A"} · {l.company || "No company"}
                          </p>
                        </td>
                        <td className="py-3">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-indigo-500">
                              {l.score}
                            </span>
                            <Badge
                              tone={
                                l.status === "Hot"
                                  ? "hot"
                                  : l.status === "Warm"
                                  ? "warm"
                                  : "cold"
                              }
                            >
                              {l.status}
                            </Badge>
                          </div>
                        </td>
                        <td className="py-3 text-xs">{l.pipeline_stage}</td>
                        <td className="py-3 text-right">
                          <Link href={`/leads/${l.id}`}>
                            <Button size="sm" variant="outline">
                              Inspect
                            </Button>
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold">Upcoming Follow-Ups</h2>
                <Link
                  href="/activities"
                  className="text-xs text-indigo-400 hover:underline"
                >
                  Manage
                </Link>
              </div>
              {activities.length === 0 ? (
                <p className="text-xs text-slate-400 py-8 text-center">
                  No scheduled follow-ups yet. Enroll leads in sequences from the
                  Activities page.
                </p>
              ) : (
                <div className="space-y-3">
                  {activities.map((a) => (
                    <div
                      key={a.id}
                      className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-200/60 dark:border-slate-800"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-semibold truncate">{a.title}</p>
                        <Badge tone={a.is_overdue ? "hot" : "indigo"}>
                          {a.status}
                        </Badge>
                      </div>
                      <p className="text-[11px] text-slate-400 mt-1">
                        {a.lead_name} · Due{" "}
                        {new Date(a.due_date).toLocaleDateString()}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </div>
      )}
    </AppShell>
  );
}
