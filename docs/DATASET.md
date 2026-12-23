# Dataset Design

Everything in this dataset is fictional. Brackenlane, its people, its products and its policies were
invented for this project. The policies are not legal or HR advice.

Status: design only. The PDFs are generated in Phase 4.

## Company

| Item | Value |
|---|---|
| Name | Brackenlane |
| Business | SaaS platform that monitors customer APIs and alerts teams when something breaks |
| Founded | 2018 |
| Size | 180 employees |
| Offices | Berlin (headquarters, 120 employees) and Lisbon (60 employees) |
| Customer plans | Starter, Business, Enterprise |
| Internal email domain | `brackenlane.example` |

Some rules differ between Berlin and Lisbon, so a correct answer sometimes depends on location.

### Departments

| Department | Headcount | Head |
|---|---:|---|
| Executive | 2 | Mara Lindqvist, CEO |
| Engineering | 72 | Tomás Avelar, CTO |
| Product | 17 | Samira Okafor |
| Customer Support | 26 | Joana Meireles |
| Sales | 29 | Henrik Dahl |
| People (HR) | 10 | Ines Hartwig |
| Finance | 8 | Pieter Claes |
| IT | 8 | Lotte Brandt |
| Security | 8 | Devraj Nair |

### Product architecture

The product has four main parts: a public API, a check service that calls customer endpoints, an
alert service that notifies customers, and a PostgreSQL database.

### Timeline

| Date | Event |
|---|---|
| 2018 | Company founded in Berlin |
| 2021 | Lisbon office opens |
| 2024-01-01 | First formal vacation policy takes effect |
| 2025-05-20 | Decision to migrate from MySQL to PostgreSQL |
| 2025-10 | Migration completed |
| 2026-01-01 | New vacation policy takes effect |
| 2026-03-17 | Incident INC-2026-014: a faulty deployment delays customer alerts |
| 2026-04-15 | New deployment guide takes effect, with staged rollout and a mandatory rollback step |

**Reference date:** the documents describe the company as of 2026-06-30. "Current" in a test
question means current on that date.

## Roles and permissions

| Role | `all` | `hr` | `engineering` | Visible PDFs |
|---|:---:|:---:|:---:|---:|
| Employee | yes | no | no | 17 |
| HR | yes | yes | no | 21 |
| Software Engineer | yes | no | yes | 24 |

Rules:

- Restricted documents are removed during retrieval, before any text reaches the LLM.
- A restricted document's title and existence are hidden too. The system answers "I could not find
  this in the documents available to you" and gives no hint that more exists.
- The same rules apply to citations, the document list, the PDF viewer, the Retrieval Inspector,
  caches and chat history.
- A document never names a document with stricter access. Related-document links are filtered by role.
- The role switcher simulates identity. The permission checks behind it are real.

## Documents

28 PDFs, each about 3 to 8 pages. Documents marked *superseded* stay in the knowledge base, because
handling old versions is part of the problem.

### Access: `all` (17)

| ID | Title | Version | Effective from | Content |
|---|---|---|---|---|
| HR-001 | Employee Handbook | 3.0 | 2026-01-01 | Working hours, conduct, benefits overview, links to detailed policies |
| HR-002 | Vacation Policy 2024 (*superseded*) | 1.0 | 2024-01-01 | Entitlement, carry-over, requests |
| HR-003 | Vacation Policy 2026 | 2.0 | 2026-01-01 | Entitlement by location, carry-over, requests |
| HR-004 | Remote Work Policy | 2.1 | 2026-02-01 | Remote days, working abroad, home office budget |
| HR-005 | Sick Leave Policy | 1.2 | 2025-01-01 | Reporting, certificates, differences by location |
| HR-006 | Parental Leave Policy | 1.1 | 2025-01-01 | Notice periods, return to work |
| HR-007 | Onboarding Guide | 2.0 | 2026-02-01 | First week, equipment, accounts, buddy program |
| HR-008 | Performance Review Guide | 1.3 | 2026-01-15 | Review cycle, rating scale, feedback |
| FIN-001 | Travel & Expense Policy 2024 (*superseded*) | 1.1 | 2024-03-01 | Travel booking, hotel and meal limits |
| FIN-002 | Travel & Expense Policy 2026 | 2.0 | 2026-02-01 | Travel booking, hotel and meal limits by city |
| IT-001 | IT Equipment & Support Guide | 1.4 | 2025-09-01 | Laptops, replacement, support channels |
| IT-002 | Access Request Guide | 1.2 | 2026-01-10 | How to request system access, approvals |
| SEC-001 | Information Security Policy | 2.0 | 2025-11-01 | Responsibilities, device rules, reporting incidents |
| SEC-002 | Password & Authentication Standard | 1.5 | 2026-01-10 | Passwords, multi-factor authentication (MFA) |
| SEC-003 | Data Classification Guide | 1.1 | 2025-11-01 | Data classes, customer API keys, customer logs |
| SEC-004 | AI Tools Usage Policy | 1.0 | 2026-03-01 | Approved AI tools, data that may be shared with them |
| SUP-001 | Customer Support SLA Guide | 2.2 | 2026-01-01 | Response times by plan and severity |

