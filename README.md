# SOC Knowledge Assistant

![CI](https://github.com/alexs039/soc-knowledge-assistant/actions/workflows/ci.yml/badge.svg)

A RAG (Retrieval-Augmented Generation) assistant that answers security questions **from your own documents**: SOC playbooks, incident procedures, internal guides. Every answer cites its sources, and the assistant says so when the documents do not contain the answer instead of inventing one.

**Stack:** FastAPI · LangGraph · Qdrant · FastEmbed · Claude or Ollama · Docker Compose · GitHub Actions

## How it works

The question goes through a corrective RAG workflow built with LangGraph:

```mermaid
flowchart LR
    Q([Question]) --> R[retrieve<br/>Qdrant top-k]
    R --> G{grade<br/>LLM keeps useful chunks}
    G -- relevant chunks --> A[generate<br/>answer with citations]
    G -- nothing relevant --> W[rewrite query]
    W --> R
    G -- still nothing --> F[fallback<br/>not in the documents]
    A --> E([Answer + sources])
    F --> E
```

1. **Ingest**: PDF, Markdown and text files are split into overlapping chunks, embedded locally with a multilingual model (FastEmbed, no API needed) and stored in Qdrant.
2. **Retrieve**: the top-k closest chunks are fetched.
3. **Grade**: the LLM filters out chunks that do not help answer the question.
4. **Rewrite**: if nothing is relevant, the question is reformulated once and searched again.
5. **Generate or refuse**: the answer is generated only from the relevant chunks, with `[1]`, `[2]` citations. Otherwise the assistant answers that the information is not in the documents.

The multilingual embedding model means a question in French can find an English playbook, and the reverse.

### Contextual chunking

Markdown documents are split **section by section** (never in the middle of a section), and every chunk starts with its document and section title:

```
[Procédure : escalade d'un incident de sécurité > Délais de prise en charge (SLA)]
- Criticité HAUTE : prise en charge en 15 minutes, escalade immédiate au N2...
```

Without this header, a chunk that starts in the middle of a list has no clear topic, so semantic search misses it. This fixed a real bug found during testing: the question "what is the response time for a HIGH incident?" was answered "30 minutes" (a number from another section) instead of "15 minutes".

## Quick start

```bash
git clone https://github.com/alexs039/soc-knowledge-assistant.git
cd soc-knowledge-assistant
cp .env.example .env        # add your ANTHROPIC_API_KEY and choose an API_KEY
docker compose up --build
```

Open the interactive API docs at http://localhost:8000/docs. Three sample documents (SSH brute force, phishing, incident escalation) are indexed at startup.

**Without an API key (local LLM):** set `LLM_PROVIDER=ollama` in `.env`, then:

```bash
docker compose --profile ollama up -d --build
docker compose exec ollama ollama pull llama3.2
```

## API

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Status and number of indexed chunks |
| `POST` | `/ask` | Ask a question, get an answer with sources |
| `POST` | `/documents` | Upload `.pdf`, `.md` or `.txt` files |
| `GET` | `/documents` | List indexed documents |
| `DELETE` | `/documents/{name}` | Remove a document from the index |

```bash
curl -X POST http://localhost:8000/ask \
  -H "X-API-Key: change-me" -H "Content-Type: application/json" \
  -d '{"question": "A user entered his password on a phishing page, what do I do?"}'
```

```json
{
  "answer": "This is a HIGH severity case [1]. Reset the password, revoke active sessions and tokens, and check MFA registrations for unknown devices [1]...",
  "sources": [{"source": "playbook-phishing.md", "chunk": 1, "score": 0.71, "excerpt": "..."}],
  "steps": ["retrieve: ...", "grade: 2/4 relevant", "generate"]
}
```

`steps` shows the path taken through the graph, which makes the behaviour easy to debug.

```bash
curl -X POST http://localhost:8000/documents -H "X-API-Key: change-me" \
  -F "files=@my-playbook.pdf"
```

## Security choices

- Optional API key (`X-API-Key` header), compared in constant time.
- Upload checks: allowed extensions only, size limit, file name stripped of any path (no path traversal).
- The container runs as a non-root user.
- Secrets stay in `.env`, which is ignored by git and Docker.
- The LLM is instructed to answer only from the retrieved context, and the grading step reduces hallucinations.

## Project structure

```
app/
  main.py         FastAPI routes, API key auth, startup indexing
  graph.py        LangGraph workflow (retrieve, grade, rewrite, generate, fallback)
  ingest.py       PDF/Markdown/text loading and chunking
  embeddings.py   FastEmbed (local) + hash embedder for tests
  vectorstore.py  Qdrant wrapper
  llm.py          Claude / Ollama selection
  config.py       Settings from environment variables
data/sample/      Sample SOC documents
tests/            API and graph tests (offline, no API key needed)
scripts/          evaluate.py: answer quality check on the running API
```

## Tests

The tests run fully offline with a scripted fake LLM, a hash embedder and in-memory Qdrant:

```bash
pip install -r requirements-dev.txt
pytest -q
```

GitHub Actions runs the linter, the tests and the Docker build on every push.

## Evaluation

`scripts/evaluate.py` asks reference questions to the running API and checks the answers, including a question that is **not** in the documents (the assistant must refuse instead of inventing):

```bash
python scripts/evaluate.py --api-key change-me
```

```
[PASS] Quel est le délai de prise en charge pour une criticité haute ?
        expected: ['15']
...
Score: <passed>/6
```

Use it before and after any change (chunk size, prompts, model) to measure the impact instead of guessing.

## Ideas for next steps

- Streaming answers (Server-Sent Events)
- Conversation memory with LangGraph checkpoints
- Retrieval quality evaluation on a set of reference questions
- Ingestion of Wazuh or Snort alert exports to explain alerts with the playbooks
