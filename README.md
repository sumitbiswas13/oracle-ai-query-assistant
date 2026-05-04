# 🤖 Oracle AI Query Assistant

> Ask Oracle DB questions in plain English. Azure OpenAI generates the SQL, the Oracle Data Gateway executes it safely, and sensitive fields are masked by role. The first open source project combining Azure OpenAI + Oracle + a self-healing security gateway.

![Python](https://img.shields.io/badge/Python-3.10+-blue?style=flat-square&logo=python)
![Azure OpenAI](https://img.shields.io/badge/Azure_OpenAI-GPT--4o-blue?style=flat-square&logo=microsoftazure)
![Oracle](https://img.shields.io/badge/Oracle-DB-red?style=flat-square&logo=oracle)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green?style=flat-square&logo=fastapi)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

---

## 🎯 What it does

Type a question in plain English. The assistant generates Oracle SQL, shows it to you for review, and optionally executes it through the Oracle Data Gateway — with PII masking, audit logging, and SQL injection prevention built in.

**Example:**
> *"Show me all employees in India earning more than 1.5M INR"*

Generates:
```sql
SELECT e.EMPLOYEE_ID, e.FIRST_NAME, e.LAST_NAME, e.BASE_SALARY
FROM GPS_EMPLOYEES e
JOIN GPS_OFFICES o ON e.OFFICE_ID = o.OFFICE_ID
WHERE o.COUNTRY_CODE = 'IN'
AND e.BASE_SALARY > 1500000
AND e.ACTIVE = 1
ORDER BY e.BASE_SALARY DESC
FETCH FIRST 100 ROWS ONLY
```

---

## 🏗️ Architecture

```
User question (plain English)
       ↓
Schema injector — builds system prompt with Oracle DDL
       ↓
Azure OpenAI GPT-4o (primary) / OpenAI (fallback)
       ↓
Generated SQL — shown to user for review
       ↓ (on execute)
Oracle Data Gateway — JWT auth, SQL injection filter, PII masking
       ↓
Oracle DB — GPS_EMPLOYEES, GPS_PAYSLIPS, GPS_PAYROLL_RUNS etc.
```

---

## 🚀 Quick start

**1. Install dependencies**
```bash
pip install -r requirements.txt
```

**2. Run the demo (no API keys needed)**
```bash
python demo/demo_phase1.py
```

**3. Connect real Azure OpenAI**
```bash
cp .env.example .env
# Add AZURE_OPENAI_KEY, AZURE_OPENAI_ENDPOINT, OPENAI_API_KEY
```

---

## 🔑 AI providers

| Provider | Usage | Config |
|----------|-------|--------|
| Azure OpenAI GPT-4o | Primary | AZURE_OPENAI_KEY + AZURE_OPENAI_ENDPOINT |
| OpenAI GPT-4o | Fallback | OPENAI_API_KEY |
| Mock provider | Demo | No keys needed |

---

## 🗂️ Project structure

```
oracle-ai-query-assistant/
├── ai/
│   └── sql_generator.py      # Azure OpenAI + OpenAI + mock providers
├── oracle/
│   └── schema_registry.py    # Oracle DDL definitions for prompt injection
├── api/                      # FastAPI layer (Phase 2)
├── gateway/                  # Oracle Data Gateway integration (Phase 2)
├── ui/                       # Chat interface (Phase 3)
├── demo/
│   └── demo_phase1.py        # Phase 1 demo
└── requirements.txt
```

---

## 🗺️ Roadmap

| Phase | Status | Description |
|-------|--------|-------------|
| 1 | Complete | AI provider layer + schema injector + SQL generator |
| 2 | Next | FastAPI layer + Oracle execution via gateway |
| 3 | Planned | Chat UI + query history |
| 4 | Planned | README + demo data |

---

## 🔗 Related projects

- [Oracle Data Gateway](https://github.com/sumitbiswas13/oracle-data-gateway) — the security layer this project integrates with
- [Kronos Oracle Global Payroll System](https://github.com/sumitbiswas13/kronos-oracle-global-payroll-system) — the Oracle schema being queried

---

## 📄 License

MIT
