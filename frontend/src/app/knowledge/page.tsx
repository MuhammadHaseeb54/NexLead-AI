"use client";

import React, { useState } from "react";
import Link from "next/link";
import { BookOpen, FileText, Search, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Select } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

export default function KnowledgeAssistantPage() {
  const { toast } = useApp();
  const [question, setQuestion] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState<any[]>([]);

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setLoading(true);
    try {
      const res = await apiRequest("/api/knowledge/query", {
        method: "POST",
        body: JSON.stringify({
          question: question.trim(),
          top_k: 4,
          category: category || null,
        }),
      });
      setHistory((prev) => [res, ...prev]);
      setQuestion("");
    } catch (err: any) {
      toast(err.message || "RAG query failed", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell
      title="RAG Sales Knowledge Assistant"
      subtitle="Strictly grounded Q&A over uploaded pricing sheets, FAQs, policies, and product docs with citations"
      actions={
        <Link href="/documents">
          <Button size="sm" variant="outline">
            <FileText className="w-4 h-4" /> Manage Knowledge Docs
          </Button>
        </Link>
      }
    >
      <div className="max-w-4xl space-y-6">
        <Card className="p-6">
          <form onSubmit={handleAsk} className="space-y-3">
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
                <Input
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask about pricing tiers, dispatch policies, SLAs, FAQs, or objection responses..."
                  className="pl-10"
                />
              </div>
              <Select
                className="sm:w-44"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
              >
                <option value="">All Categories</option>
                <option value="pricing">Pricing</option>
                <option value="faq">FAQs</option>
                <option value="service">Services</option>
                <option value="guideline">Guidelines</option>
                <option value="product">Product</option>
              </Select>
              <Button type="submit" loading={loading}>
                Ask RAG
              </Button>
            </div>
            <p className="text-xs text-slate-400 flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              Anti-hallucination guardrail active: answers are restricted to retrieved business documents.
            </p>
          </form>
        </Card>

        {history.length === 0 ? (
          <Card className="p-10 text-center">
            <BookOpen className="w-8 h-8 text-indigo-400 mx-auto mb-3" />
            <h3 className="text-sm font-semibold">Ready to answer grounded sales questions</h3>
            <p className="text-xs text-slate-400 mt-1">
              Try asking: &ldquo;What is our dispatch fee and do we enforce forced dispatch?&rdquo;
            </p>
          </Card>
        ) : (
          <div className="space-y-4">
            {history.map((item, idx) => (
              <Card key={idx} className="p-6 space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <p className="text-sm font-semibold text-indigo-400">
                    Q: {item.question}
                  </p>
                  <Badge tone={item.grounded ? "success" : "warning"}>
                    {item.grounded ? "Grounded Answer" : "Not In KB"}
                  </Badge>
                </div>
                <p className="text-sm whitespace-pre-wrap leading-relaxed">
                  {item.answer}
                </p>

                {item.citations?.length > 0 && (
                  <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                    <p className="text-xs font-semibold text-slate-400 uppercase">
                      Retrieved Sources ({item.citations.length})
                    </p>
                    {item.citations.map((c: any, ci: number) => (
                      <div
                        key={ci}
                        className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold">{c.source}</span>
                          <Badge tone="cyan">
                            Relevance: {(c.relevance_score * 100).toFixed(0)}%
                          </Badge>
                        </div>
                        <p className="text-slate-400 line-clamp-3">{c.excerpt}</p>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
