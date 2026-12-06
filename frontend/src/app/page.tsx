"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  Bell,
  Bot,
  CheckCircle2,
  FileText,
  GitBranch,
  Layers,
  Mail,
  PhoneCall,
  Sparkles,
  Upload,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type {
  AnalyticsOverview,
  ConflictItem,
  DiscoveryItem,
  DocumentItem,
} from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatDate, pct } from "@/lib/utils";

export default function DashboardPage() {
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [discoveries, setDiscoveries] = useState<DiscoveryItem[]>([]);
  const [conflicts, setConflicts] = useState<ConflictItem[]>([]);
  const [recentDocs, setRecentDocs] = useState<DocumentItem[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [simulating, setSimulating] = useState(false);
  const [simNote, setSimNote] = useState("");

  const runLiveDemoIncident = async () => {
    setSimulating(true);
    setSimNote("");
    try {
      const tag = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      const res = await apiFetch<{ document: DocumentItem; duplicate_detected: boolean }>(
        "/documents/ingest-text",
        {
          method: "POST",
          body: JSON.stringify({
            title: `Cloud Computing — Live Autoscaler OOM Incident (${tag})`,
            content:
              "Issue: Cloud Computing EKS worker pods are hitting OOMKill evictions and 503 gateway errors under burst load during autoscaling. Action Item: Check HPA thresholds and container memory limits.",
            source_type: "direct_text",
            project: "Cloud Computing",
            team: "Cloud Computing",
            category: "Incident Report",
            author: "New Engineer",
          }),
        }
      );
      await load();
      setSimNote(
        res.duplicate_detected
          ? "Incident already indexed — live discovery & contributor alert ready below."
          : `Ingested '${res.document.title}', matched induj's historical Cloud Computing runbook, and dispatched alert to induj@gmail.com.`
      );
    } catch (err: any) {
      setError(err.message || "Demo simulation failed");
    } finally {
      setSimulating(false);
    }
  };

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const [a, d, c, docs, notifs] = await Promise.all([
        apiFetch<AnalyticsOverview>("/analytics/overview"),
        apiFetch<{ items: DiscoveryItem[] }>("/discoveries"),
        apiFetch<{ items: ConflictItem[] }>("/conflicts?status=unresolved"),
        apiFetch<{ items: DocumentItem[] }>("/documents?page_size=6"),
        apiFetch<{ items: any[] }>("/notifications"),
      ]);
      setAnalytics(a);
      setDiscoveries(d.items);
      setConflicts(c.items);
      setRecentDocs(docs.items);
      setNotifications(notifs.items || []);
    } catch (err: any) {
      setError(err.message || "Failed to load organizational memory overview");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const totals = analytics?.totals;

  return (
    <div className="space-y-6">
      {/* Hackathon Storytelling Hero Banner */}
      <Card className="p-6 border-violet-500/35 bg-gradient-to-br from-violet-950/35 via-[var(--bg-surface)] to-sky-950/30 space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default">TRIVORA 2026 • PROJECT ECHO</Badge>
              <Badge variant="blue">Zero-Hallucination Grounded Memory</Badge>
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">
              Stop Solving the Same Problem Twice.
            </h1>
            <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
              Project Echo remembers past decisions, postmortems, and cloud runbooks across teams—proactively
              surfacing forgotten fixes, alerting the original contributor, and escalating unanswered incidents
              via voice call &amp; manager email.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <Button
              size="sm"
              variant="outline"
              onClick={runLiveDemoIncident}
              disabled={simulating}
            >
              <Sparkles className={`h-4 w-4 text-amber-400 ${simulating ? "animate-spin" : ""}`} />
              {simulating ? "Running Live Pipeline..." : "Simulate Live Incident"}
            </Button>
            <Link href="/vault">
              <Button variant="outline" size="sm">
                <Upload className="h-4 w-4" /> Ingest Document
              </Button>
            </Link>
            <Link href="/discoveries">
              <Button variant="secondary" size="sm">
                <Sparkles className="h-4 w-4 text-violet-400" /> View Discoveries
              </Button>
            </Link>
            <Link href="/assistant">
              <Button size="sm">
                <Bot className="h-4 w-4" /> Ask Memory AI
              </Button>
            </Link>
          </div>
        </div>

        {/* 4-Step Visual Architecture Flow */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
          {[
            {
              step: "STEP 1",
              title: "Ingest & Structure",
              desc: "PDF, DOCX, transcripts & runbooks chunked into versioned memory.",
              href: "/vault",
              accent: "border-sky-500/30 hover:border-sky-400/60",
              badge: "Knowledge Vault",
            },
            {
              step: "STEP 2",
              title: "Discover Forgotten Fixes",
              desc: "Links new bugs (Orion / Cloud) to older solutions (Atlas / induj).",
              href: "/discoveries",
              accent: "border-violet-500/40 hover:border-violet-400/70",
              badge: "Signature Engine",
            },
            {
              step: "STEP 3",
              title: "Alert & Escalate",
              desc: "Pings first contributor; no reply triggers Call + Manager Email.",
              href: "/notifications",
              accent: "border-amber-500/30 hover:border-amber-400/60",
              badge: "Auto-Escalation",
            },
            {
              step: "STEP 4",
              title: "Cite, Graph & Decide",
              desc: "Verified citations, contradiction alerts & full decision timeline.",
              href: "/assistant",
              accent: "border-emerald-500/30 hover:border-emerald-400/60",
              badge: "Zero Hallucination",
            },
          ].map((flow) => (
            <Link
              key={flow.step}
              href={flow.href}
              className={`echo-surface rounded-xl p-3.5 border transition-all block group ${flow.accent}`}
            >
              <div className="flex items-center justify-between text-[10px] font-mono mb-1.5">
                <span className="text-violet-400 font-bold">{flow.step}</span>
                <span className="px-1.5 py-0.5 rounded bg-slate-500/15 text-[var(--text-muted)]">
                  {flow.badge}
                </span>
              </div>
              <div className="text-sm font-semibold flex items-center justify-between">
                <span>{flow.title}</span>
                <ArrowRight className="h-3.5 w-3.5 opacity-50 group-hover:translate-x-0.5 transition-transform" />
              </div>
              <p className="text-[11px] text-[var(--text-muted)] mt-1 leading-relaxed">
                {flow.desc}
              </p>
            </Link>
          ))}
        </div>
      </Card>

      {simNote && (
        <Card className="p-3.5 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-300 flex flex-wrap items-center justify-between gap-2">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {simNote}
          </span>
          <div className="flex items-center gap-3">
            <Link href="/discoveries" className="underline text-violet-300">
              See Forgotten Match →
            </Link>
            <Link href="/notifications" className="underline text-amber-300">
              Reply or Escalate (Call + Mail) →
            </Link>
          </div>
        </Card>
      )}

      {error && (
        <Card className="border-rose-500/40 bg-rose-500/10 text-rose-400 text-sm">
          {error}
        </Card>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3.5">
        {[
          { label: "Documents", val: totals?.documents ?? "—", icon: FileText, color: "text-sky-400" },
          { label: "Knowledge Units", val: totals?.knowledge_units ?? "—", icon: Layers, color: "text-violet-400" },
          { label: "Decisions", val: totals?.decisions_extracted ?? "—", icon: GitBranch, color: "text-emerald-400" },
          { label: "Projects", val: totals?.projects_represented ?? "—", icon: Layers, color: "text-blue-400" },
          { label: "Discoveries", val: totals?.discoveries_generated ?? "—", icon: Sparkles, color: "text-amber-400" },
          { label: "Open Conflicts", val: totals?.unresolved_conflicts ?? "—", icon: AlertTriangle, color: "text-rose-400" },
        ].map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Card key={kpi.label} className="p-4 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
                <span>{kpi.label}</span>
                <Icon className={`h-4 w-4 ${kpi.color}`} />
              </div>
              <div className="text-2xl font-bold tracking-tight">
                {loading ? "…" : kpi.val}
              </div>
            </Card>
          );
        })}
      </div>

      {/* Live Project Alerts & Escalation Loop */}
      {notifications.length > 0 && (
        <Card className="p-5 space-y-3 border-amber-500/30">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bell className="h-5 w-5 text-amber-400" />
              <h2 className="text-base font-semibold">
                Live Contributor Alerts &amp; Auto-Escalations
              </h2>
            </div>
            <Link
              href="/notifications"
              className="text-xs font-medium text-amber-400 hover:underline flex items-center gap-1"
            >
              Open Escalation Console ({notifications.length}) <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {notifications.slice(0, 2).map((n) => (
              <Link
                key={n.id}
                href="/notifications"
                className="echo-surface rounded-lg p-3.5 space-y-2 hover:border-amber-500/50 transition-colors block"
              >
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="blue">{n.project}</Badge>
                  <Badge
                    variant={
                      n.status === "replied"
                        ? "success"
                        : n.status === "escalated"
                        ? "danger"
                        : "warning"
                    }
                  >
                    {n.status.replace("_", " ")}
                  </Badge>
                </div>
                <div className="text-xs font-semibold line-clamp-1">{n.problem_title}</div>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--text-muted)]">
                  <span>Raised by <strong>{n.raised_by_name}</strong></span>
                  <span>→</span>
                  <span>Alerted <strong>{n.recipient_name}</strong></span>
                  {n.call_triggered ? (
                    <span className="text-rose-400 flex items-center gap-1">
                      <PhoneCall className="h-3 w-3" /> Call + <Mail className="h-3 w-3" /> {n.manager_email}
                    </span>
                  ) : n.status === "replied" ? (
                    <span className="text-emerald-400 flex items-center gap-1">
                      <CheckCircle2 className="h-3 w-3" /> Replied
                    </span>
                  ) : (
                    <span className="text-amber-400">If no reply → Call + Mail {n.manager_email}</span>
                  )}
                </div>
              </Link>
            ))}
          </div>
        </Card>
      )}

      {/* Signature Feature + Conflicts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2 space-y-4 border-violet-500/30">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-violet-400" />
              <h2 className="text-base font-semibold">
                Proactive Forgotten Knowledge Discoveries
              </h2>
            </div>
            <Link
              href="/discoveries"
              className="text-xs font-medium text-violet-400 hover:underline flex items-center gap-1"
            >
              View all ({discoveries.length}) <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {loading ? (
            <p className="text-sm text-[var(--text-muted)]">Scanning memory connections...</p>
          ) : discoveries.length === 0 ? (
            <p className="text-sm text-[var(--text-muted)]">
              No cross-project discoveries yet. Upload documents from multiple projects to trigger discovery.
            </p>
          ) : (
            <div className="space-y-3">
              {discoveries.slice(0, 3).map((d) => (
                <div
                  key={d.id}
                  className="echo-surface rounded-lg p-4 space-y-2 hover:border-violet-500/40 transition-colors"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge variant="default">
                        {d.discovery_type.replace("_", " ")}
                      </Badge>
                      <Badge variant="blue">{d.project}</Badge>
                      {d.is_demo && <Badge variant="muted">DEMO</Badge>}
                    </div>
                    <span className="text-xs font-mono font-semibold text-emerald-400">
                      {pct(d.relevance_score)} relevance
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold">{d.title}</h3>
                  <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                    {d.explanation}
                  </p>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex flex-wrap gap-1.5">
                      {d.shared_entities.slice(0, 4).map((e) => (
                        <span
                          key={e}
                          className="text-[11px] px-2 py-0.5 rounded bg-violet-500/10 text-violet-300"
                        >
                          {e}
                        </span>
                      ))}
                    </div>
                    <Link
                      href="/discoveries"
                      className="text-xs text-sky-400 hover:underline"
                    >
                      Inspect Citations →
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Unresolved Conflicts */}
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-amber-400" />
              <h2 className="text-base font-semibold">Unresolved Conflicts</h2>
            </div>
            <Link
              href="/conflicts"
              className="text-xs font-medium text-sky-400 hover:underline"
            >
              Manage
            </Link>
          </div>

          {loading ? (
            <p className="text-sm text-[var(--text-muted)]">Checking records...</p>
          ) : conflicts.length === 0 ? (
            <div className="echo-surface rounded-lg p-4 text-xs text-emerald-400">
              All detected knowledge conflicts have been resolved.
            </div>
          ) : (
            <div className="space-y-3">
              {conflicts.slice(0, 4).map((c) => (
                <div key={c.id} className="echo-surface rounded-lg p-3.5 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <Badge
                      variant={
                        c.severity === "high"
                          ? "danger"
                          : c.severity === "medium"
                          ? "warning"
                          : "muted"
                      }
                    >
                      {c.severity} • {c.conflict_type.replace("_", " ")}
                    </Badge>
                    <span className="text-[11px] font-mono text-[var(--text-muted)]">
                      {pct(c.confidence)}
                    </span>
                  </div>
                  <div className="text-xs font-semibold line-clamp-2">{c.title}</div>
                  <p className="text-[11px] text-[var(--text-muted)] line-clamp-2">
                    {c.description}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Recent Activity */}
      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold">Recent Knowledge Ingestions</h2>
          <Link href="/vault" className="text-xs text-sky-400 hover:underline">
            Open Knowledge Vault →
          </Link>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
          {recentDocs.map((doc) => (
            <Link
              key={doc.id}
              href={`/vault?doc=${doc.id}`}
              className="echo-surface rounded-lg p-3.5 space-y-2 hover:border-sky-500/40 transition-colors block"
            >
              <div className="flex items-center justify-between gap-2">
                <Badge variant="blue">{doc.project}</Badge>
                <div className="flex items-center gap-1.5">
                  {doc.is_demo && <Badge variant="muted">DEMO</Badge>}
                  <Badge variant={doc.status === "completed" ? "success" : "warning"}>
                    v{doc.current_version}
                  </Badge>
                </div>
              </div>
              <div className="text-sm font-medium line-clamp-1">{doc.title}</div>
              <p className="text-xs text-[var(--text-muted)] line-clamp-2">
                {doc.summary || "Indexed organizational artifact"}
              </p>
              <div className="text-[11px] text-[var(--text-muted)] flex items-center justify-between pt-1">
                <span>{doc.team} • {doc.author}</span>
                <span>{formatDate(doc.document_date)}</span>
              </div>
            </Link>
          ))}
        </div>
      </Card>
    </div>
  );
}
