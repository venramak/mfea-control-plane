"""Reference metadata store (SPEC R-5.2a, R-5.5; findings F-08 and the replay requirement).

The gate fences cached decisions by resource version and policy epoch (R-5.2). That fence only works
if every change to governance metadata moves the epoch. This store shows the rule: any change to a
field that is not on the short list of descriptive fields advances the epoch, so unknown fields count
as governance (fail closed). It also keeps a snapshot per epoch, so any logged decision can be
replayed against the metadata exactly as it stood when the decision was made.
"""
from __future__ import annotations

import copy

# Fields that describe an asset but never change what the gate decides. Everything else is
# governance metadata: state, legal hold, classification, purposes, validity, jurisdictions, roles,
# freshness, evidence type, lineage, concept, official source, owner, version.
DESCRIPTIVE_FIELDS = {"title", "description", "display_name", "notes", "tags_display"}


class MetadataStore:
    def __init__(self, registry: dict, gate):
        """gate: the gate module to decide with (mfea.gate, or a test double)."""
        self.gate = gate
        self.registry = copy.deepcopy(registry)
        self.registry.setdefault("epoch", 0)
        self.history: dict[int, dict] = {self.registry["epoch"]: copy.deepcopy(self.registry)}

    @property
    def epoch(self) -> int:
        return self.registry["epoch"]

    def update(self, kind: str, key: str, changes: dict) -> int:
        """Apply changes to registry[kind][key]. Returns the epoch after the change."""
        record = self.registry.setdefault(kind, {}).setdefault(key, {})
        governance = False
        for field, value in changes.items():
            if record.get(field) != value and field not in DESCRIPTIVE_FIELDS:
                governance = True
            record[field] = value
        if governance:
            self.registry["epoch"] += 1
        # A descriptive edit leaves the epoch alone and is not snapshotted: it cannot change a decision.
        return self.registry["epoch"]

    def decide(self, request: dict) -> list:
        return self.gate.decide_read(request, self.registry)

    def replay(self, decision: dict, request: dict):
        """Decide again on the metadata as it stood at the decision's epoch."""
        snapshot = self.history.get(decision.get("epoch"))
        if snapshot is None:
            raise KeyError(f"no snapshot for epoch {decision.get('epoch')}")
        req = dict(request)
        req["assets"] = [decision["asset_id"]]
        return self.gate.decide_read(req, snapshot)[0]
