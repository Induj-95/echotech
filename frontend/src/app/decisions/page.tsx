"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ExternalLink,
  GitBranch,
  History,
  Search,
  UserCheck,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { DecisionItem } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, Input, Select } from "@/components/ui/card";
import { formatDate } from "@/lib/utils";

export default function DecisionsPage() {
  const [decisions, setDecisions] = useState<DecisionItem[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      if (search) p.set("search", search);
      if (statusFilter) p.set("status", statusFilter);
      const res = await apiFetch<{ items: DecisionItem[] }>(
        `/decisions?${p.toString()}`
      );
      setDecisions(res.items);
      if (res.items.length > 0 && !selected) {
        inspectDecision(res.items[0].id);
      }
    } finally {
      setLoading(false);
    }
  };

  const inspectDecision = async (id: string) => {
    const res = await apiFetch(`/decisions/${id}`);
    setSelected(res);
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <GitBranch className="h-6 w-6 text-emerald-400" /> Decision Intelligence
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Chronological decision history: what was decided, by whom, why, alternatives considered, and whether it changed later.
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 absolute left-3 top-2.5 text-[var(--text-muted)]" />
          <Input
            className="pl-9"
            placeholder="Search decisions, rationale, or technologies..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
          />
        </div>
        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Decision States</option>
          <option value="active">Active</option>
          <option value="superseded">Superseded / Changed</option>
        </Select>
        <Button variant="outline" onClick={load}>
          Search
        </Button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-5 space-y-3 max-h-[680px] overflow-y-auto pr-1">
          {loading ? (
            <Card className="p-4 text-sm text-[var(--text-muted)]">Loading decision timeline...</Card>
          ) : decisions.length === 0 ? (
            <Card className="p-4 text-sm text-[var(--text-muted)]">No decision records found.</Card>
          ) : (
            decisions.map((d) => (
              <button
                key={d.id}
                onClick={() => inspectDecision(d.id)}
                className={`w-full text-left echo-card p-4 space-y-2 transition-colors cursor-pointer ${
                  selected?.decision?.id === d.id
                    ? "border-emerald-500/60 bg-emerald-500/5"
                    : "hover:border-sky-500/40"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="blue">{d.project}</Badge>
                  <div className="flex items-center gap-1.5">
                    {d.is_demo && <Badge variant="muted">DEMO</Badge>}
                    <Badge variant={d.status === "active" ? "success" : "warning"}>
                      {d.status}
                    </Badge>
                  </div>
                </div>
                <div className="text-sm font-semibold">{d.title}</div>
                <div className="text-[11px] text-[var(--text-muted)] flex justify-between">
                  <span>{d.decision_maker} • {d.team}</span>
                  <span>{formatDate(d.decided_at)}</span>
                </div>
              </button>
            ))
          )}
        </div>

        <Card className="lg:col-span-7 p-5 space-y-5 max-h-[680px] overflow-y-auto">
          {!selected ? (
            <p className="text-sm text-[var(--text-muted)]">
              Select a decision on the timeline to inspect full reasoning, alternatives, evidence, and supersession history.
            </p>
          ) : (
            <>
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="blue">{selected.decision.project}</Badge>
                  <Badge variant="muted">{selected.decision.team}</Badge>
                  <Badge variant={selected.decision.status === "active" ? "success" : "warning"}>
                    {selected.decision.status}
                  </Badge>
                </div>
                <h2 className="text-lg font-bold">{selected.decision.title}</h2>
                <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--text-muted)]">
                  <span className="flex items-center gap-1">
                    <UserCheck className="h-3.5 w-3.5" /> Decided by: {selected.decision.decision_maker}
                  </span>
                  <span className="flex items-center gap-1">
                    <History className="h-3.5 w-3.5" /> Date: {formatDate(selected.decision.decided_at)}
                  </span>
                </div>
              </div>

              <div className="echo-surface rounded-lg p-4 space-y-2">
                <div className="text-xs font-semibold text-emerald-400">What Was Decided</div>
                <p className="text-sm text-[var(--text-primary)] leading-relaxed">
                  {selected.decision.decision_summary}
                </p>
              </div>

              <div className="echo-surface rounded-lg p-4 space-y-2">
                <div className="text-xs font-semibold text-violet-400">Why (Rationale &amp; Reasoning)</div>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                  {selected.decision.reasoning}
                </p>
              </div>

              {selected.decision.alternatives_considered?.length > 0 && (
                <div className="echo-surface rounded-lg p-4 space-y-2">
                  <div className="text-xs font-semibold text-sky-400">Alternatives Considered</div>
                  <div className="flex flex-wrap gap-2">
                    {selected.decision.alternatives_considered.map((alt: string) => (
                      <Badge key={alt} variant="muted">{alt}</Badge>
                    ))}
                  </div>
                </div>
              )}

              {selected.decision.supporting_evidence?.length > 0 && (
                <div className="echo-surface rounded-lg p-4 space-y-2">
                  <div className="text-xs font-semibold text-amber-400">Outcome &amp; Supporting Evidence</div>
                  <ul className="list-disc pl-4 text-xs text-[var(--text-secondary)] space-y-1">
                    {selected.decision.supporting_evidence.map((ev: string, i: number) => (
                      <li key={i}>{ev}</li>
                    ))}
                  </ul>
                </div>
              )}

              {selected.superseded_by && (
                <div className="p-4 rounded-lg bg-amber-500/10 border border-amber-500/30 space-y-2">
                  <div className="text-xs font-semibold text-amber-400">
                    Later Changed / Superseded
                  </div>
                  <p className="text-xs text-[var(--text-secondary)]">
                    {selected.decision.change_reason}
                  </p>
                  <button
                    onClick={() => inspectDecision(selected.superseded_by.id)}
                    className="text-xs font-medium text-sky-400 hover:underline flex items-center gap-1 cursor-pointer"
                  >
                    Inspect newer decision: {selected.superseded_by.title}
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}

              {selected.supersedes?.length > 0 && (
                <div className="p-4 rounded-lg bg-violet-500/10 border border-violet-500/30 space-y-2">
                  <div className="text-xs font-semibold text-violet-400">
                    Supersedes Earlier Decision(s)
                  </div>
                  {selected.supersedes.map((old: DecisionItem) => (
                    <button
                      key={old.id}
                      onClick={() => inspectDecision(old.id)}
                      className="block text-xs text-sky-400 hover:underline cursor-pointer"
                    >
                      {old.title} ({formatDate(old.decided_at)})
                    </button>
                  ))}
                </div>
              )}

              <div className="space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Source Citations
                </div>
                {(selected.decision.citations || []).map((c: any, idx: number) => (
                  <Link
                    key={idx}
                    href={`/vault?doc=${c.document_id}`}
                    className="echo-surface rounded-lg p-3 block hover:border-sky-500/40"
                  >
                    <div className="text-xs font-semibold flex items-center gap-1 text-sky-400">
                      {c.document_title} <ExternalLink className="h-3 w-3" />
                    </div>
                    <div className="text-[11px] text-[var(--text-muted)]">
                      p.{c.page_number} • {c.section_title}
                    </div>
                  </Link>
                ))}
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
