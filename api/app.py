"""
Oracle AI Query Assistant — FastAPI App
Run with: python -m uvicorn api.app:app --reload
Docs at:  http://localhost:8000/docs
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import os

from oracle.schema_registry import SchemaRegistry
from oracle.executor import MockOracleExecutor
from ai.sql_generator import SQLGenerator, ProviderConfig


# ── Pydantic models ───────────────────────────────────────────

class QueryRequest(BaseModel):
    question:     str
    table_hints:  Optional[list[str]] = None

class ExecuteRequest(BaseModel):
    sql:    str
    role:   str = "ANALYST"
    limit:  int = 100


# ── Lifespan ──────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🤖 Oracle AI Query Assistant starting...")

    registry = SchemaRegistry()

    # Try real providers from env, fall back to mock
    azure_cfg  = None
    openai_cfg = None
    use_mock   = True

    if os.getenv("AZURE_OPENAI_KEY") and os.getenv("AZURE_OPENAI_ENDPOINT"):
        azure_cfg = ProviderConfig(
            name="azure_openai",
            api_key=os.getenv("AZURE_OPENAI_KEY"),
            model=os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o"),
            endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
        )
        use_mock = False
        print("  Azure OpenAI configured")

    if os.getenv("OPENAI_API_KEY"):
        openai_cfg = ProviderConfig(
            name="openai",
            api_key=os.getenv("OPENAI_API_KEY"),
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        )
        use_mock = False
        print("  OpenAI fallback configured")

    if use_mock:
        print("  No API keys found — using mock AI provider")

    app.state.generator = SQLGenerator(
        registry=registry,
        azure_config=azure_cfg,
        openai_config=openai_cfg,
        use_mock=use_mock,
    )
    app.state.executor = MockOracleExecutor()
    app.state.registry = registry

    print(f"  Schema: {len(registry.get_all_tables())} tables loaded")
    print("✅ Ready — docs at http://localhost:8000/docs")
    yield
    print("👋 Shutting down...")


# ── App ───────────────────────────────────────────────────────

app = FastAPI(
    title="Oracle AI Query Assistant",
    description="""
## 🤖 Oracle AI Query Assistant

Ask Oracle DB questions in plain English.
Azure OpenAI generates the SQL, the Oracle Data Gateway executes it safely.

### How to use
1. **POST /query** — send a natural language question, get back SQL + explanation
2. **POST /execute** — execute SQL and get results (with PII masking by role)
3. **GET /schema** — browse the Oracle schema the AI knows about

### Demo flow
```
POST /query  {"question": "Show me all employees in India"}
→ Returns SQL

POST /execute {"sql": "SELECT ...", "role": "ANALYST"}
→ Returns masked results
```
    """,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ── Endpoints ─────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def root():
    return {
        "system":  "Oracle AI Query Assistant",
        "status":  "active",
        "docs":    "/docs",
        "endpoints": {
            "query":   "POST /query — natural language → SQL",
            "execute": "POST /execute — run SQL, get results",
            "schema":  "GET /schema — browse Oracle tables",
            "history": "GET /history — recent queries",
        },
    }


@app.post("/query", tags=["Query"])
def generate_query(body: QueryRequest):
    """
    Convert a natural language question to Oracle SQL.
    Returns the SQL and an explanation — does NOT execute.
    """
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    result = app.state.generator.generate(
        question=body.question,
        table_hints=body.table_hints,
    )
    return {
        "question":      result.question,
        "sql":           result.sql,
        "explanation":   result.explanation,
        "tables_used":   result.tables_used,
        "confidence":    result.confidence,
        "warnings":      result.warnings,
        "provider":      result.provider_used,
        "model":         result.model,
        "tokens_used":   result.tokens_used,
        "generated_at":  result.generated_at.isoformat(),
    }


@app.post("/execute", tags=["Execute"])
def execute_query(body: ExecuteRequest):
    """
    Execute Oracle SQL and return results.
    PII fields are masked based on the role parameter.

    Roles: ADMIN (no masking) | MANAGER | ANALYST | READONLY (most masking)
    """
    sql = body.sql.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="SQL cannot be empty")

    # Only allow SELECT
    if not re.match(r'^\s*SELECT\b', sql, re.IGNORECASE):
        raise HTTPException(status_code=403, detail={
            "error": "ONLY_SELECT_ALLOWED",
            "message": "Only SELECT statements are permitted",
        })

    result = app.state.executor.execute(sql=sql, role=body.role, limit=body.limit)

    if result.error:
        raise HTTPException(status_code=400, detail={
            "error":   "EXECUTION_ERROR",
            "message": result.error,
        })

    return {
        "row_count":     result.row_count,
        "columns":       result.columns,
        "masked_fields": result.masked_fields,
        "truncated":     result.truncated,
        "execution_ms":  result.execution_ms,
        "role":          body.role,
        "rows":          result.rows,
    }


@app.post("/ask", tags=["Query"])
def ask_and_execute(body: QueryRequest, role: str = "ANALYST"):
    """
    One-shot: natural language → SQL → execute → results.
    Combines /query and /execute in a single call.
    """
    gen = app.state.generator.generate(
        question=body.question,
        table_hints=body.table_hints,
    )
    if gen.sql.startswith("--"):
        raise HTTPException(status_code=400, detail="Could not generate valid SQL")

    exec_result = app.state.executor.execute(sql=gen.sql, role=role)

    return {
        "question":      gen.question,
        "sql":           gen.sql,
        "explanation":   gen.explanation,
        "warnings":      gen.warnings,
        "confidence":    gen.confidence,
        "role":          role,
        "row_count":     exec_result.row_count,
        "masked_fields": exec_result.masked_fields,
        "execution_ms":  exec_result.execution_ms,
        "rows":          exec_result.rows,
    }


@app.get("/schema", tags=["Schema"])
def get_schema():
    """Browse all Oracle tables the AI assistant knows about."""
    return {
        "tables": app.state.registry.get_schema_summary(),
        "total":  len(app.state.registry.get_all_tables()),
    }


@app.get("/schema/{table_name}", tags=["Schema"])
def get_table_schema(table_name: str):
    """Get full DDL and sample data for a specific table."""
    table = app.state.registry.get_table(table_name.upper())
    if not table:
        raise HTTPException(status_code=404, detail={"error": "TABLE_NOT_FOUND", "table": table_name})
    return {
        "table":       table.name,
        "description": table.description,
        "ddl":         table.to_prompt_text(),
        "columns": [
            {
                "name":        c.name,
                "type":        c.data_type,
                "nullable":    c.nullable,
                "description": c.description,
                "is_pk":       c.is_pk,
                "is_fk":       c.is_fk,
                "fk_table":    c.fk_table,
            }
            for c in table.columns
        ],
        "sample_rows": table.sample_rows,
    }


@app.get("/history", tags=["Query"])
def get_history(limit: int = 20):
    """Return recent query history."""
    history = app.state.generator.get_history()[:limit]
    return {
        "total": len(history),
        "queries": [
            {
                "question":    h.question,
                "sql":         h.sql,
                "confidence":  h.confidence,
                "provider":    h.provider_used,
                "generated_at":h.generated_at.isoformat(),
            }
            for h in history
        ],
    }


import re
