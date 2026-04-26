# soma-memory

A lightweight, production-ready memory system for AI agents. Provides experience tracking with semantic search and belief management with confidence tracking.

## Features

- **ExperienceStore**: SQLite-backed storage for learned experiences
  - Automatic deduplication via context hashing
  - Semantic similarity search using optional Ollama embeddings
  - Confidence tracking based on success/failure patterns
  - Keyword-based fallback matching
  
- **BeliefStore**: JSON-backed storage for beliefs
  - Domain-organized belief files
  - Confidence updates from experiments and real-world PR outcomes
  - Actionability tracking (stale beliefs are marked as non-actionable)
  - Evidence linking to supporting experiences

- **Zero Dependencies**: Core functionality requires only Python 3.9+
  - Optional Ollama support for semantic embeddings
  - No external database server required (SQLite is built-in)

## Installation

```bash
# Core functionality (no external dependencies)
pip install soma-memory

# With optional semantic embedding support
pip install soma-memory[embeddings]
```

## Quick Start

### Using ExperienceStore

```python
from soma_memory import ExperienceStore

# Initialize store (creates ~/.soma_memory/soma.db by default)
store = ExperienceStore()

# Record a successful experience
exp = store.record(
    domain="code",
    context="fixing Python syntax error in async function",
    action="added 'await' keyword to async call",
    outcome="syntax error resolved",
    success=True,
    model_used="gpt-4",
    notes="Common mistake in async/await patterns"
)

# Find similar experiences (uses semantic search if Ollama available)
similar = store.find_similar(
    context="Python async function error",
    domain="code",
    limit=5
)

# Get statistics
stats = store.stats()
print(f"Total experiences: {stats['total']}")
print(f"By domain: {stats['by_domain']}")
```

### Using BeliefStore

```python
from soma_memory import BeliefStore

# Initialize store for a domain
beliefs = BeliefStore(domain="code")

# Create a belief from an experience
belief = beliefs.crystallize(
    experience_id="abc123",
    statement="ast.parse() validates Python syntax without execution",
    confidence=0.85,
    domain="code"
)

# Find relevant beliefs
relevant = beliefs.get_relevant(
    context="need to validate Python code",
    limit=5
)

# Update belief based on PR merge
beliefs.update_from_pr(belief.id, merged=True)  # +0.05 confidence

# Get all beliefs
all_beliefs = beliefs.all()
```

## Configuration

### Custom Storage Paths

```python
from pathlib import Path
from soma_memory import ExperienceStore, BeliefStore

# Custom database location
exp_store = ExperienceStore(db_path="/path/to/my/experiences.db")

# Custom beliefs directory
belief_store = BeliefStore(
    domain="code",
    beliefs_dir="/path/to/my/beliefs"
)
```

### Default Locations

- **Experiences DB**: `~/.soma_memory/soma.db`
- **Beliefs Directory**: `~/.soma_memory/beliefs/`

### Embeddings

By default, semantic search is disabled. To enable it:

1. Install Ollama: https://ollama.ai/
2. Pull the embedding model: `ollama pull nomic-embed-text`
3. Ensure Ollama is running on localhost:11434

Semantic search will be automatically used if available, with graceful fallback to keyword matching.

## API Reference

### ExperienceStore

#### `record(domain, context, action, outcome, success, model_used, notes="")`
Record a new experience or update an existing one.

**Arguments:**
- `domain` (str): Category (e.g., "code", "research", "task")
- `context` (str): Contextual information (used for matching)
- `action` (str): What was attempted
- `outcome` (str): What resulted
- `success` (bool): Whether the outcome was positive
- `model_used` (str): Name of the model that generated this
- `notes` (str): Optional additional context

**Returns:** `Experience` object

#### `find_by_hash(context_hash, domain)`
Find experience by exact context hash.

#### `find_similar(context, domain, limit=5)`
Find similar experiences using:
1. Semantic embeddings (if Ollama available)
2. Keyword overlap (fallback)

#### `all(domain=None)`
Get all experiences, optionally filtered by domain.

#### `get_stale(domain, decay_days=7)`
Get experiences not verified recently.

#### `stats()`
Return statistics about stored experiences.

#### `reindex_embeddings(domain=None)`
Regenerate embeddings for experiences.

### BeliefStore

#### `crystallize(experience_id, statement, confidence, domain)`
Create a new belief or reinforce an existing one.

