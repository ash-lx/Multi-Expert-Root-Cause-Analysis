# ME-RCAS (MVP)

**Source of truth:** [`mercas-v1.1.md`](mercas-v1.1.md)  
**Implementation plan:** [`docs/MERCAS-plan-v1.0.md`](docs/MERCAS-plan-v1.0.md)

## Quickstart

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env and set GEMINI_API_KEY

# Run with an example input
python -m mercas --input examples/saas_churn_min.json

# Or run with a raw problem string (interactive clarifications by default)
python -m mercas "Our manufacturing plant has seen a 25% drop in output over 3 months"
```

## CLI

```bash
python -m mercas --input examples/manufacturing_min.json
python -m mercas --input examples/vague_problem_min.json
python -m mercas --input examples/vague_problem_partial.json

# Skip clarifying questions
python -m mercas --input examples/vague_problem_min.json --no-clarify

# Write output
python -m mercas --input examples/saas_churn_min.json --output last_analysis.json
```

## Environment variables (MVP)

- `GEMINI_API_KEY` (required; `GOOGLE_AI_STUDIO_API_KEY` also works and is mapped)
- `MERCAS_MODEL` (default: `gemini/gemini-3-flash-preview`)
- `MERCAS_REASONING_EFFORT` (default: `low`)
- `MERCAS_TEMPERATURE` (default: `1.0`)
- `MERCAS_MAX_TOKENS` (default: `2000`; final synthesis/repair uses `max(5000, MERCAS_MAX_TOKENS)`)
- `MERCAS_CACHE_DIR` (default: `.cache/llm`)
- `MERCAS_CONCURRENCY` (default: `4`)
- `MERCAS_RPM_LIMIT` (default: `10`)
- `MERCAS_MAX_CLARIFYING_QUESTIONS` (default: `5`)
- `MERCAS_TIMEOUT_S` (default: `120`)

## Disclaimer

This project provides AI-generated analysis intended for **assistance and brainstorming**. Outputs may be incomplete or incorrect. Do not use this tool as the sole basis for high-stakes decisions (e.g., safety, medical, legal, financial). Always validate with real data and domain experts.

## License

MIT — see `LICENSE`.
