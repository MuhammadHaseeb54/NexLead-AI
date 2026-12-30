"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, BrainCircuit, CheckCircle2, Play, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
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
  Select,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

export default function PredictionsPage() {
  const { user, toast } = useApp();
  const [status, setStatus] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [leads, setLeads] = useState<any[]>([]);
  const [leadId, setLeadId] = useState("");
  const [latestPred, setLatestPred] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [training, setTraining] = useState(false);
  const [predicting, setPredicting] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [st, hist, lds] = await Promise.all([
        apiRequest("/api/predictions/status"),
        apiRequest<any[]>("/api/predictions/history"),
        apiRequest<any>("/api/leads?page=1&page_size=100"),
      ]);
      setStatus(st);
      setHistory(hist);
      setLeads(lds.items || []);
      if (lds.items?.length && !leadId) setLeadId(String(lds.items[0].id));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleTrain = async () => {
    setTraining(true);
    try {
      const res = await apiRequest<any>("/api/predictions/train", { method: "POST" });
      if (res.trained) {
        toast(`Models trained! Active model: ${res.best_model}`, "success");
      } else {
        toast(res.reason || "Insufficient real historical outcomes", "info");
      }
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setTraining(false);
    }
  };

  const handlePredict = async () => {
    if (!leadId) return;
    setPredicting(true);
    try {
      const res = await apiRequest(`/api/predictions/lead/${leadId}`, {
        method: "POST",
      });
      setLatestPred(res);
      toast("Conversion probability computed", "success");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setPredicting(false);
    }
  };

  const featureChartData =
    status?.active_model?.feature_importances ||
    latestPred?.contributing_features ||
    [];

  return (
    <AppShell
      title="Predictive Sales ML"
      subtitle="Honest conversion modeling (Logistic Regression, Random Forest, XGBoost) with strict data-readiness validation"
      actions={
        user?.role === "admin" ? (
          <Button size="sm" onClick={handleTrain} loading={training}>
            <BrainCircuit className="w-4 h-4" /> Train & Evaluate Models
          </Button>
        ) : undefined
      }
    >
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="space-y-6">
          <Card
            className={`p-6 border ${
              status?.is_ready_for_ml
                ? "border-emerald-500/40 bg-emerald-500/5"
                : "border-amber-500/40 bg-amber-500/5"
            }`}
          >
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1.5 max-w-3xl">
                <div className="flex items-center gap-2">
                  {status?.is_ready_for_ml ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                  ) : (
                    <AlertTriangle className="w-5 h-5 text-amber-400" />
                  )}
                  <h2 className="text-sm font-bold">
                    {status?.is_ready_for_ml
                      ? "ML Training Ready — Real Historical Outcomes Validated"
                      : "Data-Readiness Guardrail Active — Rules Engine Fallback"}
                  </h2>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">
                  {status?.message}
                </p>
              </div>
              <div className="flex gap-3 text-xs">
                <div className="px-3 py-2 rounded-xl bg-white/60 dark:bg-slate-900">
                  <span className="text-slate-400">Won:</span>{" "}
                  <strong>{status?.counts?.won_deals ?? 0}</strong> /{" "}
                  {status?.requirements?.min_won}
                </div>
                <div className="px-3 py-2 rounded-xl bg-white/60 dark:bg-slate-900">
                  <span className="text-slate-400">Lost:</span>{" "}
                  <strong>{status?.counts?.lost_deals ?? 0}</strong> /{" "}
                  {status?.requirements?.min_lost}
                </div>
              </div>
            </div>
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="p-6 space-y-4">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-cyan-400" /> Predict Lead Conversion
              </h3>
              <div className="flex gap-3">
                <Select value={leadId} onChange={(e) => setLeadId(e.target.value)}>
                  {leads.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.name} ({l.score}/100 · {l.pipeline_stage})
                    </option>
                  ))}
                </Select>
                <Button onClick={handlePredict} loading={predicting}>
                  <Play className="w-4 h-4" /> Predict
                </Button>
              </div>

              {latestPred && (
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2.5 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm">{latestPred.lead_name}</span>
                    <Badge tone={latestPred.is_fallback_rule_based ? "warning" : "success"}>
                      {latestPred.model_name}
                    </Badge>
                  </div>
                  <p className="text-3xl font-black text-cyan-400">
                    {latestPred.conversion_percentage}%
                  </p>
                  <p className="text-slate-400">{latestPred.confidence_level}</p>
                  <p className="text-emerald-400">{latestPred.recommended_action}</p>
                  {latestPred.contributing_features?.length > 0 && (
                    <div className="pt-2 border-t border-slate-200 dark:border-slate-800 flex flex-wrap gap-1.5">
                      {latestPred.contributing_features.map((cf: any, i: number) => (
                        <Badge key={i} tone="indigo">
                          {cf.feature}: {cf.importance}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </Card>

            <Card className="p-6">
              <h3 className="text-sm font-semibold mb-3">
                Top Contributing Features{" "}
                {status?.active_model ? `(${status.active_model.model_name})` : ""}
              </h3>
              {featureChartData.length === 0 ? (
                <p className="text-xs text-slate-400 py-8">
                  Run a prediction or train models once 20+ real Won/Lost outcomes exist to
                  visualize contributing feature weights.
                </p>
              ) : (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={featureChartData} layout="vertical">
                      <XAxis type="number" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                      <YAxis
                        type="category"
                        dataKey="feature"
                        width={140}
                        tick={{ fontSize: 11, fill: "#94a3b8" }}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0f172a",
                          border: "1px solid #1e293b",
                          borderRadius: "12px",
                        }}
                      />
                      <Bar dataKey="importance" fill="#06b6d4" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          </div>

          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-3">
              Model Evaluation Comparison (Real Validation Metrics)
            </h3>
            {!status?.model_runs?.length ? (
              <p className="text-xs text-slate-400 py-4">
                No ML models trained yet. Move at least 20 real leads to Won/Lost stages
                (min 5 each) and click &ldquo;Train & Evaluate Models&rdquo;.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-slate-200 dark:border-slate-800">
                    <tr>
                      <th className="pb-2">Model</th>
                      <th className="pb-2">Samples</th>
                      <th className="pb-2">Accuracy</th>
                      <th className="pb-2">Precision</th>
                      <th className="pb-2">Recall</th>
                      <th className="pb-2">F1</th>
                      <th className="pb-2">ROC-AUC</th>
                      <th className="pb-2">Brier (Cal.)</th>
                      <th className="pb-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {status.model_runs.map((r: any) => (
                      <tr key={r.id}>
                        <td className="py-2.5 font-semibold">{r.model_name}</td>
                        <td className="py-2.5">{r.sample_count}</td>
                        <td className="py-2.5">{(r.accuracy * 100).toFixed(1)}%</td>
                        <td className="py-2.5">{(r.precision * 100).toFixed(1)}%</td>
                        <td className="py-2.5">{(r.recall * 100).toFixed(1)}%</td>
                        <td className="py-2.5">{(r.f1_score * 100).toFixed(1)}%</td>
                        <td className="py-2.5">{r.roc_auc.toFixed(3)}</td>
                        <td className="py-2.5">{r.brier_score.toFixed(3)}</td>
                        <td className="py-2.5">
                          {r.is_active ? <Badge tone="success">Active</Badge> : "Archived"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card className="p-6">
            <h3 className="text-sm font-semibold mb-4">
              Recent Conversion Predictions ({history.length})
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="pb-2">Lead</th>
                    <th className="pb-2">Probability</th>
                    <th className="pb-2">Engine</th>
                    <th className="pb-2">Confidence</th>
                    <th className="pb-2">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {history.map((p) => (
                    <tr key={p.id}>
                      <td className="py-2.5 font-semibold">{p.lead_name}</td>
                      <td className="py-2.5 font-bold text-cyan-400">
                        {p.conversion_percentage}%
                      </td>
                      <td className="py-2.5">
                        <Badge tone={p.is_fallback_rule_based ? "warning" : "success"}>
                          {p.model_name}
                        </Badge>
                      </td>
                      <td className="py-2.5 text-slate-400">{p.confidence_level}</td>
                      <td className="py-2.5 text-slate-400">
                        {new Date(p.predicted_at).toLocaleString()}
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
