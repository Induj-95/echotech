from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.graph import GraphEdge, GraphNode
from app.models.knowledge import MemoryItem


def canonicalize(node_type: str, name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"{node_type}:{slug[:240]}"


class KnowledgeGraphService:
    """Entity resolution, relationship extraction, and multi-hop graph exploration."""

    @staticmethod
    def get_or_create_node(
        db: Session,
        node_type: str,
        name: str,
        project: Optional[str] = None,
        team: Optional[str] = None,
        description: str = "",
        properties: Optional[Dict[str, Any]] = None,
    ) -> GraphNode:
        clean_name = name.strip()
        key = canonicalize(node_type, clean_name)
        node = db.query(GraphNode).filter(GraphNode.canonical_key == key).first()
        if node:
            node.mention_count += 1
            if description and not node.description:
                node.description = description
            return node
        node = GraphNode(
            node_type=node_type,
            name=clean_name,
            canonical_key=key,
            description=description,
            properties=properties or {},
            project=project,
            team=team,
            mention_count=1,
        )
        db.add(node)
        db.flush()
        return node

    @staticmethod
    def link_nodes(
        db: Session,
        source: GraphNode,
        target: GraphNode,
        relation_type: str,
        evidence_document_id: Optional[str] = None,
        evidence_excerpt: str = "",
    ) -> GraphEdge:
        if source.id == target.id:
            # Avoid self-loops
            existing_self = db.query(GraphEdge).filter(
                GraphEdge.source_node_id == source.id,
                GraphEdge.target_node_id == target.id,
                GraphEdge.relation_type == relation_type,
            ).first()
            if existing_self:
                return existing_self

        existing = (
            db.query(GraphEdge)
            .filter(
                GraphEdge.source_node_id == source.id,
                GraphEdge.target_node_id == target.id,
                GraphEdge.relation_type == relation_type,
            )
            .first()
        )
        if existing:
            existing.weight += 1.0
            if evidence_excerpt and not existing.evidence_excerpt:
                existing.evidence_excerpt = evidence_excerpt[:300]
            return existing

        edge = GraphEdge(
            source_node_id=source.id,
            target_node_id=target.id,
            relation_type=relation_type,
            weight=1.0,
            evidence_document_id=evidence_document_id,
            evidence_excerpt=evidence_excerpt[:300],
        )
        db.add(edge)
        db.flush()
        return edge

    def build_graph_for_document(
        self,
        db: Session,
        doc: Document,
        entities: List[Dict[str, Any]],
        memories: List[MemoryItem],
    ) -> None:
        doc_node = self.get_or_create_node(
            db,
            "document",
            doc.title,
            project=doc.project,
            team=doc.team,
            description=doc.summary,
            properties={"document_id": doc.id, "source_type": doc.source_type},
        )
        proj_node = self.get_or_create_node(db, "project", doc.project, project=doc.project, team=doc.team)
        team_node = self.get_or_create_node(db, "team", doc.team, project=doc.project, team=doc.team)

        self.link_nodes(db, doc_node, proj_node, "BELONGS_TO", doc.id, doc.summary)
        self.link_nodes(db, team_node, proj_node, "WORKS_ON", doc.id, f"{doc.team} works on {doc.project}")

        if doc.author and doc.author != "Unknown":
            author_node = self.get_or_create_node(db, "employee", doc.author, project=doc.project, team=doc.team)
            self.link_nodes(db, author_node, team_node, "BELONGS_TO", doc.id)
            self.link_nodes(db, author_node, doc_node, "AUTHORED", doc.id)

        tech_nodes: List[GraphNode] = []
        problem_nodes: List[GraphNode] = []
        solution_nodes: List[GraphNode] = []

        for ent in entities:
            name = str(ent.get("name") or "").strip()
            etype = str(ent.get("type") or "technology").lower()
            if not name:
                continue
            if etype not in {"employee", "team", "project", "document", "decision", "event", "problem", "solution", "technology"}:
                etype = "technology"
            node = self.get_or_create_node(db, etype, name, project=doc.project, team=doc.team)
            self.link_nodes(db, node, doc_node, "MENTIONED_IN", doc.id, doc.summary[:160])
            if etype == "technology":
                tech_nodes.append(node)
                self.link_nodes(db, proj_node, node, "USES_TECH", doc.id)
            elif etype == "employee":
                self.link_nodes(db, node, team_node, "BELONGS_TO", doc.id)

        for mem in memories:
            if mem.memory_type in {"decision", "event", "unresolved_problem", "solution"}:
                ntype = "problem" if mem.memory_type == "unresolved_problem" else mem.memory_type
                mnode = self.get_or_create_node(
                    db,
                    ntype,
                    mem.title[:160],
                    project=doc.project,
                    team=doc.team,
                    description=mem.content[:300],
                    properties={"memory_id": mem.id, "document_id": doc.id},
                )
                self.link_nodes(db, mnode, proj_node, "AFFECTS", doc.id, mem.content[:200])
                self.link_nodes(db, mnode, doc_node, "MENTIONED_IN", doc.id, mem.content[:200])
                for tnode in tech_nodes[:5]:
                    if tnode.name.lower() in mem.content.lower():
                        self.link_nodes(db, mnode, tnode, "USES_TECH", doc.id, mem.content[:180])
                if ntype == "problem":
                    problem_nodes.append(mnode)
                elif ntype == "solution":
                    solution_nodes.append(mnode)

        # Connect problems and solutions in the same document
        for p in problem_nodes:
            for s in solution_nodes:
                self.link_nodes(db, p, s, "SOLVED_BY", doc.id, s.description[:180])

        db.commit()

    def query_subgraph(
        self,
        db: Session,
        search: Optional[str] = None,
        node_type: Optional[str] = None,
        center_node_id: Optional[str] = None,
        accessible_doc_ids: Optional[set[str]] = None,
        limit: int = 80,
    ) -> Tuple[List[GraphNode], List[GraphEdge]]:
        q = db.query(GraphNode)
        if node_type:
            q = q.filter(GraphNode.node_type == node_type)
        if search:
            q = q.filter(GraphNode.name.ilike(f"%{search}%"))

        if center_node_id:
            edges = (
                db.query(GraphEdge)
                .filter((GraphEdge.source_node_id == center_node_id) | (GraphEdge.target_node_id == center_node_id))
                .all()
            )
            node_ids = {center_node_id}
            for e in edges:
                node_ids.add(e.source_node_id)
                node_ids.add(e.target_node_id)
            nodes = db.query(GraphNode).filter(GraphNode.id.in_(node_ids)).all()
        else:
            nodes = q.order_by(GraphNode.mention_count.desc()).limit(limit).all()
            node_ids = {n.id for n in nodes}
            edges = (
                db.query(GraphEdge)
                .filter(GraphEdge.source_node_id.in_(node_ids), GraphEdge.target_node_id.in_(node_ids))
                .all()
                if node_ids
                else []
            )

        if accessible_doc_ids is not None:
            # Filter out document nodes or edges tied exclusively to restricted docs
            filtered_nodes = []
            allowed_ids = set()
            for n in nodes:
                doc_id = (n.properties or {}).get("document_id")
                if doc_id and doc_id not in accessible_doc_ids:
                    continue
                filtered_nodes.append(n)
                allowed_ids.add(n.id)
            filtered_edges = [
                e for e in edges
                if e.source_node_id in allowed_ids
                and e.target_node_id in allowed_ids
                and (e.evidence_document_id is None or e.evidence_document_id in accessible_doc_ids)
            ]
            return filtered_nodes, filtered_edges

        return nodes, edges
