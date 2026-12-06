"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bell,
  CheckCircle2,
  ExternalLink,
  Mail,
  PhoneCall,
  Send,
  Siren,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, Select, Textarea } from "@/components/ui/card";
import { formatDate } from "@/lib/utils";

interface DispatchLog {
  id: string;
  channel: string;
  target: string;
  subject: string;
  body: string;
  delivery_status: string;
  provider: string;
  created_at: string;
}

interface NotificationItem {
  id: string;
  project: string;
  trigger_document_id: string;
  historical_document_id?: string | null;
  problem_title: string;
  problem_summary: string;
  raised_by_name: string;
  raised_by_email: string;
  recipient_name: string;
  recipient_email: string;
  manager_email: string;
  status: "pending_reply" | "replied" | "escalated" | "resolved";
  reply_message?: string | null;
  replied_at?: string | null;
  sla_deadline_at: string;
  call_triggered: boolean;
  call_status: string;
  call_triggered_at?: string | null;
  manager_notified: boolean;
  manager_email_status: string;
  manager_notified_at?: string | null;
  is_demo: boolean;
  created_at: string;
  dispatch_logs: DispatchLog[];
}

export default function NotificationsPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [replies, setReplies] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const p = new URLSearchParams();
      if (statusFilter) p.set("status", statusFilter);
      const res = await apiFetch<{ items: NotificationItem[] }>(
        `/notifications?${p.toString()}`
      );
      setItems(res.items);
    } catch (err: any) {
      setError(err.message || "Failed to load notifications");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  const handleReply = async (id: string) => {
    const msg = (replies[id] || "").trim();
    if (!msg) return;
    setError("");
    try {
      await apiFetch(`/notifications/${id}/reply`, {
        method: "POST",
        body: JSON.stringify({ reply_message: msg }),
      });
      setReplies((prev) => ({ ...prev, [id]: "" }));
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleEscalateNow = async (id: string) => {
    setError("");
    try {
      await apiFetch(`/notifications/${id}/escalate`, { method: "POST" });
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Bell className="h-6 w-6 text-violet-400" /> Project Notifications &amp; Escalations
          </h1>
          <p className="text-sm text-[var(--text-muted)]">
            Alerts the original project contributor when someone new faces a problem; escalates unanswered alerts via voice call and manager email.
          </p>
        </div>
        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="pending_reply">Pending Reply</option>
          <option value="replied">Replied</option>
          <option value="escalated">Escalated (Call + Manager Mail)</option>
        </Select>
      </div>

      {error && (
        <Card className="p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-300">
          {error}
        </Card>
      )}

      {loading ? (
        <Card className="p-6 text-sm text-[var(--text-muted)]">
          Loading project escalation alerts...
        </Card>
      ) : items.length === 0 ? (
        <Card className="p-6 text-sm text-[var(--text-muted)]">
          No project problem notifications matching this filter.
        </Card>
      ) : (
        <div className="space-y-4">
          {items.map((n) => {
            const canReply =
              n.status === "pending_reply" &&
              (user?.role === "admin" || user?.email === n.recipient_email);
            return (
              <Card key={n.id} className="p-5 space-y-4 border-violet-500/25">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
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
                    {n.call_triggered && (
                      <Badge variant="danger">
                        <PhoneCall className="h-3 w-3" /> Call Triggered
                      </Badge>
                    )}
                    {n.manager_notified && (
                      <Badge variant="warning">
                        <Mail className="h-3 w-3" /> Manager Emailed
                      </Badge>
                    )}
                    {n.is_demo && <Badge variant="muted">DEMO</Badge>}
                  </div>
                  <span className="text-xs text-[var(--text-muted)]">
                    Created {formatDate(n.created_at)}
                  </span>
                </div>

                <div className="space-y-1">
                  <h2 className="text-base font-bold">{n.problem_title}</h2>
                  <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                    {n.problem_summary}
                  </p>
                </div>

                {/* Visual 3-Step Escalation Stepper */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px]">
                  <div className="rounded-lg p-2.5 bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-between">
                    <span className="font-semibold text-emerald-300">1. Problem Raised</span>
                    <Badge variant="success">Done</Badge>
                  </div>
                  <div
                    className={`rounded-lg p-2.5 border flex items-center justify-between ${
                      n.status === "replied"
                        ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                        : n.status === "escalated"
                        ? "bg-rose-500/10 border-rose-500/30 text-rose-300"
                        : "bg-amber-500/10 border-amber-500/30 text-amber-300"
                    }`}
                  >
                    <span className="font-semibold">2. Contributor Notified ({n.recipient_name})</span>
                    <Badge variant={n.status === "replied" ? "success" : n.status === "escalated" ? "danger" : "warning"}>
                      {n.status === "replied" ? "Replied" : n.status === "escalated" ? "No Reply" : "Awaiting"}
                    </Badge>
                  </div>
                  <div
                    className={`rounded-lg p-2.5 border flex items-center justify-between ${
                      n.call_triggered
                        ? "bg-rose-500/15 border-rose-500/40 text-rose-300"
                        : "echo-surface text-[var(--text-muted)]"
                    }`}
                  >
                    <span className="font-semibold">3. Voice Call + Manager Mail</span>
                    <Badge variant={n.call_triggered ? "danger" : "muted"}>
                      {n.call_triggered ? "Triggered" : "Standby"}
                    </Badge>
                  </div>
                </div>

                {/* Chain Summary */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                  <div className="echo-surface rounded-lg p-3 space-y-1">
                    <div className="text-[11px] text-[var(--text-muted)]">New Engineer Facing Problem</div>
                    <div className="font-semibold">{n.raised_by_name}</div>
                    <Link
                      href={`/vault?doc=${n.trigger_document_id}`}
                      className="text-[11px] text-sky-400 hover:underline inline-flex items-center gap-1"
                    >
                      View Incident Doc <ExternalLink className="h-3 w-3" />
                    </Link>
                  </div>
                  <div className="echo-surface rounded-lg p-3 space-y-1">
                    <div className="text-[11px] text-[var(--text-muted)]">First Contributor Notified</div>
                    <div className="font-semibold">{n.recipient_name}</div>
                    <div className="text-[11px] text-[var(--text-muted)]">{n.recipient_email}</div>
                  </div>
                  <div className="echo-surface rounded-lg p-3 space-y-1">
                    <div className="text-[11px] text-[var(--text-muted)]">Escalation Manager Email</div>
                    <div className="font-semibold">{n.manager_email}</div>
                    <div className="text-[11px] text-[var(--text-muted)]">
                      SLA Deadline: {new Date(n.sla_deadline_at).toLocaleTimeString()}
                    </div>
                  </div>
                </div>

                {n.reply_message && (
                  <div className="p-3.5 rounded-lg bg-emerald-500/10 border border-emerald-500/25 space-y-1">
                    <div className="text-xs font-semibold text-emerald-400 flex items-center gap-1.5">
                      <CheckCircle2 className="h-4 w-4" /> Reply from {n.recipient_name}
                    </div>
                    <p className="text-xs text-[var(--text-primary)]">{n.reply_message}</p>
                  </div>
                )}

                {n.status === "pending_reply" && (
                  <div className="space-y-2.5 pt-1">
                    {canReply && (
                      <div className="space-y-2">
                        <Textarea
                          rows={2}
                          placeholder={`Reply as ${user?.full_name} with guidance or the historical fix...`}
                          value={replies[n.id] || ""}
                          onChange={(e) =>
                            setReplies((prev) => ({ ...prev, [n.id]: e.target.value }))
                          }
                        />
                        <div className="flex flex-wrap gap-2">
                          <Button size="sm" onClick={() => handleReply(n.id)}>
                            <Send className="h-3.5 w-3.5" /> Send Reply
                          </Button>
                          <Button
                            size="sm"
                            variant="destructive"
                            onClick={() => handleEscalateNow(n.id)}
                          >
                            <Siren className="h-3.5 w-3.5" /> Escalate Now (No Reply → Call + Email Manager)
                          </Button>
                        </div>
                      </div>
                    )}
                    {!canReply && (
                      <div className="flex items-center justify-between gap-2 echo-surface rounded-lg p-3 text-xs">
                        <span className="text-[var(--text-muted)]">
                          Awaiting reply from <strong>{n.recipient_name}</strong> ({n.recipient_email}).
                        </span>
                        <Button
                          size="sm"
                          variant="destructive"
                          onClick={() => handleEscalateNow(n.id)}
                        >
                          <Siren className="h-3.5 w-3.5" /> Escalate Now (Call + Email Manager)
                        </Button>
                      </div>
                    )}
                  </div>
                )}

                {/* Dispatch Audit Logs */}
                {n.dispatch_logs.length > 0 && (
                  <details className="echo-surface rounded-lg p-3">
                    <summary className="text-xs font-medium cursor-pointer text-[var(--text-secondary)]">
                      Dispatch Audit Log ({n.dispatch_logs.length} events — in-app, voice call, manager email)
                    </summary>
                    <div className="mt-2.5 space-y-2">
                      {n.dispatch_logs.map((l) => (
                        <div key={l.id} className="text-[11px] p-2 rounded bg-black/20 space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="font-mono font-semibold text-violet-300">
                              [{l.channel}] → {l.target}
                            </span>
                            <Badge variant="muted">{l.delivery_status} ({l.provider})</Badge>
                          </div>
                          <div className="font-medium">{l.subject}</div>
                          <p className="text-[var(--text-muted)] whitespace-pre-wrap">{l.body}</p>
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
