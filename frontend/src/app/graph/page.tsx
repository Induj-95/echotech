"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Compass, ExternalLink, Network, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { GraphEdge, GraphNode } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, Input, Select } from "@/components/ui/card";

const TYPE_COLORS: Record<string, string> = {
  project: "#38bdf8",
  team: "#818cf8",
  employee: "#34d399",
  technology: "#a78bfa",
  decision: "#f59e0b",
  problem: "#f43f5e",
  solution: "#10b981",
  event: "#fb923c",
  document: "#64748b",
};

export default function KnowledgeGraphPage() {
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [edges, setEdges] = useState<GraphEdge[]>([]);
  const [search, setSearch] = useState("");
  const [nodeType, setNodeType] = useState("");
  const [centerId, setCenterId] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [loading, setLoading] = useState(true);

  const loadGraph = async (
    center?: string | null,
    searchOverride?: string,
    typeOverride?: string
  ) => {
    setLoading(true);
    try {
      const qVal = searchOverride !== undefined ? searchOverride : search;
      const tVal = typeOverride !== undefined ? typeOverride : nodeType;
      const p = new URLSearchParams({ limit: "75" });
      if (qVal) p.set("search", qVal);
      if (tVal) p.set("node_type", tVal);
      if (center) p.set("center_node_id", center);
      const res = await apiFetch<{ nodes: GraphNode[]; edges: GraphEdge[] }>(
        `/graph?${p.toString()}`
      );
      setNodes(res.nodes);
      setEdges(res.edges);
      if (res.nodes.length > 0) {
        setSelectedNode(res.nodes[0]);
      } else {
        setSelectedNode(null);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph(centerId);
  }, [nodeType, centerId]);

  // Deterministic circular/force-relaxed layout in SVG coordinates (860 x 560)
  const positions = useMemo(() => {
    const pos: Record<string, { x: number; y: number }> = {};
    const w = 860;
    const h = 560;
    const cx = w / 2;
    const cy = h / 2;

    nodes.forEach((n, idx) => {
      if (centerId && n.id === centerId) {
        pos[n.id] = { x: cx, y: cy };
      } else {
        const angle = (idx / Math.max(1, nodes.length)) * Math.PI * 2;
        const ring = n.node_type === "project" || n.node_type === "technology" ? 135 : 225;
        pos[n.id] = {
          x: cx + Math.cos(angle) * ring,
          y: cy + Math.sin(angle) * (ring * 0.85),
        };
      }
    });

    // Run 35 light force-directed relaxation iterations
    for (let iter = 0; iter < 35; iter++) {
      for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
          const a = pos[nodes[i].id];
          const b = pos[nodes[j].id];
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const dist = Math.max(18, Math.hypot(dx, dy));
          if (dist < 110) {
            const push = (110 - dist) * 0.08;
            const ux = dx / dist;
            const uy = dy / dist;
            a.x -= ux * push;
            a.y -= uy * push;
            b.x += ux * push;
            b.y += uy * push;
          }
        }
      }
      for (const e of edges) {
        const a = pos[e.source];
        const b = pos[e.target];
        if (!a || !b) continue;
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const dist = Math.max(1, Math.hypot(dx, dy));
        if (dist > 140) {
          const pull = (dist - 140) * 0.03;
          a.x += (dx / dist) * pull;
          a.y += (dy / dist) * pull;
          b.x -= (dx / dist) * pull;
          b.y -= (dy / dist) * pull;
        }
      }
      for (const n of nodes) {
        pos[n.id].x = Math.max(45, Math.min(w - 45, pos[n.id].x));
        pos[n.id].y = Math.max(35, Math.min(h - 35, pos[n.id].y));
      }
    }
    return pos;
  }, [nodes, edges, centerId]);

  const connectedEdges = useMemo(() => {
    if (!selectedNode) return [];
    return edges.filter(
      (e) => e.source === selectedNode.id || e.target === selectedNode.id
    );
  }, [edges, selectedNode]);

  const nodeById = useMemo(
    () => Object.fromEntries(nodes.map((n) => [n.id, n])),
    [nodes]
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Network className="h-6 w-6 text-sky-400" /> Organizational Knowledge Graph
          </h1>
          <p className="text-sm text-[var(--text-muted)]">
            Explore how people, teams, projects, technologies, decisions, problems, and solutions interconnect.
          </p>
        </div>
        {centerId && (
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setCenterId(null);
            }}
          >
            Reset Full Graph
          </Button>
        )}
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 absolute left-3 top-2.5 text-[var(--text-muted)]" />
          <Input
            className="pl-9"
            placeholder="Search entities (e.g. PgBouncer, Project Atlas, Maya Lin)..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadGraph(centerId)}
          />
        </div>
        <Select value={nodeType} onChange={(e) => setNodeType(e.target.value)}>
          <option value="">All Entity Types</option>
          {Object.keys(TYPE_COLORS).map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </Select>
        <Button variant="outline" onClick={() => loadGraph(centerId)}>
          Filter Graph
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-[var(--text-muted)] mr-1">Quick Explore:</span>
        {[
          { label: "Full Organization", q: "", t: "" },
          { label: "Cloud Computing", q: "Cloud Computing", t: "" },
          { label: "PgBouncer & DB Fixes", q: "PgBouncer", t: "" },
          { label: "Decisions", q: "", t: "decision" },
          { label: "Technologies", q: "", t: "technology" },
        ].map((preset) => (
          <Button
            key={preset.label}
            size="sm"
            variant="outline"
            onClick={() => {
              setSearch(preset.q);
              setNodeType(preset.t);
              setCenterId(null);
              loadGraph(null, preset.q, preset.t);
            }}
          >
            {preset.label}
          </Button>
        ))}
      </div>

      <div className="flex flex-wrap gap-2">
        {Object.entries(TYPE_COLORS).map(([type, color]) => (
          <span
            key={type}
            className="inline-flex items-center gap-1.5 text-[11px] px-2 py-0.5 rounded-full echo-surface"
          >
            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
            {type}
          </span>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <Card className="lg:col-span-8 p-2 overflow-hidden">
          {loading ? (
            <div className="h-[560px] flex items-center justify-center text-sm text-[var(--text-muted)]">
              Rendering organizational entity graph...
            </div>
          ) : nodes.length === 0 ? (
            <div className="h-[560px] flex items-center justify-center text-sm text-[var(--text-muted)]">
              No matching graph entities found.
            </div>
          ) : (
            <svg
              viewBox="0 0 860 560"
              className="w-full h-[560px] rounded-lg bg-[#050811]"
            >
              {edges.map((e) => {
                const a = positions[e.source];
                const b = positions[e.target];
                if (!a || !b) return null;
                const isHighlighted =
                  selectedNode &&
                  (e.source === selectedNode.id || e.target === selectedNode.id);
                return (
                  <g key={e.id}>
                    <line
                      x1={a.x}
                      y1={a.y}
                      x2={b.x}
                      y2={b.y}
                      stroke={isHighlighted ? "#8b5cf6" : "rgba(148,163,184,0.22)"}
                      strokeWidth={isHighlighted ? 2 : 1}
                    />
                  </g>
                );
              })}

              {nodes.map((n) => {
                const p = positions[n.id];
                if (!p) return null;
                const color = TYPE_COLORS[n.node_type] || "#94a3b8";
                const isSelected = selectedNode?.id === n.id;
                const radius = n.node_type === "project" ? 13 : 9;
                return (
                  <g
                    key={n.id}
                    transform={`translate(${p.x},${p.y})`}
                    className="cursor-pointer"
                    onClick={() => setSelectedNode(n)}
                  >
                    {isSelected && (
                      <circle r={radius + 6} fill="none" stroke="#fff" strokeWidth={1.5} opacity={0.8} />
                    )}
                    <circle r={radius} fill={color} opacity={0.92} />
                    <text
                      y={radius + 12}
                      textAnchor="middle"
                      fill="#e2e8f0"
                      fontSize="10"
                      fontWeight={isSelected ? "700" : "500"}
                    >
                      {n.name.length > 22 ? `${n.name.slice(0, 20)}…` : n.name}
                    </text>
                  </g>
                );
              })}
            </svg>
          )}
        </Card>

        <Card className="lg:col-span-4 p-4 space-y-4 max-h-[580px] overflow-y-auto">
          {!selectedNode ? (
            <p className="text-xs text-[var(--text-muted)]">
              Click any node in the graph to inspect entity relationships and source evidence.
            </p>
          ) : (
            <>
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Badge variant="default">{selectedNode.node_type}</Badge>
                  <span className="text-xs text-[var(--text-muted)]">
                    {selectedNode.mention_count} mention(s)
                  </span>
                </div>
                <h2 className="text-base font-bold">{selectedNode.name}</h2>
                {selectedNode.description && (
                  <p className="text-xs text-[var(--text-secondary)]">
                    {selectedNode.description}
                  </p>
                )}
                <div className="flex flex-wrap gap-2 pt-1">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setCenterId(selectedNode.id)}
                  >
                    <Compass className="h-3.5 w-3.5" /> Focus Neighborhood
                  </Button>
                  {selectedNode.properties?.document_id && (
                    <Link href={`/vault?doc=${selectedNode.properties.document_id}`}>
                      <Button size="sm" variant="ghost">
                        Open Doc <ExternalLink className="h-3 w-3" />
                      </Button>
                    </Link>
                  )}
                </div>
              </div>

              <div className="space-y-2 pt-2 border-t border-[var(--border-subtle)]">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Connections ({connectedEdges.length})
                </h3>
                {connectedEdges.map((e) => {
                  const otherId =
                    e.source === selectedNode.id ? e.target : e.source;
                  const other = nodeById[otherId];
                  if (!other) return null;
                  return (
                    <button
                      key={e.id}
                      onClick={() => setSelectedNode(other)}
                      className="w-full text-left echo-surface rounded-lg p-2.5 space-y-1 hover:border-violet-500/40 cursor-pointer"
                    >
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-mono text-violet-400">{e.relation_type}</span>
                        <Badge variant="muted">{other.node_type}</Badge>
                      </div>
                      <div className="text-xs font-semibold">{other.name}</div>
                      {e.evidence_excerpt && (
                        <p className="text-[11px] text-[var(--text-muted)] line-clamp-2">
                          {e.evidence_excerpt}
                        </p>
                      )}
                    </button>
                  );
                })}
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
