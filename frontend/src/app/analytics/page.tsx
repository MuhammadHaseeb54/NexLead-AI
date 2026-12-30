"use client";

import React, { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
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
import { DollarSign, Flame, TrendingUp, Users } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  Card,
  LoadingSpinner,
  Select,
  StatCard,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";

export default function AnalyticsPage() {
  const [days, setDays] = useState("");
  const [overview, setOverview] = useState<any>(null);
  const [leadCharts, setLeadCharts] = useState<any>(null);
  const [convCharts, setConvCharts] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const qs = days ? `?days=${days}` : "";
    Promise.all([
      apiRequest(`/api/analytics/overview${qs}`),
      apiRequest(`/api/analytics/leads${qs}`),
      apiRequest(`/api/analytics/conversions${qs}`),
    ])
      .then(([ov, lc, cc]) => {
        setOverview(ov);
        setLeadCharts(lc);
        setConvCharts(cc);
      })
      .finally(() => setLoading(false));
  }, [days]);

  return (
    <AppShell
      title="Sales Analytics & Performance"
      subtitle="100% database-backed funnel, conversion, campaign, and team analytics"
      actions={
        <Select
          className="w-40"
          value={days}
          onChange={(e) => setDays(e.target.value)}
        >
          <option value="">All Time</option>
          <option value="7">Last 7 Days</option>
          <option value="30">Last 30 Days</option>
          <option value="90">Last 90 Days</option>
          <option value="365">Last 12 Months</option>
        </Select>
      }
    >
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              label="Total Leads"
              value={overview?.total_leads ?? 0}
              subtext={`Qualified: ${overview?.qualified_leads ?? 0}`}
              icon={<Users className="w-5 h-5" />}
            />
            <StatCard
              label="Hot / Warm / Cold"
              value={`${overview?.hot_leads ?? 0} / ${overview?.warm_leads ?? 0} / ${overview?.cold_leads ?? 0}`}
              subtext={`Average Score: ${overview?.average_lead_score ?? 0}/100`}
              icon={<Flame className="w-5 h-5" />}
              accent="rose"
            />
            <StatCard
              label="Pipeline Value"
              value={`$${(overview?.pipeline_value ?? 0).toLocaleString()}`}
              subtext={`Won Revenue: $${(overview?.won_revenue ?? 0).toLocaleString()}`}
              icon={<DollarSign className="w-5 h-5" />}
              accent="cyan"
            />
            <StatCard
              label="Conversion Rate"
              value={`${overview?.conversion_rate ?? 0}%`}
              subtext={`Won: ${overview?.won_deals ?? 0} · Lost: ${overview?.lost_deals ?? 0}`}
              icon={<TrendingUp className="w-5 h-5" />}
              accent="emerald"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="p-6">
              <h3 className="text-sm font-semibold mb-4">Lead Score Distribution</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={leadCharts?.score_distribution || []}>
                    <XAxis dataKey="range" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0f172a",
                        border: "1px solid #1e293b",
                        borderRadius: "12px",
                      }}
                    />
                    <Bar dataKey="count" fill="#6366f1" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-6">
              <h3 className="text-sm font-semibold mb-4">Monthly Lead & Won Trend</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={convCharts?.monthly_performance || []}>
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0f172a",
                        border: "1px solid #1e293b",
                        borderRadius: "12px",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="leads"
                      stroke="#6366f1"
                      fill="#6366f1"
                      fillOpacity={0.2}
                    />
                    <Area
                      type="monotone"
                      dataKey="won"
                      stroke="#10b981"
                      fill="#10b981"
                      fillOpacity={0.3}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-6">
              <h3 className="text-sm font-semibold mb-4">Lead Source Breakdown</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={leadCharts?.source_analysis || []} layout="vertical">
                    <XAxis type="number" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                    <YAxis
                      type="category"
                      dataKey="source"
                      width={120}
                      tick={{ fontSize: 11, fill: "#94a3b8" }}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0f172a",
                        border: "1px solid #1e293b",
                        borderRadius: "12px",
                      }}
                    />
                    <Bar dataKey="count" fill="#06b6d4" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-6">
              <h3 className="text-sm font-semibold mb-4">Sales Representative Performance</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-slate-200 dark:border-slate-800">
                    <tr>
                      <th className="pb-2">Rep</th>
                      <th className="pb-2">Leads</th>
                      <th className="pb-2">Hot</th>
                      <th className="pb-2">Won</th>
                      <th className="pb-2 text-right">Revenue</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {(convCharts?.rep_performance || []).map((r: any) => (
                      <tr key={r.user_id}>
                        <td className="py-2.5 font-semibold">{r.name}</td>
                        <td className="py-2.5">{r.assigned_leads}</td>
                        <td className="py-2.5 text-rose-400">{r.hot_leads}</td>
                        <td className="py-2.5 text-emerald-400">
                          {r.won_deals} ({r.conversion_rate}%)
                        </td>
                        <td className="py-2.5 text-right font-semibold">
                          ${(r.won_revenue || 0).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        </div>
      )}
    </AppShell>
  );
}