#### `get_relevant(context, limit=5)`
Find beliefs relevant to a context.

#### `update_from_experiment(belief_id, confirmed)`
Update belief based on internal experiment outcome.
- Confirmed: +0.025 confidence
- Not confirmed: ×0.85 confidence

#### `update_from_pr(belief_id, merged)`
Update belief based on PR outcome (strongest signal).
- Merged: +0.05 confidence
- Not merged: ×0.75 confidence

#### `record_contradiction(belief_id, experience_id)`
Mark a belief as contradicted (makes it non-actionable).

#### `mark_stale(belief_id)`
Mark a belief as stale until re-verified.

#### `all()`
Get all beliefs in this domain.

## Data Model

### Experience

```python
@dataclass
class Experience:
    id: str                 # Unique ID
    domain: str             # Category
    context_hash: str       # 16-char hash of context
    context: str            # Full context (for embedding)
    action: str             # Action taken
    outcome: str            # Result
    success: bool           # Success indicator
    confidence: float       # 0.0-1.0, updated on retries
    test_count: int         # Times this pattern was tested
    model_used: str         # Source model name
    created_at: str         # ISO timestamp
    last_verified: str      # ISO timestamp
    decay_rate: float       # Confidence decay per period (default 0.05)
    notes: str              # Optional notes
```

### Belief

```python
@dataclass
class Belief:
    id: str                 # Unique ID
    domain: str             # Category
    statement: str          # The belief statement
    confidence: float       # 0.0-1.0, updated from evidence
    evidence_count: int     # How many times confirmed
    experience_ids: list    # Supporting experiences
    created_at: str         # ISO timestamp
    last_verified: str      # ISO timestamp
    is_actionable: bool     # Safe to use in decisions (default True)
```

## Storage Format

### Experiences (SQLite)

```
experiences/
├── id (TEXT PRIMARY KEY)
├── domain (TEXT)
├── context_hash (TEXT)
├── context (TEXT)
├── action (TEXT)
├── outcome (TEXT)
├── success (INTEGER)
├── confidence (REAL)
├── test_count (INTEGER)
├── model_used (TEXT)
├── created_at (TEXT)
├── last_verified (TEXT)
├── decay_rate (REAL)
└── notes (TEXT)

embeddings/
├── experience_id (TEXT PRIMARY KEY)
└── vector (TEXT - JSON-encoded float array)
```

### Beliefs (JSON per Domain)

```json
{
  "belief_id_1": {
    "id": "belief_id_1",
    "domain": "code",
    "statement": "ast.parse() validates Python syntax",
    "confidence": 0.95,
    "evidence_count": 3,
    "experience_ids": ["exp1", "exp2"],
    "created_at": "2024-01-15T10:30:00.000000",
    "last_verified": "2024-01-20T15:45:00.000000",
    "is_actionable": true
  }
}
```

## Confidence Updates

### Experience Confidence
- Initial: 0.5 (success) or 0.2 (failure)
- On success: `confidence + (1 - confidence) * 0.2`
- On failure: `confidence * 0.7`

### Belief Confidence
- Created: passed as parameter
- On experiment confirmation: `+0.025`
- On experiment failure: `×0.85`
- On PR merge: `+0.05` (strongest signal)
- On PR rejection: `×0.75`

## Design Notes

### Why SQLite for Experiences?

- Built-in to Python, no server needed
- Efficient indexing on context_hash and domain
- Separate embeddings table keeps main table fast
- Can be used in production immediately

### Why JSON for Beliefs?

- Human-readable, easy to inspect
- One file per domain, organized naturally
- Domain isolation (beliefs in one domain don't affect others)
- Easy to version control if needed

### Semantic Search Strategy

1. **Exact hash match** (deterministic, always accurate)
2. **Embedding-based similarity** (requires Ollama, high quality)
3. **Keyword overlap** (fallback, always available)

If Ollama is unavailable, falls back gracefully to keyword matching.

## Contributing

Contributions welcome! Areas for improvement:
- Additional similarity metrics
- Batch experience recording
- Belief merging strategies
- Visualization tools

## License

MIT

## References

- Original implementation: SOMA AI Agent (https://github.com/soma-ai/soma)
- Embedding model: nomic-embed-text (https://huggingface.co/nomic-ai/nomic-embed-text-v1.5)
