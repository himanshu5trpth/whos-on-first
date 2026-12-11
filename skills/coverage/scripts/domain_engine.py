"""Domain engine for Who's On First? (coverage)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from evidence_store import EvidenceStore, SourceRecord, TenantIsolationError
from neurosymbolic import (
    GateDecision,
    GateInput,
    KGNode,
    KnowledgeHyperGraph,
    QualifiedRelation,
    WorkflowDAG,
    check_required_event,
    draft_gate,
    sanitize_untrusted_text,
)
from ontology_io import export_jsonld, validate_graph_shapes

SKILL_NAME = "Who's On First?"
SKILL_SLUG = 'whos-on-first'
ALIAS = 'coverage'
VERSION = "0.1.0"
QUIP = 'Catching inbox tasks parked on a doctor who is currently somewhere without Wi-Fi in Patagonia.'


def run_workflow(
    data: Dict[str, Any],
    subcommand: str = 'inspect',
    dry_run: bool = False,
    config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    tenant_id = str(data.get("tenant_id") or (config or {}).get("tenant_id") or "")
    subject_id = str(data.get("subject_id") or "")
    policy_version = data.get("policy_version")
    feed_current = bool(data.get("feed_current", False))
    scope_complete = bool(data.get("scope_complete", False))

    if not tenant_id:
        raise TenantIsolationError("Missing tenant_id; cross-tenant guard blocked execution.")

    store = EvidenceStore(tenant_id=tenant_id)
    graph = KnowledgeHyperGraph(tenant_id=tenant_id)
    dag = WorkflowDAG()

    tasks = data.get("tasks", [])
    findings = []
    gap_present = False
    for t in tasks:
        tid = t["id"]
        owner = t["owner"]
        graph.add_node(KGNode(tid, "WorkItem", f"{tid} (owner={owner})", {"available": t["owner_available"], "load": t.get("load", 1)}))
        if not t["owner_available"]:
            gap_present = True
            backup = t.get("backup")
            if not backup or not t.get("backup_authorized"):
                findings.append({"kind": "no_authorized_backup", "status": "unknown", "item": tid, "detail": f"Owner {owner} unavailable and no authorized backup configured; escalate via site policy.", "owner": "practice-manager"})
            elif not t.get("backup_accepted"):
                findings.append({"kind": "pending_baton_acceptance", "status": "not_observed", "item": tid, "detail": f"Owner {owner} unavailable; proposed backup {backup} has not accepted coverage yet.", "owner": owner})
            else:
                findings.append({"kind": "covered", "status": "observed", "item": tid, "detail": f"Accepted coverage by {backup}.", "owner": backup})
            graph.add_hyperedge(QualifiedRelation(f"cov-{tid}", "CoverageGap", {"task": tid, "owner": owner, "backup": backup or "none"}, (tid,), "coverage", str(policy_version or "v1"), "unknown" if not backup else "not_observed"))
        else:
            findings.append({"kind": "owner_active", "status": "observed", "item": tid, "detail": f"Owner {owner} active on schedule.", "owner": owner})

    decision = draft_gate(GateInput(
        tenant_matches=True,
        subject_verified=bool(subject_id),
        authorized=True,
        source_current=feed_current,
        evidence_complete=scope_complete and not gap_present,
        conflict_present=gap_present,
        policy_version_known=bool(policy_version),
    ))

    repo_root = Path(__file__).resolve().parents[3]
    ctx_path = repo_root / "ontology" / "context.jsonld"
    if not ctx_path.exists():
        ctx_path = Path(__file__).resolve().parents[1] / "assets" / "context.jsonld"
    jsonld = export_jsonld(graph, ctx_path)
    shape_errors = validate_graph_shapes(jsonld)
    if shape_errors:
        decision = GateDecision.REVIEW

    return {
        "skill": SKILL_NAME,
        "slug": SKILL_SLUG,
        "alias": ALIAS,
        "version": VERSION,
        "subcommand": subcommand,
        "dry_run": dry_run,
        "tenant_id": tenant_id,
        "subject_id": subject_id,
        "decision": decision.value,
        "feed_current": feed_current,
        "scope_complete": scope_complete,
        "findings": findings,
        "shape_errors": shape_errors,
        "record_count": len(store.all_records()),
        "node_count": len(graph.nodes),
        "hyperedge_count": len(graph.hyperedges),
        "jsonld": jsonld,
    }
