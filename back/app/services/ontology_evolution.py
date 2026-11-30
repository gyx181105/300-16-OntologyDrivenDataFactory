"""Generate advisory alias proposals from reviewed metadata."""
from odge.evolution.reviewed_memory import build_memory, normalize

def propose_aliases(records, project_id, snapshot):
    memory = build_memory(records, project_id, snapshot)
    owners = {}
    for concept in snapshot.concepts:
        for alias in (concept.label, *concept.aliases):
            owners.setdefault(normalize(alias), set()).add(concept.concept_id)
    proposals = []
    for (alias, physical_type), evidence in sorted(memory.items()):
        if not alias or alias in owners:
            continue
        proposals.append({"operation":"add_alias","alias":alias,
            "physical_type":physical_type,"concept_id":evidence["concept_id"],
            "ontology_id":snapshot.ontology_id,"ontology_version":snapshot.version,
            "support":evidence["support"],"feedback_ids":evidence["feedback_ids"],
            "status":"proposed","review_required":True})
    # Do not propose a globally ambiguous alias even across physical types.
    targets = {}
    for p in proposals:
        targets.setdefault(p["alias"],set()).add(p["concept_id"])
    return [p for p in proposals if len(targets[p["alias"]]) == 1]
