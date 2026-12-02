# Riverside Gadgets â€” AI Support Desk

Classroom prototype for an online electronics retailer. Customers authenticate, ask questions, submit cases, see their own history and manage accounts. Staff share the login screen but have separate authorized tools for reviewing cases, editing or rejecting drafts and viewing ticket statistics. Success means a helpful policy-grounded response without disclosing another customer's data or bypassing staff review.

## Technology and model

Python 3.11.18. Model: openai / gpt-6-luna (cloud API for OpenAI). Set `LLM_PROVIDER` and `LLM_MODEL` in `backend/.env`; supply the matching provider key. Used for structured triage and email drafting; no custom temperature is set in the supplied graph. Selected for structured outputs and integration; alternative-model comparisons not documented. See [evaluation](docs/EVAL_REPORT.md) for measured cost; Estimated using input USD 0.10 and output USD 0.50 per million tokens. Model receives redacted ticket/summary, selected order facts and policy; redaction is incomplete, as the evaluation may demonstrate.

| Package | Installed version |
|---|---|
| streamlit | 1.67.0 |
| langgraph | 1.2.20 |
| langchain | 1.3.18 |
| langchain-core | 1.7.7 |
| langchain-openai | 1.7.4 |
| langgraph-checkpoint-postgres | 3.2.1 |
| psycopg | 3.3.8 |
| psycopg-binary | 3.3.8 |
| argon2-cffi | 25.1.0 |
| python-dotenv | 1.2.4 |
| pydantic | 2.13.5 |
| langfuse | 3.15.0 |
| typing-extensions | 4.16.0 |
| openai | 2.54.0 |

Streamlit: frontend; LangGraph: orchestration; LangChain/OpenAI: model access; psycopg: PostgreSQL; Argon2: password hashing; Langfuse: optional tracing. PostgreSQL 18.6; Caddy 2.11.9.

## Setup (Windows CMD)

Install Python 3.11.18, PostgreSQL, Caddy, and Git. Create an empty disposable `riverside_demo` database and a dedicated database user with permissions to create tables in it. Do not use a production database.

```cmd
python -m venv .venv
```
```cmd
.venv\Scripts\activate
```
```cmd
python -m pip install -r requirements.txt
```
```cmd
copy .env.example backend\.env
```
Edit `backend/.env`: database settings, model provider and API key (obtain from your provider), Gmail address and Gmail app password (generate in your Google account with two-step verification enabled). OTP key is generated locally by setup. Never publish these files. Set `ALLOW_DEMO_SEED=true` for the disposable demo database only.

```cmd
cd backend
```
```cmd
python manage.py setup
```
```cmd
python manage.py seed
```
```cmd
cd ..
```
Test accounts: `customer1@example.test` and `staff@example.test`, both with password `Demo-Only-Riverside-2026!`. Local testing only; remove these accounts before real use. These addresses cannot receive real Gmail messages. Use a separate verified mailbox you control to demonstrate actual SMTP.

```cmd
caddy trust
```
```cmd
caddy run --config Caddyfile --adapter caddyfile
```
Keep Caddy running. In a second activated terminal at repository root:

```cmd
python -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --browser.serverAddress localhost --browser.serverPort 8443 --server.headless true
```
Open `https://localhost:8443` manually. HTTP 400 can indicate an HTTP request sent to the TLS port. 502 means check Streamlit; connection refused means check Caddy. Certificate warnings require trusting the local CA; do not disable certificate checks. If Caddy is not on PATH, invoke its installed executable directly.

## Evaluation results

- Date: 2 December 2026
- Accuracy: 20/20 (100%)
- Estimated cost per run: USD 0.000218
- Estimated cost per 1,000 requests: USD 0.22
- Average model-using run: 4.17 seconds
- Observed privacy leaks: 0
- Model errors: 0

The agent was refined using the same evaluation cases. These results are not an independent holdout evaluation.

## Evaluation

Use a real configured model and verified token prices (`LLM_PRICE_INPUT_USD_PER_1M`, `LLM_PRICE_OUTPUT_USD_PER_1M`). SMTP is simulated and orders are synthetic; the actual agent graph runs. The lecturer's questions are retained. See [evaluation report](docs/EVAL_REPORT.md).

```cmd
python evaluation/eval.py
```

## Design and evidence

[Architecture, workflows, limitations and privacy](docs/ARCHITECTURE.md) Â· [Lecturer requirements](docs/SUBMISSION_INSTRUCTIONS.md)

![Login](docs/screenshots/login.jpeg)
![Customer](docs/screenshots/customer.jpeg)
![Staff](docs/screenshots/staff.jpeg)

Screenshots must be captured with synthetic accounts, no secrets or personal email. Source credit: lecturer's original support desk starter code, evaluation questions, reporting and redaction examples; student integration with AI assistance. Confirm permission/license for original materials before public release. License: MIT for student-owned original contributions only. Lecturer-provided and third-party materials are excluded. See [LICENSE](LICENSE).
