"use client";

import React, { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3, Cpu, DatabaseZap, AlertCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { AnalyticsOverview } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<AnalyticsOverview>("/analytics/overview")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return (
      <div className="text-sm text-[var(--text-muted)]">
        Computing real-time organizational analytics from database...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <BarChart3 className="h-6 w-6 text-sky-400" /> Knowledge &amp; AI Cost Analytics
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          All metrics are computed directly from live PostgreSQL/SQLite tables and token usage logs.
        </p>
      </div>

      {/* Totals */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <Card className="p-4">
          <div className="text-xs text-[var(--text-muted)]">Indexed Chunks</div>
          <div className="text-2xl font-bold mt-1">{data.totals.chunks}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-[var(--text-muted)]">Knowledge Units</div>
          <div className="text-2xl font-bold mt-1">{data.totals.knowledge_units}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-[var(--text-muted)]">Decisions Tracked</div>
          <div className="text-2xl font-bold mt-1">{data.totals.decisions_extracted}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-[var(--text-muted)]">Proactive Discoveries</div>
          <div className="text-2xl font-bold mt-1">{data.totals.discoveries_generated}</div>
        </Card>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold">Document Ingestion Timeline</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.ingestion_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis dataKey="period" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0c1222",
                    border: "1px solid rgba(148,163,184,0.2)",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="documents"
                  stroke="#8b5cf6"
                  fill="rgba(139,92,246,0.25)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold">Project Knowledge Balance</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.project_breakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis dataKey="project" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0c1222",
                    border: "1px solid rgba(148,163,184,0.2)",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="documents" fill="#38bdf8" name="Docs" radius={[4, 4, 0, 0]} />
                <Bar dataKey="decisions" fill="#8b5cf6" name="Decisions" radius={[4, 4, 0, 0]} />
                <Bar dataKey="problems" fill="#f43f5e" name="Problems" radius={[4, 4, 0, 0]} />
                <Bar dataKey="solutions" fill="#10b981" name="Solutions" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Entities, Gaps, AI Cost Telemetry */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <DatabaseZap className="h-4 w-4 text-violet-400" /> Most Connected Entities
          </h2>
          <div className="space-y-2">
            {data.most_connected_entities.map((e) => (
              <div
                key={e.id}
                className="echo-surface rounded-lg px-3 py-2 flex items-center justify-between text-xs"
              >
                <div>
                  <span className="font-semibold">{e.name}</span>
                  <span className="ml-2 text-[var(--text-muted)]">({e.type})</span>
                </div>
                <Badge variant="blue">{e.connections} links</Badge>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-amber-400" /> Detected Knowledge Gaps
          </h2>
          {data.knowledge_gaps.length === 0 ? (
            <p className="text-xs text-emerald-400">No critical documentation gaps detected.</p>
          ) : (
            <div className="space-y-2">
              {data.knowledge_gaps.map((g, idx) => (
                <div key={idx} className="echo-surface rounded-lg p-3 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold">{g.area}</span>
                    <Badge variant={g.severity === "high" ? "danger" : "warning"}>
                      {g.gap_type}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-[var(--text-muted)]">{g.detail}</p>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <Cpu className="h-4 w-4 text-emerald-400" /> AI Token &amp; Cache Efficiency
          </h2>
          <div className="space-y-2 text-xs">
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Input Tokens Tracked</span>
              <span className="font-mono font-semibold">
                {data.ai_efficiency.total_input_tokens.toLocaleString()}
              </span>
            </div>
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Output Tokens Tracked</span>
              <span className="font-mono font-semibold">
                {data.ai_efficiency.total_output_tokens.toLocaleString()}
              </span>
            </div>
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Estimated API Cost</span>
              <span className="font-mono font-semibold text-emerald-400">
                ${data.ai_efficiency.estimated_cost_usd.toFixed(5)}
              </span>
            </div>
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Cache Backend</span>
              <Badge variant="default">{data.ai_efficiency.cache_backend}</Badge>
            </div>
            <div className="echo-surface rounded-lg p-3 flex justify-between">
              <span className="text-[var(--text-muted)]">Runtime Cache Hits / Misses</span>
              <span className="font-mono">
                {data.ai_efficiency.runtime_cache_hits} / {data.ai_efficiency.runtime_cache_misses}
              </span>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
