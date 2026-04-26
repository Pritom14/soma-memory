"""
soma-memory: Lightweight memory system for AI agents.

Provides:
- ExperienceStore: SQLite-backed storage for learned experiences with semantic search
- BeliefStore: JSON-backed storage for beliefs with confidence tracking
- Experience and Belief dataclasses for representing memory units

Usage:
    from soma_memory import ExperienceStore, BeliefStore

    # Initialize stores
    exp_store = ExperienceStore()
    belief_store = BeliefStore(domain="code")

    # Record an experience
    exp = exp_store.record(
        domain="code",
        context="fixing syntax error in Python",
        action="used ast.parse() to validate",
        outcome="error fixed",
        success=True,
        model_used="gpt-4",
    )

    # Find similar experiences
    similar = exp_store.find_similar("Python parsing", domain="code")

    # Create a belief from experience
    belief = belief_store.crystallize(
        experience_id=exp.id,
        statement="ast.parse() validates Python syntax",
        confidence=0.8,
        domain="code",
    )

Configuration:
    - Experiences stored in: ~/.soma_memory/soma.db (SQLite)
    - Beliefs stored in: ~/.soma_memory/beliefs/{domain}.json
    - Override paths via ExperienceStore(db_path=...) and BeliefStore(beliefs_dir=...)
    - Embedding model (optional, requires Ollama): nomic-embed-text
"""

from .experience import Experience, ExperienceStore
from .belief import Belief, BeliefStore

__version__ = "0.1.0"
__all__ = [
    "Experience",
    "ExperienceStore",
    "Belief",
    "BeliefStore",
]
