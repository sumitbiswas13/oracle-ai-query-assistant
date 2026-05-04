"""
AI Provider Layer
Azure OpenAI (GPT-4o) primary — OpenAI direct fallback.
Generates Oracle SQL from natural language questions
with full schema awareness via system prompt injection.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from oracle.schema_registry import SchemaRegistry


# ── Response models ───────────────────────────────────────────

@dataclass
class SQLGenerationResult:
    """Result of a natural language → SQL generation."""
    question:        str
    sql:             str
    explanation:     str               # Plain English explanation of what the SQL does
    tables_used:     list[str]
    confidence:      str               # HIGH | MEDIUM | LOW
    warnings:        list[str]         # e.g. "Query may return sensitive salary data"
    provider_used:   str               # azure_openai | openai
    model:           str
    tokens_used:     int = 0
    generated_at:    datetime = field(default_factory=datetime.utcnow)
    raw_response:    Optional[str] = None


@dataclass
class ProviderConfig:
    """Configuration for an AI provider."""
    name:         str
    api_key:      str
    model:        str
    endpoint:     Optional[str] = None   # Azure endpoint URL
    api_version:  Optional[str] = None   # Azure API version
    max_tokens:   int = 1000
    temperature:  float = 0.0            # 0 = deterministic SQL


# ── System prompt builder ─────────────────────────────────────

SYSTEM_PROMPT_TEMPLATE = """You are an expert Oracle SQL assistant for the GlobalPay payroll system.
Your job is to convert natural language questions into correct, safe Oracle SQL queries.

ORACLE SCHEMA:
{schema}

RULES:
1. Generate only SELECT statements — never INSERT, UPDATE, DELETE, DROP, or DDL.
2. Use exact column and table names from the schema above.
3. Always qualify column names with table aliases when joining.
4. Use Oracle SQL syntax (FETCH FIRST N ROWS ONLY, NVL, TO_DATE, SYSDATE etc).
5. For salary/pay data, note in warnings that sensitive data will be returned.
6. If the question cannot be answered with the schema, say so clearly.
7. Default to FETCH FIRST 100 ROWS ONLY unless the user specifies a limit.

COUNTRY CODES: US=United States, GB=United Kingdom, IN=India, AU=Australia
EMPLOYEE TYPES: FULLTIME, HOURLY, PARTTIME, CONTRACT, INTERN

