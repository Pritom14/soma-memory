from __future__ import annotations
import json
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, Union


# Configuration: Can be overridden via environment variable or config parameter
DEFAULT_BELIEFS_DIR = Path.home() / ".soma_memory" / "beliefs"


@dataclass
class Belief:
    """Represents a belief: a statement the agent has learned confidence in."""
    id: str
    domain: str
    statement: str
    confidence: float
    evidence_count: int
    experience_ids: list
    created_at: str
    last_verified: str
    is_actionable: bool = True  # False means stale, re-verify before acting


class BeliefStore:
    """File-based store for beliefs, organized by domain."""

    def __init__(self, domain: str, beliefs_dir: Optional[Union[str, Path]] = None):
        """
        Initialize BeliefStore.

        Args:
            domain: Domain name (e.g., 'code', 'research', 'task')
            beliefs_dir: Directory to store belief files. Defaults to ~/.soma_memory/beliefs
        """
        self.domain = domain

        if beliefs_dir is None:
            beliefs_dir = DEFAULT_BELIEFS_DIR

        beliefs_dir = Path(beliefs_dir)
        self.path = beliefs_dir / f"{domain}.json"
        beliefs_dir.mkdir(parents=True, exist_ok=True)

        self.beliefs: dict[str, Belief] = self._load()

    def _load(self) -> dict:
        """Load beliefs from JSON file."""
        if not self.path.exists():
            return {}
        raw = json.loads(self.path.read_text())
        return {k: Belief(**v) for k, v in raw.items()}

    def _save(self):
        """Save beliefs to JSON file."""
        data = {k: asdict(v) for k, v in self.beliefs.items()}
        self.path.write_text(json.dumps(data, indent=2))

    def crystallize(
        self, experience_id: str, statement: str, confidence: float, domain: str
    ) -> "Belief":
        """
        Create or reinforce a belief from an experience.

        If a matching belief already exists, reinforces it with new evidence.
        Otherwise creates a new belief.

        Args:
            experience_id: ID of the experience that generated this belief
            statement: The belief statement
            confidence: Confidence level (0.0-1.0)
            domain: Domain (should match self.domain, provided for clarity)

        Returns:
            Created or updated Belief
        """
        # Reinforce if matching belief already exists
        for belief in self.beliefs.values():
            if belief.statement.lower().strip() == statement.lower().strip():
                belief.confidence = round(min(0.99, (belief.confidence + confidence) / 2 + 0.05), 4)
                belief.evidence_count += 1
                if experience_id not in belief.experience_ids:
                    belief.experience_ids.append(experience_id)
                belief.last_verified = datetime.utcnow().isoformat()
                belief.is_actionable = True
                self._save()
                return belief

        belief = Belief(
            id=str(uuid.uuid4())[:8],
            domain=domain,
            statement=statement,
            confidence=confidence,
            evidence_count=1,
            experience_ids=[experience_id],
            created_at=datetime.utcnow().isoformat(),
            last_verified=datetime.utcnow().isoformat(),
        )
        self.beliefs[belief.id] = belief
        self._save()
        return belief

    def get_relevant(self, context: str, limit: int = 5) -> list["Belief"]:
        """
        Find beliefs relevant to a context via keyword overlap.

        Args:
            context: Query context
            limit: Maximum number of results

        Returns:
            List of relevant beliefs, sorted by relevance and confidence
        """
        words = set(context.lower().split())
        scored = []
        for belief in self.beliefs.values():
            b_words = set(belief.statement.lower().split())
            overlap = len(words & b_words) / max(len(words | b_words), 1)
            if overlap > 0.05:
                scored.append((overlap, belief))
        scored.sort(key=lambda x: (-x[0], -x[1].confidence))
        return [b for _, b in scored[:limit]]

    def update_from_experiment(self, belief_id: str, confirmed: bool):
        """
        Update belief confidence based on internal experiment outcome.

        Args:
            belief_id: ID of the belief to update
            confirmed: Whether the belief was confirmed by the experiment
        """
        belief = self.beliefs.get(belief_id)
        if not belief:
            return
        if confirmed:
            belief.confidence = round(min(0.99, belief.confidence + 0.025), 4)
            belief.evidence_count += 1
        else:
            belief.confidence = round(max(0.01, belief.confidence * 0.85), 4)
            belief.is_actionable = belief.confidence >= 0.4
        belief.last_verified = datetime.utcnow().isoformat()
        self._save()

    def update_from_pr(self, belief_id: str, merged: bool):
        """
        Update belief confidence based on real-world OSS PR outcome.

        This is the strongest signal - beliefs verified in actual PRs are trusted more.

        Args:
            belief_id: ID of the belief to update
            merged: Whether the PR containing this belief was merged
        """
        belief = self.beliefs.get(belief_id)
        if not belief:
            return
        if merged:
            belief.confidence = round(min(0.99, belief.confidence + 0.05), 4)
            belief.evidence_count += 1
        else:
            belief.confidence = round(max(0.01, belief.confidence * 0.75), 4)
            belief.is_actionable = belief.confidence >= 0.4
        belief.last_verified = datetime.utcnow().isoformat()
        self._save()

    def record_contradiction(self, belief_id: str, experience_id: str):
        """
        Mark a belief as having a contradiction, making it not actionable.

        Args:
            belief_id: ID of the belief
            experience_id: ID of the experience that contradicts it
        """
        belief = self.beliefs.get(belief_id)
        if belief:
            belief.is_actionable = False
            ref = f"contra:{experience_id}"
            if ref not in belief.experience_ids:
                belief.experience_ids.append(ref)
            self._save()

    def mark_stale(self, belief_id: str):
        """
        Mark a belief as stale (not actionable until re-verified).

        Args:
            belief_id: ID of the belief to mark
        """
        if belief_id in self.beliefs:
            self.beliefs[belief_id].is_actionable = False
            self._save()

    def all(self) -> list["Belief"]:
        """Get all beliefs in this domain."""
        return list(self.beliefs.values())
