"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, ExternalLink, RotateCcw, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { ConflictItem } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, Input, Select } from "@/components/ui/card";
import { formatDate, pct } from "@/lib/utils";

export default function ConflictsPage() {
  const [conflicts, setConflicts] = useState<ConflictItem[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      if (statusFilter) p.set("status", statusFilter);
      if (severityFilter) p.set("severity", severityFilter);
      const res = await apiFetch<{ items: ConflictItem[] }>(
        `/conflicts?${p.toString()}`
      );
      setConflicts(res.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter, severityFilter]);

  const handleUpdate = async (id: string, status: string) => {
    await apiFetch(`/conflicts/${id}`, {
      method: "PATCH",
      body: JSON.stringify({
        status,
        resolution_note: notes[id] || `Marked ${status} via Conflict Monitor`,
      }),
    });
    await load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <AlertTriangle className="h-6 w-6 text-amber-400" /> Conflict &amp; Outdated Knowledge Monitor
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Detects contradictory decisions, quantitative policy mismatches, and superseded solutions without overwriting historical records.
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="unresolved">Unresolved</option>
          <option value="resolved">Resolved</option>
          <option value="dismissed">Dismissed</option>
        </Select>
        <Select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}>
          <option value="">All Severities</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </Select>
      </div>

      {loading ? (
        <Card className="p-6 text-sm text-[var(--text-muted)]">
          Scanning organizational records for contradictions...
        </Card>
      ) : conflicts.length === 0 ? (
        <Card className="p-6 text-sm text-[var(--text-muted)]">
          No conflicts matching current filters.
        </Card>
      ) : (
        <div className="space-y-4">
          {conflicts.map((c) => (
            <Card key={c.id} className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge
                    variant={
                      c.severity === "high"
                        ? "danger"
                        : c.severity === "medium"
                        ? "warning"
                        : "muted"
                    }
                  >
                    {c.severity} severity
                  </Badge>
                  <Badge variant="default">{c.conflict_type.replace("_", " ")}</Badge>
                  <Badge variant="blue">{c.project}</Badge>
                  <Badge
                    variant={
                      c.status === "resolved"
                        ? "success"
                        : c.status === "dismissed"
                        ? "muted"
                        : "warning"
                    }
                  >
                    {c.status}
                  </Badge>
                  {c.is_demo && <Badge variant="muted">DEMO</Badge>}
                </div>
                <span className="text-xs font-mono text-[var(--text-muted)]">
                  {pct(c.confidence)} confidence
                </span>
              </div>

              <div>
                <h2 className="text-base font-bold">{c.title}</h2>
                <p className="text-xs text-[var(--text-secondary)] mt-1">{c.description}</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="echo-surface rounded-lg p-3.5 space-y-2 border-l-4 border-l-amber-500/70">
                  <div className="flex items-center justify-between text-[11px] text-[var(--text-muted)]">
                    <span className="font-semibold text-amber-400">Earlier Statement</span>
                    <span>{formatDate(c.date_a)}</span>
                  </div>
                  <p className="text-xs text-[var(--text-primary)]">&ldquo;{c.statement_a}&rdquo;</p>
                  {c.source_a?.document_id && (
                    <Link
                      href={`/vault?doc=${c.source_a.document_id}`}
                      className="text-[11px] text-sky-400 hover:underline inline-flex items-center gap-1"
                    >
                      {c.source_a.document_title} (p.{c.source_a.page_number ?? 1})
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  )}
                </div>

                <div className="echo-surface rounded-lg p-3.5 space-y-2 border-l-4 border-l-violet-500/70">
                  <div className="flex items-center justify-between text-[11px] text-[var(--text-muted)]">
                    <span className="font-semibold text-violet-400">Newer / Conflicting Statement</span>
                    <span>{formatDate(c.date_b)}</span>
                  </div>
                  <p className="text-xs text-[var(--text-primary)]">&ldquo;{c.statement_b}&rdquo;</p>
                  {c.source_b?.document_id && (
                    <Link
                      href={`/vault?doc=${c.source_b.document_id}`}
                      className="text-[11px] text-sky-400 hover:underline inline-flex items-center gap-1"
                    >
                      {c.source_b.document_title} (p.{c.source_b.page_number ?? 1})
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  )}
                </div>
              </div>

              {c.status === "unresolved" ? (
                <div className="flex flex-col sm:flex-row gap-2 pt-1">
                  <Input
                    placeholder="Add resolution note (e.g., Confirmed Policy v2 supersedes v1)..."
                    value={notes[c.id] || ""}
                    onChange={(e) => setNotes((prev) => ({ ...prev, [c.id]: e.target.value }))}
                  />
                  <Button size="sm" onClick={() => handleUpdate(c.id, "resolved")}>
                    <CheckCircle2 className="h-3.5 w-3.5" /> Resolve
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleUpdate(c.id, "dismissed")}
                  >
                    <XCircle className="h-3.5 w-3.5" /> Dismiss
                  </Button>
                </div>
              ) : (
                <div className="flex items-center justify-between p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-xs">
                  <div>
                    <span className="font-semibold text-emerald-400">
                      {c.status.toUpperCase()}
                    </span>{" "}
                    by {c.resolved_by || "Reviewer"}: {c.resolution_note}
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => handleUpdate(c.id, "unresolved")}
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Reopen
                  </Button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
