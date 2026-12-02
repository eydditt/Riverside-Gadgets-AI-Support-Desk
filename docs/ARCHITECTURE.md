# Architecture

```mermaid
flowchart LR
 Browser -->|HTTPS/WSS| Caddy -->|loopback HTTP| Streamlit
 Streamlit --> Auth[Authentication and RBAC] --> DB[(PostgreSQL)]
 Streamlit --> Service[Ticket/workflow services] --> DB
 Service --> Graph[LangGraph] --> Model[Cloud model]
 Graph --> Gmail[Gmail SMTP]
 Graph --> DB
```

```mermaid
flowchart TD
 START --> Screen{Input screen}
 Screen -->|Invalid| Block --> END
 Screen -->|Instruction override| Review
 Screen -->|Accepted| Triage --> Lookup --> Route{Response channel}
 Route -->|Informational| Chat --> END
 Route -->|Formal| Policy --> Draft --> Risk{Risk check}
 Risk -->|Complaint without refund or legal threat| Ack --> Review
 Risk -->|Risk| Review
 Risk -->|Low risk| Send --> END
 Review -->|Approve or edit| Send
 Review -->|Reject| Escalate --> END
```

| Route | Rule |
|---|---|
| Chat | Informational shipping, account and general questions; verified order facts inserted locally |
| Automatic email | Existing policy/risk checks permit sending |
| Acknowledgment | Complaint or delivery dispute without refund/legal concerns; staff follow-up |
| Staff | Legal, injection indicators, disputed-delivery refund, missing verified refund order, excessive refund amount, absent policy, model failure or other risk |
| Blocked | Empty, excessively long or obvious repetitive input |

Backend holds the graph, authentication, account management, database connection, ticket service, checkpoint manager and policy data; frontend entry point loads the Streamlit interface from backend; evaluation contains synthetic fixtures and report scripts. The frontend/backend split is logical, not a separately deployed API.

## Security, data and limits

Users and roles, login attempts, reset requests/tokens, verification tokens, sessions, signup codes/requests, deletion attempts, orders, support tickets and LangGraph checkpoint tables. Passwords use Argon2id; reset/session tokens are hashed; OTP codes are HMAC protected. Browser transport is TLS; local proxy-to-app transport is loopback HTTP. Database contents are not claimed encrypted at rest. Automated retention cleanup is not verified; records may persist until explicitly deleted. Bilingual privacy notice and customer-specific SQL lookup support data minimization and access control. Lecturer-supplied pattern-based redaction and order-reference masking are applied to model prompts; coverage is incomplete and must be tested. Verified tracking references are inserted locally, not sent to the model. Raw tracing disabled by default. No claim of full PDPA compliance. No payment execution, automatic team-lead notification, guaranteed email delivery or exactly-once SMTP. Failures require manual reconciliation. Authentication limits and input length checks exist; comprehensive prompt-injection/output validation and automatic model retries are not established. Evaluation may expose gaps rather than hide them. Future work: hardened input/output harness, privacy tokenization, retention, least-privilege DB roles, durable outbound email queue and automated security tests.
