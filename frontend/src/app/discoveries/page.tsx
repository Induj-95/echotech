"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Check,
  ExternalLink,
  Lightbulb,
  Radar,
  Sparkles,
  XCircle,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { DiscoveryItem } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, Select } from "@/components/ui/card";
import { formatDate, pct } from "@/lib/utils";

export default function DiscoveriesPage() {
  const [items, setItems] = useState<DiscoveryItem[]>([]);
  const [typeFilter, setTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      if (typeFilter) p.set("discovery_type", typeFilter);
      if (statusFilter) p.set("status", statusFilter);
      const res = await apiFetch<{ items: DiscoveryItem[] }>(
        `/discoveries?${p.toString()}`
      );
      setItems(res.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [typeFilter, statusFilter]);

  const handleScan = async () => {
    setScanning(true);
    try {
      await apiFetch("/discoveries/scan", { method: "POST" });
      await load();
    } finally {
      setScanning(false);
    }
  };

  const updateStatus = async (id: string, status: string) => {
    await apiFetch(`/discoveries/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Sparkles className="h-6 w-6 text-violet-400" /> Forgotten Knowledge Discovery
          </h1>
          <p className="text-sm text-[var(--text-muted)]">
            Proactively surfaces historical solutions, lessons, and decisions from unrelated projects when new challenges emerge.
          </p>
        </div>
        <Button onClick={handleScan} disabled={scanning}>
          <Radar className={`h-4 w-4 ${scanning ? "animate-spin" : ""}`} />
          {scanning ? "Scanning Organizational Memory..." : "Run Discovery Scan"}
        </Button>
      </div>

      <Card className="p-4 border-violet-500/30 bg-violet-950/15 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
        <div className="space-y-1">
          <div className="font-semibold text-violet-300">How Echo Prevents Repeated Mistakes</div>
          <p className="text-[var(--text-secondary)]">
            When a team logs an incident or architecture challenge, Echo scores Semantic Similarity + Shared Concepts + Problem-to-Solution Pairing across older projects and surfaces forgotten fixes with verifiable citations.
          </p>
        </div>
        <Badge variant="default" className="shrink-0">Signature Innovation</Badge>
      </Card>

      <div className="flex flex-wrap gap-3">
        <Select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All Discovery Types</option>
          <option value="reusable_solution">Reusable Solutions</option>
          <option value="repeated_problem">Repeated Problems</option>
          <option value="forgotten_decision">Forgotten Decisions</option>
          <option value="historical_lesson">Historical Lessons</option>
          <option value="unused_knowledge">Unused Knowledge</option>
          <option value="related_discussion">Related Discussions</option>
        </Select>

        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="new">New</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="applied">Applied</option>
          <option value="dismissed">Dismissed</option>
        </Select>
      </div>

      {loading ? (
        <Card className="p-6 text-sm text-[var(--text-muted)]">
          Analyzing cross-project semantic connections...
        </Card>
      ) : items.length === 0 ? (
        <Card className="p-6 text-sm text-[var(--text-muted)]">
          No forgotten knowledge discoveries match your current filter.
        </Card>
      ) : (
        <div className="space-y-4">
          {items.map((d) => (
            <Card key={d.id} className="p-5 space-y-4 border-violet-500/25">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="default">{d.discovery_type.replace("_", " ")}</Badge>
                  <Badge variant="blue">Current: {d.project}</Badge>
                  <Badge
                    variant={
                      d.status === "applied"
                        ? "success"
                        : d.status === "acknowledged"
                        ? "blue"
                        : d.status === "dismissed"
                        ? "muted"
                        : "warning"
                    }
                  >
                    {d.status}
                  </Badge>
                  {d.is_demo && <Badge variant="muted">DEMO</Badge>}
                </div>
                <div className="text-sm font-mono font-bold text-emerald-400">
                  {pct(d.relevance_score)} Relevance Score
                </div>
              </div>

              <h2 className="text-base font-bold">{d.title}</h2>

              {/* Cross-Project Visual Bridge */}
              {d.citations.length >= 2 && (
                <div className="echo-surface rounded-lg p-3 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-2">
                    <Badge variant="blue">Current Issue</Badge>
                    <span className="font-semibold">{d.citations[0].project}</span>
                    <span className="text-[var(--text-muted)] truncate max-w-[180px]">{d.citations[0].document_title}</span>
                  </div>
                  <div className="px-2.5 py-0.5 rounded-full bg-violet-600/20 border border-violet-500/40 text-violet-300 font-mono font-semibold shrink-0">
                    ── {pct(d.relevance_score)} Bridge ──▶
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="success">Forgotten Fix</Badge>
                    <span className="font-semibold">{d.citations[1].project}</span>
                    <span className="text-[var(--text-muted)] truncate max-w-[180px]">{d.citations[1].document_title}</span>
                  </div>
                </div>
              )}

              {/* Multi-Factor Relevance Breakdown */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                {[
                  { label: "Semantic Similarity", val: d.semantic_score },
                  { label: "Entity Overlap", val: d.entity_overlap_score },
                  { label: "Context Pairing", val: d.context_score },
                  { label: "Temporal Recency", val: d.recency_score },
                ].map((m) => (
                  <div key={m.label} className="echo-surface rounded-lg p-2.5">
                    <div className="text-[11px] text-[var(--text-muted)]">{m.label}</div>
                    <div className="text-xs font-mono font-semibold mt-0.5">{pct(m.val)}</div>
                    <div className="h-1.5 rounded-full bg-slate-700/40 mt-1.5 overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-violet-500 to-sky-400"
                        style={{ width: `${Math.min(100, Math.round(m.val * 100))}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div className="space-y-2 text-sm">
                <p className="text-[var(--text-secondary)] leading-relaxed">
                  <span className="font-semibold text-[var(--text-primary)]">Why This Matters: </span>
                  {d.explanation}
                </p>
                {d.recommendation && (
                  <div className="flex items-start gap-2 p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-300">
                    <Lightbulb className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>{d.recommendation}</span>
                  </div>
                )}
              </div>

              {d.shared_entities.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs text-[var(--text-muted)] mr-1">Shared concepts:</span>
                  {d.shared_entities.map((ent) => (
                    <span
                      key={ent}
                      className="text-[11px] px-2 py-0.5 rounded bg-violet-500/15 text-violet-300"
                    >
                      {ent}
                    </span>
                  ))}
                </div>
              )}

              {/* Dual Citations */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {d.citations.map((cit, i) => (
                  <div key={i} className="echo-surface rounded-lg p-3 space-y-1.5">
                    <div className="flex items-center justify-between text-[11px]">
                      <Badge variant={cit.role === "historical_discovery" ? "default" : "blue"}>
                        {cit.role === "historical_discovery" ? "Historical Source" : "Current Activity"}
                      </Badge>
                      <span className="text-[var(--text-muted)]">
                        {cit.project} • {formatDate(cit.date)}
                      </span>
                    </div>
                    <Link
                      href={`/vault?doc=${cit.document_id}`}
                      className="text-xs font-semibold hover:text-sky-400 flex items-center gap-1"
                    >
                      {cit.document_title}
                      <ExternalLink className="h-3 w-3 shrink-0" />
                    </Link>
                    <p className="text-xs text-[var(--text-secondary)] italic">
                      &ldquo;{cit.quote}&rdquo;
                    </p>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => updateStatus(d.id, "acknowledged")}
                >
                  <Check className="h-3.5 w-3.5" /> Acknowledge
                </Button>
                <Button
                  size="sm"
                  onClick={() => updateStatus(d.id, "applied")}
                >
                  <Sparkles className="h-3.5 w-3.5" /> Mark Applied
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => updateStatus(d.id, "dismissed")}
                >
                  <XCircle className="h-3.5 w-3.5" /> Dismiss
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
