"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Download,
  FileSpreadsheet,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  Upload,
  UserPlus,
  Users,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSpinner,
  Modal,
  Select,
} from "@/components/ui/primitives";
import { apiDownload, apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

export default function LeadsPage() {
  const { user, toast } = useApp();
  const [data, setData] = useState<any>({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [temperature, setTemperature] = useState("");
  const [stage, setStage] = useState("");
  const [industry, setIndustry] = useState("");
  const [leadSource, setLeadSource] = useState("");
  const [assignedToId, setAssignedToId] = useState("");
  const [minScore, setMinScore] = useState("");
  const [maxScore, setMaxScore] = useState("");
  const [sortBy, setSortBy] = useState("score");
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [bulkAssignee, setBulkAssignee] = useState("");

  // Dynamic filter metadata + reps + source files
  const [filterMeta, setFilterMeta] = useState<{
    industries: string[];
    lead_sources: string[];
  }>({ industries: [], lead_sources: [] });
  const [reps, setReps] = useState<any[]>([]);
  const [batchesOpen, setBatchesOpen] = useState(false);
  const [sourceFiles, setSourceFiles] = useState<any[]>([]);

  // Import modal
  const [importOpen, setImportOpen] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<any>(null);

  const loadMetadata = useCallback(async () => {
    try {
      const [fm, usersList] = await Promise.all([
        apiRequest<any>("/api/leads/filters"),
        apiRequest<any[]>("/api/users"),
      ]);
      setFilterMeta({
        industries: fm.industries || [],
        lead_sources: fm.lead_sources || [],
      });
      setReps(usersList || []);
    } catch {
      // Ignore metadata lookup errors
    }
  }, []);

  const loadSourceFiles = async () => {
    try {
      const files = await apiRequest<any[]>("/api/leads/source-files");
      setSourceFiles(files || []);
    } catch (err: any) {
      toast(err.message || "Failed to fetch uploaded batches", "error");
    }
  };

  const loadLeads = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: "15",
        sort_by: sortBy,
        sort_dir: "desc",
      });
      if (search.trim()) params.set("search", search.trim());
      if (temperature) params.set("temperature", temperature);
      if (stage) params.set("pipeline_stage", stage);
      if (industry) params.set("industry", industry);
      if (leadSource) params.set("lead_source", leadSource);
      if (assignedToId) params.set("assigned_to_id", assignedToId);
      if (minScore) params.set("min_score", minScore);
      if (maxScore) params.set("max_score", maxScore);

      const res = await apiRequest(`/api/leads?${params.toString()}`);
      setData(res);
    } catch (err: any) {
      toast(err.message || "Failed to fetch leads", "error");
    } finally {
      setLoading(false);
    }
  }, [page, sortBy, search, temperature, stage, industry, leadSource, assignedToId, minScore, maxScore, toast]);

  useEffect(() => {
    loadMetadata();
  }, [loadMetadata]);

  useEffect(() => {
    loadLeads();
  }, [loadLeads]);

  const handleImport = async () => {
    if (!importFile) return;
    setImporting(true);
    try {
      const fd = new FormData();
      fd.append("file", importFile);
      const res = await apiRequest("/api/leads/import", {
        method: "POST",
        body: fd,
      });
      setImportResult(res);
      toast(`Imported ${res.imported_records} leads`, "success");
      loadLeads();
      loadMetadata();
    } catch (err: any) {
      toast(err.message || "Import failed", "error");
    } finally {
      setImporting(false);
    }
  };

  const handleBulkAction = async (action: string, extra: any = {}) => {
    if (!selectedIds.length) return;
    if (action === "delete" && !confirm(`Delete ${selectedIds.length} selected lead(s)?`)) {
      return;
    }
    try {
      const res = await apiRequest("/api/leads/bulk", {
        method: "POST",
        body: JSON.stringify({ lead_ids: selectedIds, action, ...extra }),
      });
      toast(`Bulk ${action} applied to ${res.affected} leads`, "success");
      setSelectedIds([]);
      loadLeads();
    } catch (err: any) {
      toast(err.message || "Bulk action failed", "error");
    }
  };

  const deleteSourceFile = async (fileId: number) => {
    if (!confirm("Delete this uploaded batch and its linked leads?")) return;
    try {
      await apiRequest(`/api/leads/source-files/${fileId}`, { method: "DELETE" });
      toast("Source batch deleted", "info");
      loadSourceFiles();
      loadLeads();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  return (
    <AppShell
      title="Lead Management"
      subtitle={`${data.total} total leads with multi-filter search, CSV/Excel import, batch management, and bulk actions`}
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setBatchesOpen(true);
              loadSourceFiles();
            }}
          >
            <FileSpreadsheet className="w-4 h-4" /> Batches
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => apiDownload("/api/leads/export?format=csv", "leads.csv")}
          >
            <Download className="w-4 h-4" /> CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => apiDownload("/api/leads/export?format=xlsx", "leads.xlsx")}
          >
            <Download className="w-4 h-4" /> Excel
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              setImportResult(null);
              setImportFile(null);
              setImportOpen(true);
            }}
          >
            <Upload className="w-4 h-4" /> Import
          </Button>
          <Link href="/leads/new">
            <Button size="sm">
              <Plus className="w-4 h-4" /> Add Lead
            </Button>
          </Link>
        </div>
      }
    >
      <div className="space-y-4">
        <Card className="p-4 space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <div className="relative md:col-span-2">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
              <Input
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search name, email, company, title, location..."
                className="pl-10"
              />
            </div>
            <Select
              value={temperature}
              onChange={(e) => {
                setTemperature(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Temperatures</option>
              <option value="Hot">Hot</option>
              <option value="Warm">Warm</option>
              <option value="Cold">Cold</option>
            </Select>
            <Select
              value={stage}
              onChange={(e) => {
                setStage(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Pipeline Stages</option>
              {[
                "New Lead",
                "Qualified",
                "Contacted",
                "Interested",
                "Meeting Scheduled",
                "Negotiation",
                "Won",
                "Lost",
              ].map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
            <Select
              value={industry}
              onChange={(e) => {
                setIndustry(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Industries</option>
              {filterMeta.industries.map((ind) => (
                <option key={ind} value={ind}>
                  {ind}
                </option>
              ))}
            </Select>
            <Select
              value={leadSource}
              onChange={(e) => {
                setLeadSource(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Sources</option>
              {filterMeta.lead_sources.map((src) => (
                <option key={src} value={src}>
                  {src}
                </option>
              ))}
            </Select>
            <Select
              value={assignedToId}
              onChange={(e) => {
                setAssignedToId(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Sales Reps</option>
              {reps.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.full_name}
                </option>
              ))}
            </Select>
            <Input
              type="number"
              min={0}
              max={100}
              placeholder="Min score"
              value={minScore}
              onChange={(e) => {
                setMinScore(e.target.value);
                setPage(1);
              }}
            />
            <Input
              type="number"
              min={0}
              max={100}
              placeholder="Max score"
              value={maxScore}
              onChange={(e) => {
                setMaxScore(e.target.value);
                setPage(1);
              }}
            />
            <Select value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
              <option value="score">Sort: Score</option>
              <option value="deal_value">Sort: Deal Value</option>
              <option value="created_at">Sort: Newest</option>
              <option value="name">Sort: Name</option>
            </Select>
          </div>

          {selectedIds.length > 0 && (
            <div className="pt-3 border-t border-slate-200 dark:border-slate-800 flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-indigo-400">
                {selectedIds.length} selected:
              </span>
              <Button size="sm" variant="secondary" onClick={() => handleBulkAction("rescore")}>
                <RefreshCw className="w-3.5 h-3.5" /> Rescore
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => handleBulkAction("stage", { pipeline_stage: "Qualified" })}
              >
                Move to Qualified
              </Button>
              <div className="flex items-center gap-1.5">
                <Select
                  className="w-40 py-1 text-xs"
                  value={bulkAssignee}
                  onChange={(e) => setBulkAssignee(e.target.value)}
                >
                  <option value="">Assign rep...</option>
                  {reps.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.full_name}
                    </option>
                  ))}
                </Select>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!bulkAssignee}
                  onClick={() =>
                    handleBulkAction("assign", { assigned_to_id: Number(bulkAssignee) })
                  }
                >
                  <UserPlus className="w-3.5 h-3.5" /> Assign
                </Button>
              </div>
              <Button size="sm" variant="danger" onClick={() => handleBulkAction("delete")}>
                <Trash2 className="w-3.5 h-3.5" /> Delete
              </Button>
            </div>
          )}
        </Card>

        <Card className="overflow-hidden">
          {loading ? (
            <LoadingSpinner />
          ) : data.items.length === 0 ? (
            <EmptyState
              icon={<Users className="w-7 h-7" />}
              title="No matching leads"
              description="Adjust your filters, create a lead manually, or import a CSV/Excel spreadsheet."
              action={
                <Button onClick={() => setImportOpen(true)}>
                  <Upload className="w-4 h-4" /> Import CSV / Excel
                </Button>
              }
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 dark:bg-slate-900/60 border-b border-slate-200 dark:border-slate-800 text-xs text-slate-400">
                    <tr>
                      <th className="p-4 w-10">
                        <input
                          type="checkbox"
                          checked={
                            data.items.length > 0 &&
                            selectedIds.length === data.items.length
                          }
                          onChange={(e) =>
                            setSelectedIds(
                              e.target.checked ? data.items.map((l: any) => l.id) : []
                            )
                          }
                        />
                      </th>
                      <th className="p-4 font-medium">Lead & Company</th>
                      <th className="p-4 font-medium">Score</th>
                      <th className="p-4 font-medium">Temperature</th>
                      <th className="p-4 font-medium">Stage</th>
                      <th className="p-4 font-medium">Assigned Rep</th>
                      <th className="p-4 font-medium">Deal Value</th>
                      <th className="p-4 font-medium text-right">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                    {data.items.map((lead: any) => (
                      <tr
                        key={lead.id}
                        className="hover:bg-slate-50 dark:hover:bg-slate-800/30 transition"
                      >
                        <td className="p-4">
                          <input
                            type="checkbox"
                            checked={selectedIds.includes(lead.id)}
                            onChange={() => toggleSelect(lead.id)}
                          />
                        </td>
                        <td className="p-4">
                          <Link
                            href={`/leads/${lead.id}`}
                            className="font-semibold hover:text-indigo-400"
                          >
                            {lead.name}
                          </Link>
                          <p className="text-xs text-slate-400">
                            {lead.job_title || "No title"} · {lead.company || "No company"}
                          </p>
                          <p className="text-[11px] text-slate-500">
                            {lead.email || "No email"} · {lead.industry || "General"}
                          </p>
                        </td>
                        <td className="p-4">
                          <span className="text-base font-bold text-indigo-500">
                            {lead.score}
                          </span>
                          <span className="text-xs text-slate-400">/100</span>
                        </td>
                        <td className="p-4">
                          <Badge
                            tone={
                              lead.status === "Hot"
                                ? "hot"
                                : lead.status === "Warm"
                                ? "warm"
                                : "cold"
                            }
                          >
                            {lead.status}
                          </Badge>
                        </td>
                        <td className="p-4 text-xs">
                          <Badge tone="indigo">{lead.pipeline_stage}</Badge>
                        </td>
                        <td className="p-4 text-xs text-slate-400">
                          {lead.assigned_to_name || "Unassigned"}
                        </td>
                        <td className="p-4 text-xs font-medium">
                          ${(lead.deal_value || 0).toLocaleString()}
                        </td>
                        <td className="p-4 text-right">
                          <Link href={`/leads/${lead.id}`}>
                            <Button size="sm" variant="outline">
                              Open Profile
                            </Button>
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="px-4 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs text-slate-400">
                <span>
                  Page {data.page} of {data.total_pages} ({data.total} leads)
                </span>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => p - 1)}
                  >
                    Previous
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={page >= data.total_pages}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </Card>
      </div>

      {/* Import CSV / Excel Modal */}
      <Modal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Import Leads (CSV or Excel)"
      >
        <div className="space-y-4">
          <p className="text-xs text-slate-400">
            Upload a <code>.csv</code> or <code>.xlsx</code> file. Required column:{" "}
            <strong>name</strong> (optional: email, phone, company, job_title, company_size,
            industry, location, budget, business_requirements). Duplicates and invalid emails
            are automatically validated and reported.
          </p>
          <input
            type="file"
            accept=".csv,.xlsx,.xls"
            onChange={(e) => setImportFile(e.target.files?.[0] || null)}
            className="block w-full text-sm text-slate-400 file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:bg-indigo-600 file:text-white file:text-xs file:font-semibold hover:file:bg-indigo-500"
          />
          <Button
            onClick={handleImport}
            disabled={!importFile}
            loading={importing}
            className="w-full"
          >
            Upload & Score Leads
          </Button>

          {importResult && (
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
              <p className="font-semibold text-sm">Import Summary: {importResult.filename}</p>
              <div className="grid grid-cols-2 gap-2">
                <div>Total Rows: <strong>{importResult.total_records}</strong></div>
                <div className="text-emerald-400">Imported: <strong>{importResult.imported_records}</strong></div>
                <div className="text-amber-400">Duplicates Skipped: <strong>{importResult.duplicate_records}</strong></div>
                <div className="text-rose-400">Invalid / Failed: <strong>{importResult.invalid_records + importResult.failed_records}</strong></div>
              </div>
              {importResult.errors?.length > 0 && (
                <div className="mt-2 max-h-32 overflow-y-auto text-[11px] text-slate-400 space-y-1">
                  {importResult.errors.slice(0, 10).map((e: any, i: number) => (
                    <p key={i}>Row {e.row}: {e.reason}</p>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </Modal>

      {/* Uploaded Source Batches Modal */}
      <Modal
        open={batchesOpen}
        onClose={() => setBatchesOpen(false)}
        title="Uploaded CSV & Excel Batches"
        maxWidth="max-w-2xl"
      >
        {sourceFiles.length === 0 ? (
          <p className="text-xs text-slate-400 py-6 text-center">
            No file batches uploaded yet.
          </p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="pb-2">Filename</th>
                <th className="pb-2">Imported</th>
                <th className="pb-2">Duplicates</th>
                <th className="pb-2">Invalid</th>
                <th className="pb-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {sourceFiles.map((f) => (
                <tr key={f.id}>
                  <td className="py-2.5 font-semibold">{f.filename}</td>
                  <td className="py-2.5 text-emerald-400">{f.imported_count}</td>
                  <td className="py-2.5 text-amber-400">{f.duplicate_count}</td>
                  <td className="py-2.5 text-rose-400">{f.invalid_count}</td>
                  <td className="py-2.5 text-right">
                    {user?.role === "admin" && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => deleteSourceFile(f.id)}
                      >
                        <Trash2 className="w-3.5 h-3.5 text-rose-400" />
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Modal>
    </AppShell>
  );
}
