"use client";

import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Button, Card, LoadingSpinner } from "@/components/ui/primitives";
import { apiDownload, apiRequest } from "@/lib/api";

export default function ReportsPage() {
  const [overview, setOverview] = useState<any>(null);
  const [conversions, setConversions] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiRequest("/api/analytics/overview"),
      apiRequest("/api/analytics/conversions"),
    ])
      .then(([ov, cv]) => {
        setOverview(ov);
        setConversions(cv);
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell
      title="Executive Reports & Exports"
      subtitle="Export real-time lead datasets and review campaign & team conversion summaries"
      actions={
        <div className="flex gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={() => apiDownload("/api/leads/export?format=csv", "sales_report.csv")}
          >
            <Download className="w-4 h-4" /> Export CSV
          </Button>
          <Button
            size="sm"
            onClick={() => apiDownload("/api/leads/export?format=xlsx", "sales_report.xlsx")}
          >
            <FileSpreadsheet className="w-4 h-4" /> Export Excel
          </Button>
        </div>
      }
    >
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="space-y-6">
          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-4">Executive KPI Snapshot</h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
              <div>
                <p className="text-xs text-slate-400">Total Leads</p>
                <p className="text-xl font-bold">{overview?.total_leads}</p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Hot Leads</p>
                <p className="text-xl font-bold text-rose-400">{overview?.hot_leads}</p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Active Pipeline</p>
                <p className="text-xl font-bold text-indigo-400">
                  ${(overview?.pipeline_value || 0).toLocaleString()}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Won Revenue</p>
                <p className="text-xl font-bold text-emerald-400">
                  ${(overview?.won_revenue || 0).toLocaleString()}
                </p>
              </div>
            </div>
          </Card>

          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-4">Campaign Performance Report</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="pb-2">Campaign</th>
                    <th className="pb-2">Status</th>
                    <th className="pb-2">Leads</th>
                    <th className="pb-2">Hot</th>
                    <th className="pb-2">Won</th>
                    <th className="pb-2 text-right">Pipeline Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {(conversions?.campaign_performance || []).map((c: any) => (
                    <tr key={c.id}>
                      <td className="py-3 font-semibold">{c.name}</td>
                      <td className="py-3 uppercase">{c.status}</td>
                      <td className="py-3">{c.leads}</td>
                      <td className="py-3 text-rose-400">{c.hot_leads}</td>
                      <td className="py-3 text-emerald-400">
                        {c.won_deals} ({c.conversion_rate}%)
                      </td>
                      <td className="py-3 text-right font-semibold">
                        ${(c.pipeline_value || 0).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
