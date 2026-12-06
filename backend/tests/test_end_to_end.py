from __future__ import annotations

import io
from docx import Document as DocxDoc

from tests.conftest import auth_headers


def test_health_and_demo_seed(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["database_connected"] is True
    assert body["status"] == "healthy"


def test_rbac_cross_project_isolation(client):
    admin_hdrs = auth_headers(client, "krishna@godmail.1", "EchoAdmin2026!")
    member_hdrs = auth_headers(client, "raj.patel@trivora.io", "EchoUser2026!")

    # Admin can see restricted Project Titan document
    admin_docs = client.get("/api/v1/documents", headers=admin_hdrs).json()["items"]
    titan_docs = [d for d in admin_docs if d["project"] == "Project Titan"]
    assert len(titan_docs) == 1
    titan_id = titan_docs[0]["id"]

    # Member Raj Patel (Platform Infra / Project Orion) CANNOT see Project Titan in list, detail, or RAG
    member_docs = client.get("/api/v1/documents", headers=member_hdrs).json()["items"]
    assert all(d["project"] != "Project Titan" for d in member_docs)

    detail_res = client.get(f"/api/v1/documents/{titan_id}", headers=member_hdrs)
    assert detail_res.status_code == 403

    ask_res = client.post(
        "/api/v1/search/ask",
        headers=member_hdrs,
        json={"query": "What is the TITAN-HSM-9942 enclave identifier in Project Titan?"},
    ).json()
    assert all(c["project"] != "Project Titan" for c in ask_res["citations"])
    assert "TITAN-HSM-9942" not in ask_res["answer"]


def test_multi_format_upload_versioning_and_deduplication(client):
    hdrs = auth_headers(client, "krishna@godmail.1", "EchoAdmin2026!")

    # 1. Upload DOCX + CSV + TXT
    buf = io.BytesIO()
    d = DocxDoc()
    d.add_heading("Search Indexing Architecture", level=1)
    d.add_paragraph("Decision: Adopted hybrid pgvector and BM25 ranking for Project Nova search.")
    d.save(buf)
    buf.seek(0)

    csv_bytes = b"service,owner,latency_p99\nsearch-api,Maya Lin,42ms\ncheckout-api,Elena Rostova,190ms\n"

    up_res = client.post(
        "/api/v1/documents/upload",
        headers=hdrs,
        data={"project": "Project Nova", "team": "Search", "category": "Architecture"},
        files=[
            ("files", ("nova_arch.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("latency_metrics.csv", csv_bytes, "text/csv")),
        ],
    )
    assert up_res.status_code == 200, up_res.text
    uploaded = up_res.json()["uploaded"]
    assert len(uploaded) == 2
    assert all(u["document"]["status"] == "completed" for u in uploaded)
    doc_id = uploaded[0]["document"]["id"]

    # 2. Exact duplicate detection via ingest-text
    ingest1 = client.post(
        "/api/v1/documents/ingest-text",
        headers=hdrs,
        json={
            "title": "Project Nova Cache Spec",
            "content": "Decision: Project Nova uses Redis TTL of 60 seconds for search autocomplete responses.",
            "project": "Project Nova",
            "team": "Search",
        },
    ).json()
    assert ingest1["duplicate_detected"] is False
    spec_id = ingest1["document"]["id"]

    ingest_dup = client.post(
        "/api/v1/documents/ingest-text",
        headers=hdrs,
        json={
            "title": "Project Nova Cache Spec",
            "content": "Decision: Project Nova uses Redis TTL of 60 seconds for search autocomplete responses.",
            "project": "Project Nova",
            "team": "Search",
        },
    ).json()
    assert ingest_dup["duplicate_detected"] is True
    assert ingest_dup["document"]["id"] == spec_id

    # 3. Document versioning preserves history
    ingest_v2 = client.post(
        "/api/v1/documents/ingest-text",
        headers=hdrs,
        json={
            "title": "Project Nova Cache Spec",
            "content": "Decision: Project Nova updated Redis TTL to 120 seconds with stale-while-revalidate enabled.",
            "project": "Project Nova",
            "team": "Search",
            "change_note": "Increased TTL to 120s",
        },
    ).json()
    assert ingest_v2["duplicate_detected"] is False
    assert ingest_v2["document"]["current_version"] == 2

    detail = client.get(f"/api/v1/documents/{spec_id}", headers=hdrs).json()
    assert len(detail["versions"]) == 2
    assert detail["versions"][0]["version_number"] == 2
    assert detail["versions"][1]["version_number"] == 1
    assert doc_id is not None


def test_forgotten_knowledge_discovery_across_unrelated_projects(client):
    hdrs = auth_headers(client, "krishna@godmail.1", "EchoAdmin2026!")

    res = client.get("/api/v1/discoveries", headers=hdrs)
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) >= 1

    # Verify signature scenario: Project Orion checkout DB saturation discovers Project Atlas PgBouncer postmortem
    orion_to_atlas = [
        d for d in items
        if d["project"] == "Project Orion"
        and any(c.get("project") == "Project Atlas" for c in d.get("citations", []))
    ]
    assert len(orion_to_atlas) >= 1
    top = orion_to_atlas[0]
    assert top["relevance_score"] >= 0.44
    assert len(top["explanation"]) > 20
    assert len(top["citations"]) == 2

    # Acknowledge discovery
    patch = client.patch(
        f"/api/v1/discoveries/{top['id']}",
        headers=hdrs,
        json={"status": "acknowledged"},
    )
    assert patch.status_code == 200
    assert patch.json()["status"] == "acknowledged"


def test_rag_citations_followup_and_anti_hallucination(client):
    hdrs = auth_headers(client, "maya.lin@trivora.io", "EchoUser2026!")

    # Cross-document grounded query
    ans1 = client.post(
        "/api/v1/search/ask",
        headers=hdrs,
        json={"query": "How did Project Atlas solve PostgreSQL connection pool exhaustion and 504 timeouts?"},
    ).json()
    assert ans1["insufficient_evidence"] is False
    assert len(ans1["citations"]) >= 1
    assert any("PgBouncer" in c["quote"] or "PgBouncer" in ans1["answer"] for c in ans1["citations"]) or "PgBouncer" in ans1["answer"]

    # Contextual follow-up in the same session
    ans2 = client.post(
        "/api/v1/search/ask",
        headers=hdrs,
        json={"query": "Why did they make that change?", "session_id": ans1["session_id"]},
    ).json()
    assert ans2["session_id"] == ans1["session_id"]
    assert ans2["insufficient_evidence"] is False

    # Unsupported query must NOT hallucinate
    unsupported = client.post(
        "/api/v1/search/ask",
        headers=hdrs,
        json={"query": "What is our quantum teleportation Mars rover fuel ratio in 2045?"},
    ).json()
    assert unsupported["insufficient_evidence"] is True
    assert unsupported["citations"] == []
    assert "insufficient evidence" in unsupported["answer"].lower()


def test_conflicts_decisions_graph_and_analytics(client):
    hdrs = auth_headers(client, "krishna@godmail.1", "EchoAdmin2026!")

    # Conflicts detected between Policy v1 (30 days / sync) and Audit Update (180 days / async) and ADR-014 vs ADR-029
    conflicts = client.get("/api/v1/conflicts", headers=hdrs).json()["items"]
    assert len(conflicts) >= 1
    first_conflict = conflicts[0]
    assert first_conflict["statement_a"]
    assert first_conflict["statement_b"]

    res_patch = client.patch(
        f"/api/v1/conflicts/{first_conflict['id']}",
        headers=hdrs,
        json={"status": "resolved", "resolution_note": "Confirmed 180-day policy supersedes v1."},
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["status"] == "resolved"

    # Decision intelligence & supersession
    decisions = client.get("/api/v1/decisions", headers=hdrs).json()["items"]
    assert len(decisions) >= 2
    superseded = [d for d in decisions if d["status"] == "superseded"]
    assert len(superseded) >= 1

    # Knowledge graph nodes and edges
    graph = client.get("/api/v1/graph", headers=hdrs).json()
    assert len(graph["nodes"]) >= 10
    assert len(graph["edges"]) >= 10

    # Real database analytics
    analytics = client.get("/api/v1/analytics/overview", headers=hdrs).json()
    assert analytics["totals"]["documents"] >= 8
    assert analytics["totals"]["knowledge_units"] >= 8
    assert analytics["totals"]["decisions_extracted"] >= 2
    assert analytics["totals"]["projects_represented"] >= 4


def test_sse_streaming_and_memory_extension(client):
    hdrs = auth_headers(client, "krishna@godmail.1", "EchoAdmin2026!")

    # Verify SSE streaming endpoint emits meta, token, and done events
    with client.stream(
        "POST",
        "/api/v1/search/ask/stream",
        headers=hdrs,
        json={"query": "How did Project Helios solve Redis cache stampede?"},
    ) as stream_res:
        assert stream_res.status_code == 200
        body = "".join(stream_res.iter_text())
        assert "event: meta" in body
        assert "event: token" in body
        assert "event: done" in body

    # Verify organizational memory endpoint returns persisted items
    mem_res = client.get("/api/v1/memory?project=Project+Atlas", headers=hdrs)
    assert mem_res.status_code == 200
    assert mem_res.json()["total"] >= 2


def _build_minimal_pdf(text: str) -> bytes:
    """Create a minimal valid single-page PDF containing readable text for pypdf."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets = []
    body = bytearray()
    for obj in objs:
        offsets.append(len(header) + len(body))
        body.extend(obj)
    xref_pos = len(header) + len(body)
    xref = [f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1")]
    for off in offsets:
        xref.append(f"{off:010d} 00000 n \n".encode("latin-1"))
    trailer = f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    return header + bytes(body) + b"".join(xref) + trailer


def test_pdf_ingestion_runtime_settings_and_retry(client):
    hdrs = auth_headers(client, "krishna@godmail.1", "EchoAdmin2026!")

    # 1. Real PDF upload & extraction
    pdf_bytes = _build_minimal_pdf("Decision: Project Zephyr adopted gRPC with mTLS for internal telemetry.")
    up = client.post(
        "/api/v1/documents/upload",
        headers=hdrs,
        data={"project": "Project Zephyr", "team": "Observability", "category": "Architecture"},
        files=[("files", ("zephyr_grpc.pdf", pdf_bytes, "application/pdf"))],
    )
    assert up.status_code == 200, up.text
    doc = up.json()["uploaded"][0]["document"]
    assert doc["status"] == "completed"
    assert doc["source_type"] == "pdf"

    # 2. Retry endpoint is idempotent on completed docs
    retry = client.post(f"/api/v1/documents/{doc['id']}/retry", headers=hdrs)
    assert retry.status_code == 200
    assert retry.json()["document"]["status"] == "completed"

    # 3. Runtime settings update governs retrieval_top_k & quality_mode
    put_res = client.put(
        "/api/v1/settings",
        headers=hdrs,
        json={"quality_mode": "economy", "retrieval_top_k": 2, "context_max_tokens": 1200},
    )
    assert put_res.status_code == 200
    assert put_res.json()["retrieval_top_k"] == 2
    assert put_res.json()["quality_mode"] == "economy"

    q_res = client.post(
        "/api/v1/search/query",
        headers=hdrs,
        json={"query": "PostgreSQL connection pool PgBouncer"},
    )
    assert q_res.status_code == 200
    assert len(q_res.json()["results"]) <= 2

    # Restore balanced defaults
    client.put(
        "/api/v1/settings",
        headers=hdrs,
        json={"quality_mode": "balanced", "retrieval_top_k": 8, "context_max_tokens": 2800},
    )


def test_induj_cloud_computing_notification_and_escalation(client):
    # 1. Verify induj member login and seeded Cloud Computing alert
    induj_hdrs = auth_headers(client, "induj@gmail.com", "EchoUser2026!")
    notif_res = client.get("/api/v1/notifications", headers=induj_hdrs)
    assert notif_res.status_code == 200
    items = notif_res.json()["items"]
    cloud_alerts = [n for n in items if n["project"] == "Cloud Computing" and n["recipient_email"] == "induj@gmail.com"]
    assert len(cloud_alerts) >= 1
    alert = cloud_alerts[0]
    assert alert["raised_by_name"] == "Raj Patel"
    assert alert["manager_email"] == "krishna@godmail.1"

    # 2. Verify unanswered escalation triggers voice call + manager email
    esc = client.post(f"/api/v1/notifications/{alert['id']}/escalate", headers=induj_hdrs)
    assert esc.status_code == 200
    esc_notif = esc.json()["notification"]
    assert esc_notif["status"] == "escalated"
    assert esc_notif["call_triggered"] is True
    assert esc_notif["manager_notified"] is True
    channels = {l["channel"] for l in esc_notif["dispatch_logs"]}
    assert {"in_app", "email", "voice_call", "manager_email"}.issubset(channels)

    # 3. Verify reply workflow on a newly raised project problem
    maya_hdrs = auth_headers(client, "maya.lin@trivora.io", "EchoUser2026!")
    ing = client.post(
        "/api/v1/documents/ingest-text",
        headers=maya_hdrs,
        json={
            "title": "Cloud Computing — Ingress TLS Timeout Spike",
            "content": "Issue: Cloud Computing ingress controllers hit TLS handshake timeouts and 504 errors during region failover.",
            "project": "Cloud Computing",
            "team": "Cloud Computing",
            "category": "Incident Report",
            "author": "Maya Lin",
        },
    )
    assert ing.status_code == 200

    # Original contributor (induj) receives notification and replies
    induj_alerts = client.get("/api/v1/notifications?status=pending_reply", headers=induj_hdrs).json()["items"]
    new_alert = next(a for a in induj_alerts if "TLS handshake" in a["problem_title"])
    rep = client.post(
        f"/api/v1/notifications/{new_alert['id']}/reply",
        headers=induj_hdrs,
        json={"reply_message": "Increase ingress keepalive timeout to 65s and enable TLS session tickets."},
    )
    assert rep.status_code == 200
    assert rep.json()["status"] == "replied"


def test_realtime_webhook_ssrf_guard_and_groundedness(client):
    hdrs = auth_headers(client, "krishna@godmail.1", "EchoAdmin2026!")

    # 1. Real-time webhook ingestion
    wh = client.post(
        "/api/v1/documents/webhook",
        headers=hdrs,
        json={
            "source": "slack",
            "sender": "Maya Lin",
            "channel": "cloud-ops",
            "subject": "EKS Spot Node Drain Timeout",
            "body": "Decision: Set Kubernetes podTerminationGracePeriodSeconds to 45s on Cloud Computing worker pools.",
            "project": "Cloud Computing",
            "team": "Cloud Computing",
        },
    )
    assert wh.status_code == 200
    assert wh.json()["document"]["status"] == "completed"

    # 2. SSRF guard on sync-url blocks localhost/internal IPs
    ssrf = client.post(
        "/api/v1/documents/sync-url",
        headers=hdrs,
        json={"url": "http://127.0.0.1:8000/api/v1/health"},
    )
    assert ssrf.status_code == 400

    # 3. Groundedness evaluation score returned on RAG answer
    ask = client.post(
        "/api/v1/search/ask",
        headers=hdrs,
        json={"query": "What podTerminationGracePeriodSeconds was set for Cloud Computing worker pools?"},
    ).json()
    assert ask["groundedness_score"] >= 0.5
    assert ask["latency_ms"] >= 0




