# 🤖 Oracle AI Query Assistant

> Ask Oracle DB questions in plain English. Azure OpenAI generates the SQL, you review it, the Oracle Data Gateway executes it safely with PII masking by role. The first open source project combining Azure OpenAI + Oracle DB + a self-healing security gateway.

![Python](https://img.shields.io/badge/Python-3.10+-blue?style=flat-square&logo=python)
![Azure OpenAI](https://img.shields.io/badge/Azure_OpenAI-GPT--4o-blue?style=flat-square&logo=microsoftazure)
![Oracle](https://img.shields.io/badge/Oracle-DB-red?style=flat-square&logo=oracle)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green?style=flat-square&logo=fastapi)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

---

## 🎯 What it does

Type a question in plain English. The assistant generates Oracle SQL with full schema awareness, shows it to you for review, and optionally executes it through the Oracle Data Gateway — with PII masking, audit logging, and SQL injection prevention built in.

**Example:**

> *"Show me all employees in India earning more than 1.5M INR"*

```sql
SELECT e.EMPLOYEE_ID, e.FIRST_NAME, e.LAST_NAME, e.BASE_SALARY, e.CURRENCY_CODE
FROM GPS_EMPLOYEES e
JOIN GPS_OFFICES o ON e.OFFICE_ID = o.OFFICE_ID
WHERE o.COUNTRY_CODE = 'IN'
AND e.BASE_SALARY > 1500000
AND e.ACTIVE = 1
ORDER BY e.BASE_SALARY DESC
FETCH FIRST 100 ROWS ONLY
```

ANALYST role sees salary bands. ADMIN sees exact figures.

---

## 🏗️ Architecture

```
User question (plain English)
       ↓
Schema injector — builds system prompt with Oracle DDL
       ↓
Azure OpenAI GPT-4o (primary) / OpenAI GPT-4o (fallback)
       ↓
Generated SQL — shown in chat UI for review
       ↓ (on execute)
Oracle Data Gateway — JWT auth, SQL injection filter, PII masking
       ↓
Oracle DB — GPS_EMPLOYEES, GPS_PAYSLIPS, GPS_PAYROLL_RUNS ...
       ↓
Results returned — fields masked based on role
```

---

## ✨ Key features

- Natural language to Oracle SQL — schema-aware, Oracle syntax (FETCH FIRST, NVL, SYSDATE)
- Azure OpenAI primary with automatic OpenAI fallback
- Schema injection — AI knows your exact table definitions and column names
- Review before execute — always see the SQL before it runs
- PII masking by role — ANALYST sees salary bands, ADMIN sees exact figures
- One-shot endpoint — /ask combines generation and execution in one call
- Query history — sidebar tracks recent questions
- Chat UI — Playfair Display + DM Mono, clean editorial aesthetic

---

## 🚀 Quick start

**1. Install dependencies**
```bash
pip install -r requirements.txt
```

**2. Run without API keys (mock mode)**
```bash
python demo/demo_phase1.py
```

**3. Start the API**
```bash
python -m uvicorn api.app:app --reload
```

**4. Open the chat UI**
```
Open ui/index.html in your browser
```

**5. Connect real Azure OpenAI**
```bash
cp .env.example .env
# Fill in AZURE_OPENAI_KEY, AZURE_OPENAI_ENDPOINT, OPENAI_API_KEY
```

---

## 🔑 Environment variables

```env
AZURE_OPENAI_KEY=your-azure-key
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
AZURE_OPENAI_DEPLOYMENT=gpt-4o
OPENAI_API_KEY=your-openai-key
```

If neither key is set, the mock provider runs automatically — no config needed for demos.

---

## 📡 API endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /query | Natural language to SQL (no execution) |
| POST | /execute | Execute SQL, returns masked results |
| POST | /ask | One-shot: question to SQL to execute |
| GET | /schema | List all Oracle tables |
| GET | /schema/{table} | Full DDL and columns for one table |
| GET | /history | Recent query history |

---

## 🔒 PII masking by role

| Field | ADMIN | MANAGER | ANALYST | READONLY |
|-------|-------|---------|---------|----------|
| BASE_SALARY | Exact | Exact | Range band | Range band |
| EMAIL | Real | Real | Masked hash | Masked hash |
| NET_PAY | Exact | Exact | Masked | Masked |
| KRONOS_ID | Visible | Visible | Visible | Masked |

---

## 🗂️ Project structure

```
oracle-ai-query-assistant/
├── ai/
│   └── sql_generator.py       # Azure OpenAI + OpenAI + mock providers
├── oracle/
│   ├── schema_registry.py     # Oracle DDL for prompt injection
│   └── executor.py            # Mock Oracle executor + PII masking
├── api/
│   └── app.py                 # FastAPI layer
├── ui/
│   └── index.html             # Self-contained chat UI
├── demo/
│   └── demo_phase1.py         # CLI demo — no API keys needed
└── requirements.txt
```

---

## 🗺️ Roadmap

| Phase | Status | Description |
|-------|--------|-------------|
| 1 | Complete | AI provider layer + schema injector + SQL generator |
| 2 | Complete | FastAPI layer + Oracle executor + PII masking |
| 3 | Complete | Chat UI + query history |
| 4 | Complete | Final README + demo data |

---

## 🔗 Related projects

- [oracle-data-gateway](https://github.com/sumitbiswas13/oracle-data-gateway) — the security layer all queries pass through
- [kronos-oracle-global-payroll-system](https://github.com/sumitbiswas13/kronos-oracle-global-payroll-system) — the Oracle schema being queried

---

## 📄 License

MIT