Respond ONLY with valid JSON in this exact format:
{{
  "sql": "SELECT ...",
  "explanation": "This query ...",
  "tables_used": ["TABLE1", "TABLE2"],
  "confidence": "HIGH",
  "warnings": []
}}"""


class SchemaInjector:
    """Builds the system prompt with Oracle schema injected."""

    def __init__(self, registry: SchemaRegistry):
        self._registry = registry

    def build_system_prompt(self, table_names: list[str] = None) -> str:
        schema_text = self._registry.to_prompt_schema(table_names)
        return SYSTEM_PROMPT_TEMPLATE.format(schema=schema_text)

    def detect_relevant_tables(self, question: str) -> list[str]:
        """Guess which tables are relevant to include in the prompt."""
        q = question.lower()
        relevant = []
        keywords = {
            "GPS_EMPLOYEES":     ["employee", "staff", "worker", "hire", "salary", "fulltime", "hourly", "name", "email"],
            "GPS_OFFICES":       ["office", "country", "location", "us", "uk", "india", "australia"],
            "GPS_PAYSLIPS":      ["payslip", "pay slip", "gross", "net", "take-home", "paycheck"],
            "GPS_PAYROLL_RUNS":  ["payroll run", "pay run", "period", "total payroll"],
            "GPS_TAX_RULES":     ["tax", "bracket", "rate", "income tax", "fica", "medicare"],
            "GPS_LEAVE_BALANCES":["leave", "holiday", "pto", "sick", "annual leave", "days off"],
        }
        for table, words in keywords.items():
            if any(w in q for w in words):
                relevant.append(table)
        return relevant or list(keywords.keys())


# ── AI providers ──────────────────────────────────────────────

class AzureOpenAIProvider:
    """Azure OpenAI GPT-4o provider."""

    def __init__(self, config: ProviderConfig):
        self._config = config

    def generate(self, system_prompt: str, user_question: str) -> dict:
        try:
            import httpx
            url = (
                f"{self._config.endpoint}/openai/deployments/"
                f"{self._config.model}/chat/completions"
                f"?api-version={self._config.api_version or '2024-02-01'}"
            )
            headers = {
                "Content-Type":  "application/json",
                "api-key":       self._config.api_key,
            }
            payload = {
                "messages": [
                    {"role": "system",  "content": system_prompt},
                    {"role": "user",    "content": user_question},
                ],
                "max_tokens":  self._config.max_tokens,
                "temperature": self._config.temperature,
            }
            resp = httpx.post(url, headers=headers, json=payload, timeout=30)
            resp.raise_for_status()
            data   = resp.json()
            text   = data["choices"][0]["message"]["content"]
            tokens = data.get("usage", {}).get("total_tokens", 0)
            return {"text": text, "tokens": tokens, "provider": "azure_openai", "model": self._config.model}
        except Exception as e:
            raise RuntimeError(f"Azure OpenAI error: {e}")


class OpenAIProvider:
    """OpenAI direct provider — used as fallback."""

    def __init__(self, config: ProviderConfig):
        self._config = config

    def generate(self, system_prompt: str, user_question: str) -> dict:
        try:
            import httpx
            headers = {
                "Content-Type":  "application/json",
                "Authorization": f"Bearer {self._config.api_key}",
            }
            payload = {
                "model": self._config.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_question},
                ],
                "max_tokens":  self._config.max_tokens,
                "temperature": self._config.temperature,
            }
            resp = httpx.post("https://api.openai.com/v1/chat/completions",
                              headers=headers, json=payload, timeout=30)
            resp.raise_for_status()
            data   = resp.json()
            text   = data["choices"][0]["message"]["content"]
            tokens = data.get("usage", {}).get("total_tokens", 0)
            return {"text": text, "tokens": tokens, "provider": "openai", "model": self._config.model}
        except Exception as e:
            raise RuntimeError(f"OpenAI error: {e}")


class MockAIProvider:
    """
    Mock provider for demo — generates realistic SQL without a real API key.
    Swap for AzureOpenAIProvider/OpenAIProvider with real keys.
    """

    MOCK_RESPONSES = {
        "employees": {
            "sql": "SELECT e.EMPLOYEE_ID, e.FIRST_NAME, e.LAST_NAME, e.TYPE_CODE, e.BASE_SALARY, e.CURRENCY_CODE, o.COUNTRY_CODE\nFROM GPS_EMPLOYEES e\nJOIN GPS_OFFICES o ON e.OFFICE_ID = o.OFFICE_ID\nWHERE e.ACTIVE = 1\nORDER BY e.LAST_NAME\nFETCH FIRST 100 ROWS ONLY",
            "explanation": "Retrieves all active employees with their office country. Joins GPS_EMPLOYEES with GPS_OFFICES to include country information.",
            "tables_used": ["GPS_EMPLOYEES","GPS_OFFICES"],
            "confidence": "HIGH",
            "warnings": ["Query returns salary data — will be masked based on your role"],
        },
        "india": {
            "sql": "SELECT e.EMPLOYEE_ID, e.FIRST_NAME, e.LAST_NAME, e.BASE_SALARY, e.CURRENCY_CODE\nFROM GPS_EMPLOYEES e\nJOIN GPS_OFFICES o ON e.OFFICE_ID = o.OFFICE_ID\nWHERE o.COUNTRY_CODE = 'IN'\nAND e.ACTIVE = 1\nORDER BY e.BASE_SALARY DESC\nFETCH FIRST 100 ROWS ONLY",
            "explanation": "Retrieves all active employees in India (country code IN), ordered by salary descending.",
            "tables_used": ["GPS_EMPLOYEES","GPS_OFFICES"],
            "confidence": "HIGH",
            "warnings": ["Query returns salary data — will be masked based on your role"],
        },
        "payroll": {
            "sql": "SELECT r.RUN_ID, o.OFFICE_NAME, o.COUNTRY_CODE, r.PAY_PERIOD_START, r.PAY_PERIOD_END, r.TOTAL_GROSS, r.TOTAL_NET, r.CURRENCY_CODE, r.STATUS\nFROM GPS_PAYROLL_RUNS r\nJOIN GPS_OFFICES o ON r.OFFICE_ID = o.OFFICE_ID\nWHERE r.STATUS = 'COMPLETE'\nORDER BY r.PAY_PERIOD_END DESC\nFETCH FIRST 50 ROWS ONLY",
            "explanation": "Shows all completed payroll runs with office details, ordered by most recent period first.",
            "tables_used": ["GPS_PAYROLL_RUNS","GPS_OFFICES"],
            "confidence": "HIGH",
            "warnings": ["Query returns aggregate payroll totals"],
        },
        "leave": {
            "sql": "SELECT e.FIRST_NAME, e.LAST_NAME, l.LEAVE_CODE, l.ENTITLED_DAYS, l.TAKEN_DAYS, l.PENDING_DAYS,\n       (l.ENTITLED_DAYS - l.TAKEN_DAYS - l.PENDING_DAYS) AS REMAINING_DAYS\nFROM GPS_LEAVE_BALANCES l\nJOIN GPS_EMPLOYEES e ON l.EMPLOYEE_ID = e.EMPLOYEE_ID\nWHERE l.YEAR = EXTRACT(YEAR FROM SYSDATE)\nORDER BY e.LAST_NAME, l.LEAVE_CODE\nFETCH FIRST 100 ROWS ONLY",
            "explanation": "Shows current year leave balances for all employees, including remaining days calculated as entitled minus taken minus pending.",
            "tables_used": ["GPS_LEAVE_BALANCES","GPS_EMPLOYEES"],
            "confidence": "HIGH",
            "warnings": [],
        },
        "tax": {
            "sql": "SELECT COUNTRY_CODE, TAX_TYPE, TAX_NAME, EMPLOYEE_RATE * 100 AS EMPLOYEE_PCT, EMPLOYER_RATE * 100 AS EMPLOYER_PCT, INCOME_FROM, NVL(TO_CHAR(INCOME_TO),'No limit') AS INCOME_TO\nFROM GPS_TAX_RULES\nORDER BY COUNTRY_CODE, INCOME_FROM\nFETCH FIRST 100 ROWS ONLY",
            "explanation": "Shows all tax rules by country, with rates expressed as percentages. Uses NVL to show 'No limit' for the highest bracket.",
            "tables_used": ["GPS_TAX_RULES"],
            "confidence": "HIGH",
            "warnings": [],
        },
        "salary": {
            "sql": "SELECT o.COUNTRY_CODE, e.TYPE_CODE,\n       COUNT(*) AS HEADCOUNT,\n       ROUND(AVG(e.BASE_SALARY), 2) AS AVG_SALARY,\n       MIN(e.BASE_SALARY) AS MIN_SALARY,\n       MAX(e.BASE_SALARY) AS MAX_SALARY,\n       e.CURRENCY_CODE\nFROM GPS_EMPLOYEES e\nJOIN GPS_OFFICES o ON e.OFFICE_ID = o.OFFICE_ID\nWHERE e.ACTIVE = 1 AND e.BASE_SALARY IS NOT NULL\nGROUP BY o.COUNTRY_CODE, e.TYPE_CODE, e.CURRENCY_CODE\nORDER BY o.COUNTRY_CODE, e.TYPE_CODE",
            "explanation": "Aggregates headcount and salary statistics by country and employee type. Only includes active salaried employees.",
            "tables_used": ["GPS_EMPLOYEES","GPS_OFFICES"],
            "confidence": "HIGH",
            "warnings": ["Returns salary statistics — will be masked based on your role"],
        },
        "default": {
            "sql": "SELECT e.EMPLOYEE_ID, e.FIRST_NAME, e.LAST_NAME, e.TYPE_CODE, o.COUNTRY_CODE\nFROM GPS_EMPLOYEES e\nJOIN GPS_OFFICES o ON e.OFFICE_ID = o.OFFICE_ID\nWHERE e.ACTIVE = 1\nFETCH FIRST 10 ROWS ONLY",
            "explanation": "General employee listing with country information. Showing first 10 active employees.",
            "tables_used": ["GPS_EMPLOYEES","GPS_OFFICES"],
            "confidence": "MEDIUM",
            "warnings": [],
        },
    }

    def generate(self, system_prompt: str, user_question: str) -> dict:
        q = user_question.lower()
        key = "default"
        if any(w in q for w in ["india", "in ", "bangalore", "mumbai"]):  key = "india"
        elif any(w in q for w in ["payroll run", "pay run", "total payroll"]): key = "payroll"
        elif any(w in q for w in ["leave", "holiday", "pto", "days off"]):     key = "leave"
        elif any(w in q for w in ["tax", "bracket", "rate"]):                  key = "tax"
        elif any(w in q for w in ["salary", "compensation", "earning", "average pay"]): key = "salary"
        elif any(w in q for w in ["employee", "staff", "worker", "all emp"]):  key = "employees"

        mock = self.MOCK_RESPONSES[key]
        return {
            "text":     json.dumps(mock),
            "tokens":   len(system_prompt.split()) + len(user_question.split()),
            "provider": "mock",
            "model":    "mock-gpt-4o",
        }


# ── SQL Generator — orchestrates everything ───────────────────

class SQLGenerator:
    """
    Orchestrates: question → schema injection → AI call → parsed SQL.
    Azure OpenAI primary, OpenAI fallback, mock for demo.
    """

    def __init__(
        self,
        registry: SchemaRegistry,
        azure_config: Optional[ProviderConfig] = None,
        openai_config: Optional[ProviderConfig] = None,
        use_mock: bool = True,
    ):
        self._injector = SchemaInjector(registry)
        self._azure    = AzureOpenAIProvider(azure_config) if azure_config else None
        self._openai   = OpenAIProvider(openai_config)     if openai_config else None
        self._mock     = MockAIProvider()
        self._use_mock = use_mock
        self._history: list[SQLGenerationResult] = []

    def generate(self, question: str, table_hints: list[str] = None) -> SQLGenerationResult:
        """Generate Oracle SQL from a natural language question."""
        relevant_tables  = table_hints or self._injector.detect_relevant_tables(question)
        system_prompt    = self._injector.build_system_prompt(relevant_tables)

        raw = self._call_provider(system_prompt, question)
        parsed = self._parse_response(raw["text"])

        result = SQLGenerationResult(
            question=question,
            sql=parsed.get("sql", "-- Could not generate SQL"),
            explanation=parsed.get("explanation", ""),
            tables_used=parsed.get("tables_used", []),
            confidence=parsed.get("confidence", "LOW"),
            warnings=parsed.get("warnings", []),
            provider_used=raw["provider"],
            model=raw["model"],
            tokens_used=raw.get("tokens", 0),
            raw_response=raw["text"],
        )
        self._history.append(result)
        return result

    def get_history(self) -> list[SQLGenerationResult]:
        return list(reversed(self._history))

    def _call_provider(self, system_prompt: str, question: str) -> dict:
        if self._use_mock:
            return self._mock.generate(system_prompt, question)
        if self._azure:
            try:
                return self._azure.generate(system_prompt, question)
            except Exception as e:
                print(f"  Azure OpenAI failed ({e}) — falling back to OpenAI")
        if self._openai:
            return self._openai.generate(system_prompt, question)
        return self._mock.generate(system_prompt, question)

    def _parse_response(self, text: str) -> dict:
        try:
            clean = re.sub(r"```(?:json)?|```", "", text).strip()
            return json.loads(clean)
        except Exception:
            sql_match = re.search(r"SELECT\s.+", text, re.DOTALL | re.IGNORECASE)
            return {
                "sql":         sql_match.group(0).strip() if sql_match else "-- Parse error",
                "explanation": text[:200],
                "tables_used": [],
                "confidence":  "LOW",
                "warnings":    ["Response parsing failed — review SQL carefully"],
            }
