from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict

from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.user import User
from app.services.authentication_service import AuthenticationService
from app.services.document_ingestion_service import DocumentIngestionService


DEMO_DOCUMENTS = [
    {
        "title": "[DEMO] Project Atlas — HikariCP & PostgreSQL Connection Pool Postmortem",
        "project": "Project Atlas",
        "team": "Core Data",
        "category": "Postmortem",
        "author": "Maya Lin",
        "source_type": "markdown",
        "document_date": datetime(2026, 5, 14, 15, 30, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """# [DEMO] Project Atlas Connection Pool Postmortem

Date: 2026-05-14
Author: Maya Lin
Team: Core Data

## Incident Overview
Issue: Project Atlas experienced severe PostgreSQL connection pool exhaustion and 504 gateway timeouts during peak catalog traffic. HikariCP threads blocked waiting to acquire database connections while slow paginated reporting queries held connections open for over 18 seconds.

## Root Cause Analysis
1. Direct application connections exceeded PostgreSQL max_connections=200 across 24 microservice replicas.
2. Deep OFFSET pagination queries triggered sequential scans on the orders ledger table.

## Resolution & Reusable Solution
Solution: Resolved by deploying PgBouncer in transaction pooling mode (max_client_conn=1000, default_pool_size=40), reducing idle_in_transaction_session_timeout to 15s, and replacing OFFSET pagination with keyset cursor pagination on (created_at, id).
Outcome: Database p99 query latency dropped from 4,200ms to 38ms and connection saturation dropped to 22%.

## Lesson Learned
Lesson Learned: Never scale stateless API pods without transaction-level connection pooling via PgBouncer and cursor pagination for large PostgreSQL tables.
""",
    },
    {
        "title": "[DEMO] ADR-014: Event Bus Standardization on RabbitMQ",
        "project": "Project Atlas",
        "team": "Core Data",
        "category": "Architecture Decision",
        "author": "David Kim",
        "source_type": "markdown",
        "document_date": datetime(2026, 4, 10, 11, 0, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """# [DEMO] ADR-014: Event Bus Standardization

Author: David Kim
Team: Core Data

## Decision
Decision: Adopted RabbitMQ as the primary event broker for transactional payment webhooks and worker dispatch in Project Atlas.
Rationale: Lower operational overhead for our 4-person Core Data team compared to self-hosted Kafka.
Alternatives Considered: Apache Kafka, Redis Streams, AWS SQS
Outcome: Deployed two RabbitMQ quorum queues handling 1,800 messages/sec cleanly in Q2 2026.
""",
    },
    {
        "title": "[DEMO] Security & Retention Policy v1",
        "project": "Platform Standards",
        "team": "Platform Infra",
        "category": "Policy",
        "author": "Raj Patel",
        "source_type": "markdown",
        "document_date": datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """# [DEMO] Security & Data Retention Policy v1

Author: Raj Patel
Team: Platform Infra

## Retention Requirement
Decision: Audit logs and PII request traces must be retained for 30 days in hot storage before automatic purge.
Synchronous REST calls are mandatory for billing reconciliation endpoints to guarantee immediate consistency.
""",
    },
    {
        "title": "[DEMO] Weekly Engineering Sync Transcript — Redis Cache Stampede",
        "project": "Project Helios",
        "team": "Core Data",
        "category": "Meeting Transcript",
        "author": "Maya Lin",
        "source_type": "transcript",
        "document_date": datetime(2026, 7, 22, 16, 0, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """[DEMO] Weekly Engineering Sync — Project Helios Caching Architecture
Date: 2026-07-22

Maya Lin: Last Tuesday at 09:00 UTC we hit a Redis cache stampede when the global pricing TTL expired simultaneously across 40,000 SKUs.
Raj Patel: Our read replicas spiked to 98% CPU within 12 seconds.
Maya Lin: Solution: Mitigated by implementing single-flight request coalescing in Python and adding 20% randomized TTL jitter plus probabilistic early expiration on Redis keys.
Decision: Approved single-flight locking and jittered Redis TTLs as the standard caching pattern for Project Helios.
Action Item: Maya Lin will publish the shared Redis single-flight decorator to the internal platform SDK.
""",
    },
    {
        "title": "[DEMO] ADR-029: Streaming Pipeline Migration to Managed Kafka",
        "project": "Project Atlas",
        "team": "Core Data",
        "category": "Architecture Decision",
        "author": "David Kim",
        "source_type": "markdown",
        "document_date": datetime(2026, 10, 18, 14, 15, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """# [DEMO] ADR-029: Streaming Pipeline Migration to Kafka

Author: David Kim
Team: Core Data

## Decision
Decision: Supersedes ADR-014 and deprecated RabbitMQ for payment webhooks; switched from RabbitMQ to managed Apache Kafka for Project Atlas event streaming.
Rationale: Compliance now requires 30-day deterministic event replayability and multi-consumer audit fan-out, which RabbitMQ quorum queues could not support cleanly.
Alternatives Considered: Keeping RabbitMQ with custom S3 archival, Apache Pulsar
Outcome: Zero-downtime dual-write migration completed in October 2026 with full event replay verified.
""",
    },
    {
        "title": "[DEMO] Compliance Audit Update — 180-Day Retention & Async Billing",
        "project": "Platform Standards",
        "team": "Security",
        "category": "Policy",
        "author": "Sarah Vance",
        "source_type": "markdown",
        "document_date": datetime(2026, 11, 10, 10, 45, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """# [DEMO] Compliance Audit Update — Q4 2026

Author: Sarah Vance
Team: Security

## Updated Policy Directives
Decision: Supersedes Security & Retention Policy v1; audit logs and PII request traces must be retained for 180 days to satisfy enterprise SOC2 Type II requirements.
Decision: Billing reconciliation must use asynchronous idempotent worker queues; synchronous REST calls are forbidden for batch reconciliation due to cascade timeout risk.
""",
    },
    {
        "title": "[DEMO] Project Orion — Checkout API Latency & Database Timeout Escalation",
        "project": "Project Orion",
        "team": "Payments",
        "category": "Incident Report",
        "author": "Elena Rostova",
        "source_type": "markdown",
        "document_date": datetime(2026, 11, 28, 18, 20, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """# [DEMO] Project Orion — Checkout API Latency & Database Timeout Escalation

Date: 2026-11-28
Author: Elena Rostova
Team: Payments

## Current Unresolved Problem
Issue: Project Orion's Checkout API is suffering 504 gateway timeouts and PostgreSQL connection pool saturation during flash-sale traffic bursts.
Application pods exhaust database connections while slow OFFSET-based order history queries pile up in the connection wait queue, pushing p99 latency above 3,800ms.
Action Item: Payments team needs an immediate architectural fix before the December release freeze.
""",
    },
    {
        "title": "[DEMO] Project Titan — Restricted Zero-Trust Key Rotation Plan",
        "project": "Project Titan",
        "team": "Security",
        "category": "Security",
        "author": "Sarah Vance",
        "source_type": "markdown",
        "document_date": datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc),
        "access_level": "project",
        "allowed_teams": ["Security"],
        "allowed_projects": ["Project Titan"],
        "content": """# [DEMO] Project Titan — Confidential Key Rotation Blueprint

Author: Sarah Vance
Team: Security

## Confidential Specification
Decision: Project Titan HSM root signing keys rotate every 24 hours via Vault Transit auto-unseal.
Only Security team members cleared for Project Titan may inspect hardware enclave identifiers (TITAN-HSM-9942).
""",
    },
    {
        "title": "[DEMO] Cloud Computing — Kubernetes Pod OOMKill & Autoscaling Runbook",
        "project": "Cloud Computing",
        "team": "Cloud Computing",
        "category": "Runbook",
        "author": "induj",
        "source_type": "markdown",
        "document_date": datetime(2026, 6, 12, 10, 0, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """# [DEMO] Cloud Computing — Kubernetes Pod OOMKill & Autoscaling Runbook

Author: induj
Team: Cloud Computing
Project: Cloud Computing

## Historical Cloud Incident
Issue: Multi-region Kubernetes clusters on AWS EKS and GCP GKE suffered cascading OOMKill pod evictions and 503 load-balancer errors during autoscaling bursts.

## Verified Cloud Solution
Solution: Resolved by setting explicit container memory requests equal to limits, tuning Node/JVM max-old-space-size to 75% of cgroup memory, configuring Kubernetes Horizontal Pod Autoscaler (HPA) target utilization at 65%, and adding a 15-second preStop lifecycle hook for zero-downtime connection draining.
Lesson Learned: Always align cloud container cgroup limits with runtime heap flags and configure preStop hooks before enabling spot-instance node pools.
""",
    },
    {
        "title": "[DEMO] Cloud Computing — Production Cluster Pod Evictions & 503 Outage",
        "project": "Cloud Computing",
        "team": "Cloud Computing",
        "category": "Incident Report",
        "author": "Raj Patel",
        "source_type": "markdown",
        "document_date": datetime(2026, 12, 1, 14, 45, tzinfo=timezone.utc),
        "access_level": "public_org",
        "content": """# [DEMO] Cloud Computing — Production Cluster Pod Evictions & 503 Outage

Author: Raj Patel
Team: Cloud Computing
Project: Cloud Computing

## Current Unresolved Problem
Issue: Newly deployed Cloud Computing microservices on EKS are experiencing repeated OOMKill pod evictions, failing health probes, and 503 gateway errors under autoscaling traffic spikes.
Action Item: Escalate to original Cloud Computing contributor induj for guidance on HPA thresholds and container memory limits.
""",
    },
]


def ensure_demo_users(db: Session) -> Dict[str, User]:
    users_spec = [
        {
            "email": "krishna@godmail.1",
            "full_name": "krishna",
            "password": "EchoAdmin2026!",
            "role": "admin",
            "teams": ["Platform Infra", "Core Data", "Payments", "Security", "Cloud Computing"],
            "projects": ["Project Atlas", "Project Orion", "Project Helios", "Platform Standards", "Project Titan", "Cloud Computing"],
        },
        {
            "email": "induj@gmail.com",
            "full_name": "induj",
            "password": "EchoUser2026!",
            "role": "member",
            "teams": ["Cloud Computing", "Platform Infra", "Core Data"],
            "projects": ["Cloud Computing", "Project Atlas", "Project Orion", "Platform Standards"],
        },
        {
            "email": "maya.lin@trivora.io",
            "full_name": "Maya Lin",
            "password": "EchoUser2026!",
            "role": "member",
            "teams": ["Core Data", "Payments"],
            "projects": ["Project Atlas", "Project Helios", "Project Orion", "Platform Standards", "Cloud Computing"],
        },
        {
            "email": "raj.patel@trivora.io",
            "full_name": "Raj Patel",
            "password": "EchoUser2026!",
            "role": "member",
            "teams": ["Platform Infra", "Cloud Computing"],
            "projects": ["Project Orion", "Platform Standards", "Cloud Computing"],
        },
    ]
    # Migrate legacy default demo admin email/name if present in an existing database
    legacy_admin = db.query(User).filter(User.email == "admin@trivora.io").first()
    if legacy_admin and not db.query(User).filter(User.email == "krishna@godmail.1").first():
        legacy_admin.email = "krishna@godmail.1"
        legacy_admin.full_name = "krishna"
        db.commit()
        db.refresh(legacy_admin)

    out: Dict[str, User] = {}
    for spec in users_spec:
        u = db.query(User).filter(User.email == spec["email"]).first()
        if not u:
            u = AuthenticationService.create_user(
                db=db,
                email=spec["email"],
                full_name=spec["full_name"],
                password=spec["password"],
                role=spec["role"],
                teams=spec["teams"],
                projects=spec["projects"],
            )
        out[spec["email"]] = u
    return out


def seed_demo_organization(db: Session) -> dict:
    users = ensure_demo_users(db)
    admin = users["krishna@godmail.1"]

    existing_demo_count = db.query(Document).filter(Document.is_demo == True).count()  # noqa: E712
    if existing_demo_count >= len(DEMO_DOCUMENTS):
        return {"already_seeded": True, "demo_documents": existing_demo_count}

    ingestor = DocumentIngestionService()
    ingested_count = 0
    for spec in DEMO_DOCUMENTS:
        doc, is_dup = ingestor.create_or_version_document(
            db=db,
            user=admin,
            title=spec["title"],
            filename=f"{spec['title'][:45].replace(' ', '_')}.md",
            raw_bytes=spec["content"].encode("utf-8"),
            source_type=spec["source_type"],
            project=spec["project"],
            team=spec["team"],
            category=spec["category"],
            author=spec["author"],
            document_date=spec["document_date"],
            access_level=spec["access_level"],
            allowed_teams=spec.get("allowed_teams", []),
            allowed_projects=spec.get("allowed_projects", []),
            change_note="TRIVORA 2026 Demonstration Dataset",
            is_demo=True,
        )
        if not is_dup or doc.status != "completed":
            ingestor.process_document_sync(doc.id, db=db)
            ingested_count += 1

    return {"already_seeded": False, "ingested_documents": ingested_count}
