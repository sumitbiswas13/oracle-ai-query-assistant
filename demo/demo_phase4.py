"""
Oracle AI Query Assistant — Full Pipeline Demo
Shows the complete flow: question → SQL → execute → masked results.
Run with: python demo/demo_phase4.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oracle.schema_registry import SchemaRegistry
from oracle.executor import MockOracleExecutor
from ai.sql_generator import SQLGenerator

registry  = SchemaRegistry()
executor  = MockOracleExecutor()
generator = SQLGenerator(registry, use_mock=True)

print("=" * 65)
print("  Oracle AI Query Assistant — Full Pipeline Demo")
print("  Question → SQL → Execute → Masked Results")
print("=" * 65)

SCENARIOS = [
    {
        "question": "Show me all employees in India",
        "role":     "ANALYST",
        "desc":     "Analyst querying India employees — salaries masked",
    },
    {
        "question": "Show me all employees in India",
        "role":     "ADMIN",
        "desc":     "Admin same query — salaries visible",
    },
    {
        "question": "Show me all completed payroll runs",
        "role":     "MANAGER",
        "desc":     "Manager viewing payroll runs",
    },
    {
        "question": "How many leave days does each employee have left this year?",
        "role":     "READONLY",
        "desc":     "Read-only user checking leave balances",
    },
    {
        "question": "What are the US tax rates?",
        "role":     "ANALYST",
        "desc":     "Analyst viewing tax rules — no sensitive data",
    },
]

for scenario in SCENARIOS:
    print(f"\n{'─'*65}")
    print(f"  {scenario['desc']}")
    print(f"{'─'*65}")
    print(f"  Question : {scenario['question']}")
    print(f"  Role     : {scenario['role']}\n")

    # Step 1 — generate SQL
    result = generator.generate(scenario["question"])
    print(f"  Generated SQL ({result.confidence} confidence):")
    for line in result.sql.split('\n'):
        print(f"    {line}")
    if result.warnings:
        for w in result.warnings:
            print(f"  ⚠️  {w}")

    # Step 2 — execute
    exec_result = executor.execute(result.sql, role=scenario["role"])

    if exec_result.error:
        print(f"  ❌ Error: {exec_result.error}")
        continue

    print(f"\n  Results ({exec_result.row_count} rows, {exec_result.execution_ms}ms):")
    if exec_result.masked_fields:
        print(f"  Masked  : {', '.join(exec_result.masked_fields)}")

    if exec_result.rows:
        # Print first 3 rows
        cols = exec_result.columns[:5]
        header = "  " + "  ".join(f"{c:<22}" for c in cols)
        print(f"\n{header}")
        print("  " + "─" * (len(header) - 2))
        for row in exec_result.rows[:3]:
            vals = [str(row.get(c, ""))[:22] for c in cols]
            print("  " + "  ".join(f"{v:<22}" for v in vals))
        if exec_result.row_count > 3:
            print(f"  ... {exec_result.row_count - 3} more rows")

print(f"\n{'='*65}")
print(f"  SECURITY DEMO — Blocked statements")
print(f"{'='*65}\n")

blocked = [
    "DROP TABLE GPS_EMPLOYEES",
    "DELETE FROM GPS_EMPLOYEES WHERE ACTIVE = 0",
    "SELECT * FROM GPS_EMPLOYEES; DROP TABLE GPS_PAYSLIPS",
]

for sql in blocked:
    import re
    if not re.match(r'^\s*SELECT\b', sql, re.IGNORECASE):
        print(f"  🛡️  BLOCKED: {sql[:50]}")
        print(f"       Reason: Only SELECT statements permitted\n")

print(f"\n✅ Phase 4 complete — Oracle AI Query Assistant fully built!")
print(f"""
  Start the API:  python -m uvicorn api.app:app --reload
  Open the UI:    open ui/index.html
  API docs:       http://localhost:8000/docs

  To use real Azure OpenAI:
  cp .env.example .env  →  add your keys  →  restart the API
""")
