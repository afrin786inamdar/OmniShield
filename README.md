# OmniShield

Offline-first, on-device privacy firewall for LLM prompts: detect, redact, review, send, restore.

## Run for development
Needs Python 3.11+, Node 20+ and [Ollama](https://ollama.com).

```bash
ollama pull llama3.2:3b

# terminal 1
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env                              # Windows: copy ..\.env.example .env
python scripts/download_models.py                    # once, while online (speech model)
uvicorn app.main:app --port 8000

# terminal 2
cd frontend
npm install
npm run dev                                          # open http://127.0.0.1:5173
```
No Ollama yet? Set `OMNI_BACKEND=copy_paste` in `backend/.env`.

## Run with Docker
```bash
docker compose build
docker compose run --rm model-pull    # once, while online
docker compose up                     # open http://127.0.0.1:5173
```

## Test and evaluate
```bash
cd backend && pytest
cd .. && python evaluation/evaluate.py --errors
```

## Structure
```
backend/app/
  ingestion/     text normalization, PDF and DOCX extraction
  detection/     regex, entropy, NER detectors and score fusion
  vault/         encrypted in-memory placeholder store with TTL
  redaction/     span -> <TYPE_n>
  restoration/   exact and fuzzy placeholder restore
  backends/      Ollama adapter (copy-paste mode needs no adapter)
  audit/         SQLite, metadata only
  api/           REST routes
  pipeline.py    analyze -> review -> send -> restore
backend/tests/   unit and API tests
frontend/src/    chat page and review screen
evaluation/      dataset and precision/recall script
docs/            roadmap and task split
```

## Rules for every contributor
- Never log, print or store input text or detected values, including inside error messages.
- Only `Pipeline.approve` produces outgoing text.
- Every new detector subclasses `Detector`, is registered in `detection/engine.py` and gets tests.
- Use only fake data in tests and datasets.