### Access: `hr` (4)

| ID | Title | Version | Effective from | Content |
|---|---|---|---|---|
| HR-101 | Compensation Bands 2026 | 1.0 | 2026-01-01 | Salary bands by role, level and location; on-call pay |
| HR-102 | Compensation Review Guide | 1.1 | 2026-01-15 | How salary changes are proposed and approved |
| HR-103 | Disciplinary Procedure | 1.0 | 2025-03-01 | Steps, documentation, appeals |
| HR-104 | Hiring Plan 2026 | 1.2 | 2026-04-01 | Open roles by team, timeline, budget |

### Access: `engineering` (7)

| ID | Title | Version | Effective from | Content |
|---|---|---|---|---|
| ENG-101 | System Architecture Overview | 2.3 | 2026-05-04 | Services, data flow, recovery targets (RTO, RPO) |
| ENG-102 | Development Environment Setup | 1.6 | 2026-02-16 | Local setup, common problems |
| ENG-103 | Deployment Guide 2025 (*superseded*) | 1.3 | 2025-02-01 | Release steps, approvals |
| ENG-104 | Deployment Guide 2026 | 2.0 | 2026-04-15 | Release steps, staged rollout, rollback |
| ENG-105 | Incident Response & On-call Procedure | 1.4 | 2026-04-20 | Severity levels, on-call rotation, escalation |
| ENG-106 | Incident Report INC-2026-014 | 1.0 | 2026-03-24 | Timeline, root cause, follow-up actions |
| ENG-107 | Decision Record: Database Migration | 1.0 | 2025-05-20 | Options, decision and consequences of moving to PostgreSQL |

### Superseded versions

| Old | Replaced by | Last valid day of the old version |
|---|---|---|
| HR-002 | HR-003 | 2025-12-31 |
| FIN-001 | FIN-002 | 2026-01-31 |
| ENG-103 | ENG-104 | 2026-04-14 |

## Metadata

Every PDF has one metadata record.

| Field | Example | Why we need it |
|---|---|---|
| `document_id` | `HR-003` | Stable key for citations and tests |
| `title` | `Vacation Policy 2026` | Shown in citations |
| `file_name` | `HR-003_vacation-policy-2026.pdf` | Links the record to the file |
| `source` | `pdf` | Leaves room for a second source later |
| `author` | `Ines Hartwig` | Shown in the document view |
| `department` | `People` | Filtering |
| `created_date` | `2025-11-10` | Document history |
| `last_updated_date` | `2025-12-05` | Shown in citations |
| `version` | `2.0` | Shown in citations |
| `status` | `active` or `superseded` | Prefer the current version |
| `effective_from`, `effective_to` | `2026-01-01`, empty | Decide which rule applies on a date |
| `supersedes` | `HR-002` | Connects versions |
| `locations` | `Berlin`, `Lisbon` | Rules that differ by office |
| `access` | `all`, `hr` or `engineering` | Role filter |
| `related_documents` | `HR-001` | Cross-references, filtered by role |

The example dates and authors show the format. Final values are set in Phase 4.

## How the PDFs will be produced

1. Facts such as limits, dates and amounts live in one list, the single source of truth.
2. Document text is written once and takes its numbers from that list.
3. A script turns the text into PDFs. Running it again gives the same content.
4. Automated checks confirm that each PDF has a metadata record and contains the expected facts.

This keeps numbers consistent across documents. Letting an LLM write each document freely would not.

## Separation from evaluation data

Test questions, reference answers and the list of deliberate difficulties live under `eval/`. They
are never indexed. The ingestion code will read PDFs from one explicit folder only, and a test will
check that nothing from `eval/` is in the index.

`tr_docs/` holds Turkish copies of the documentation, including a copy of `eval/`. It is never
indexed either.
