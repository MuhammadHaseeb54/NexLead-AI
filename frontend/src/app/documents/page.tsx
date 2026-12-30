"use client";

import React, { useEffect, useState } from "react";
import { Database, FileText, RefreshCw, Trash2, Upload } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSpinner,
  Select,
  Textarea,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

export default function DocumentsPage() {
  const { user, toast } = useApp();
  const [docs, setDocs] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [file, setFile] = useState<File | null>(null);
  const [category, setCategory] = useState("pricing");
  const [uploading, setUploading] = useState(false);
  const [reindexing, setReindexing] = useState(false);

  // Raw FAQ / Text ingestion
  const [textTitle, setTextTitle] = useState("");
  const [textBody, setTextBody] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const [d, s] = await Promise.all([
        apiRequest<any[]>("/api/knowledge/documents"),
        apiRequest<any>("/api/knowledge/stats"),
      ]);
      setDocs(d);
      setStats(s);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("category", category);
      const doc = await apiRequest("/api/knowledge/upload", {
        method: "POST",
        body: fd,
      });
      toast(`Indexed "${doc.original_filename}" (${doc.chunk_count} chunks)`, "success");
      setFile(null);
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setUploading(false);
    }
  };

  const handleTextAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!textTitle.trim() || !textBody.trim()) return;
    setUploading(true);
    try {
      await apiRequest("/api/knowledge/text", {
        method: "POST",
        body: JSON.stringify({
          title: textTitle.trim(),
          content: textBody.trim(),
          category,
        }),
      });
      toast("Knowledge text indexed into FAISS vector store", "success");
      setTextTitle("");
      setTextBody("");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setUploading(false);
    }
  };

  const handleReindex = async () => {
    setReindexing(true);
    try {
      const res = await apiRequest("/api/knowledge/reindex", { method: "POST" });
      toast(`Re-indexed ${res.documents_reindexed} docs (${res.total_chunks} chunks)`, "success");
      load();
    } catch (err: any) {
      toast(err.message, "error");
    } finally {
      setReindexing(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this document from the vector store?")) return;
    await apiRequest(`/api/knowledge/documents/${id}`, { method: "DELETE" });
    toast("Document deleted", "info");
    load();
  };

  return (
    <AppShell
      title="Knowledge Base & Vector Store"
      subtitle="Upload PDF, DOCX, and TXT sales docs into the Sentence Transformers + FAISS RAG pipeline"
      actions={
        user?.role === "admin" ? (
          <Button size="sm" variant="outline" onClick={handleReindex} loading={reindexing}>
            <RefreshCw className="w-4 h-4" /> Re-index Vectors
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-6">
        {stats && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card className="p-4">
              <p className="text-xs text-slate-400">Indexed Documents</p>
              <p className="text-2xl font-bold mt-1">{stats.total_documents}</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-slate-400">Vector Chunks</p>
              <p className="text-2xl font-bold mt-1">{stats.total_chunks}</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-slate-400">Embedding Engine</p>
              <p className="text-sm font-semibold mt-1 truncate">
                {stats.embedding_model}
              </p>
            </Card>
          </div>
        )}

        {user?.role === "admin" && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="p-6 space-y-4">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <Upload className="w-4 h-4 text-indigo-400" /> Upload Document (PDF, DOCX, TXT)
              </h3>
              <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="pricing">Pricing Document</option>
                <option value="faq">Business FAQs</option>
                <option value="service">Service Descriptions</option>
                <option value="guideline">Sales Guidelines</option>
                <option value="product">Product Documentation</option>
                <option value="general">General</option>
              </Select>
              <input
                type="file"
                accept=".pdf,.docx,.txt,.md"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="block w-full text-xs text-slate-400 file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:bg-indigo-600 file:text-white"
              />
              <Button onClick={handleUpload} disabled={!file} loading={uploading}>
                Upload & Embed Document
              </Button>
            </Card>

            <Card className="p-6">
              <h3 className="text-sm font-semibold flex items-center gap-2 mb-3">
                <Database className="w-4 h-4 text-cyan-400" /> Quick-Add FAQ or Policy Text
              </h3>
              <form onSubmit={handleTextAdd} className="space-y-3">
                <Input
                  value={textTitle}
                  onChange={(e) => setTextTitle(e.target.value)}
                  placeholder="Title (e.g., Enterprise Pricing FAQ)"
                />
                <Textarea
                  rows={3}
                  value={textBody}
                  onChange={(e) => setTextBody(e.target.value)}
                  placeholder="Paste verified pricing, SLA, or policy text..."
                />
                <Button type="submit" loading={uploading}>
                  Index Text
                </Button>
              </form>
            </Card>
          </div>
        )}

        <Card className="overflow-hidden">
          {loading ? (
            <LoadingSpinner />
          ) : docs.length === 0 ? (
            <EmptyState
              icon={<FileText className="w-7 h-7" />}
              title="No documents indexed yet"
              description="Upload PDFs, DOCX files, or text FAQs so the RAG Knowledge Assistant can cite your real business material."
            />
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-slate-900/60 border-b border-slate-200 dark:border-slate-800 text-xs text-slate-400">
                <tr>
                  <th className="p-4">Document</th>
                  <th className="p-4">Category</th>
                  <th className="p-4">Chunks</th>
                  <th className="p-4">Status</th>
                  <th className="p-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {docs.map((d) => (
                  <tr key={d.id}>
                    <td className="p-4 font-medium">{d.original_filename}</td>
                    <td className="p-4"><Badge tone="indigo">{d.category}</Badge></td>
                    <td className="p-4 text-xs">{d.chunk_count}</td>
                    <td className="p-4"><Badge tone="success">{d.status}</Badge></td>
                    <td className="p-4 text-right">
                      {user?.role === "admin" && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleDelete(d.id)}
                        >
                          <Trash2 className="w-4 h-4 text-rose-400" />
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
