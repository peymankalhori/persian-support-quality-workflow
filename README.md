# Persian Support Quality Workflow

An AI-powered customer support workflow that generates Persian support responses, evaluates their quality, revises weak drafts, and routes responses to human review when they do not meet the required quality threshold.

## Overview

Customer support teams need responses that are not only relevant, but also respectful, clear, actionable, and safe.

This project demonstrates a human-in-the-loop workflow that combines LLM-based response generation with deterministic quality checks and controlled human approval.

## Key Features

- **Persian response generation:** Generates customer support replies in Persian.
- **Quality evaluation:** Evaluates responses using criteria such as empathy, apology, next action, follow-up, unauthorized promises, and response length.
- **Automatic revision:** Revises responses that fail the configured quality threshold, with a configurable revision limit.
- **Human-in-the-loop review:** Routes responses requiring manual review to a human reviewer.
- **Human-written responses:** Allows a reviewer to provide a replacement response instead of approving or rejecting the AI draft.
- **Workflow persistence:** Uses SQLite-backed LangGraph checkpointing to persist workflow state and resume paused workflows.
- **CLI and web interface:** Supports command-line execution and a Streamlit user interface.

## Workflow

1. Receive a customer complaint.
2. Generate an initial response.
3. Evaluate the response against quality criteria.
4. Revise the response when necessary and when revision attempts remain.
5. Finalize responses that meet the configured conditions.
6. Route responses requiring further review to a human.
7. Let the human reviewer approve the AI draft, write a replacement response, or reject it.

## Architecture

- **Python** — application logic
- **LangGraph** — workflow orchestration and state transitions
- **OpenRouter** — LLM API access
- **SQLite** — workflow checkpoint persistence
- **Streamlit** — web interface
- **Pytest** — automated testing

## Project Structure

```text
persian-support-quality-workflow/
├── app.py
├── src/
│   ├── core/
│   ├── ai/
│   └── graph/
├── tests/
├── data/
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

The exact internal modules may vary as the project evolves.

## Getting Started

### 1. Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
cd persian-support-quality-workflow
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file based on `.env.example` and add your OpenRouter API key:

```env
OPENROUTER_API_KEY=your_actual_api_key
```

Keep your real `.env` file private. Never commit API keys to GitHub.

### 5. Run the application

```bash
streamlit run app.py
```

### 6. Run the tests

```bash
pytest tests/ -v
```

## Configuration

The workflow can be configured through environment variables:

| Variable | Description |
|---|---|
| `OPENROUTER_API_KEY` | OpenRouter API key |
| `OPENROUTER_BASE_URL` | OpenRouter API endpoint |
| `OPENROUTER_MODEL` | Chat model identifier |
| `DATABASE_PATH` | SQLite database location |
| `QUALITY_THRESHOLD` | Minimum quality score |
| `MAX_REVISIONS` | Maximum automatic revision attempts |
| `REQUEST_TIMEOUT` | API request timeout in seconds |

## Testing

The project includes automated tests for workflow behavior, routing decisions, and application components.

Latest local test result:

```text
45 passed
```

## Important Notes

- This project is a portfolio and demonstration prototype, not a production-ready customer support platform.
- Use synthetic or anonymized customer data when testing.
- The application does not currently provide a complete production authentication, authorization, or multi-tenant security layer.
- SQLite storage on ephemeral hosting platforms may not provide durable persistence across restarts or redeployments. Use managed persistent storage for production deployments.
- LLM output must be reviewed before being used in sensitive customer interactions.

## Future Improvements

- Add authentication and role-based access control.
- Add a production-grade database.
- Add workflow analytics and quality dashboards.
- Add response evaluation datasets and quality benchmarks.
- Add monitoring, audit logging, and rate limiting.
- Integrate with real customer support platforms.

## License

Choose and add a license before allowing others to reuse or distribute this project.