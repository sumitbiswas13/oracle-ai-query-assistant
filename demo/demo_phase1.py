"""
Oracle AI Query Assistant — Phase 1 Demo
AI provider layer + schema injector + SQL generator.
Run with: python demo/demo_phase1.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oracle.schema_registry import SchemaRegistry
from ai.sql_generator import SQLGenerator

registry  = SchemaRegistry()
generator = SQLGenerator(registry, use_mock=True)

print("=" * 65)
print("  Oracle AI Query Assistant — Phase 1")
print("  Natural Language → Oracle SQL")
print("=" * 65)

print(f"\n📋 Schema loaded: {len(registry.get_all_tables())} tables\n")
for t in registry.get_schema_summary():
    print(f"  {t['table']:<28} {t['columns']} columns  — {t['description'][:40]}")

QUESTIONS = [
    "Show me all employees in India",
    "What is the average salary by country and employee type?",
    "Show me all completed payroll runs with total amounts",
    "How many days of annual leave does each employee have left this year?",
    "What are the tax rates for the United States?",
]

print(f"\n{'='*65}")
print("  GENERATING SQL FROM NATURAL LANGUAGE")
print(f"{'='*65}")

for question in QUESTIONS:
    print(f"\n💬 Question: {question}\n")
    result = generator.generate(question)

    print(f"  Provider   : {result.provider_used} ({result.model})")
    print(f"  Tables     : {', '.join(result.tables_used)}")
    print(f"  Confidence : {result.confidence}")
    if result.warnings:
        for w in result.warnings:
            print(f"  ⚠️  Warning  : {w}")
    print(f"\n  Generated SQL:\n")
    for line in result.sql.split('\n'):
        print(f"  {line}")
    print(f"\n  Explanation: {result.explanation[:100]}")
    print(f"  {'─'*60}")

print(f"\n📊 SCHEMA INJECTION DEMO\n")
injector_demo = generator._injector
tables = injector_demo.detect_relevant_tables("show me employees in India with their salaries")
print(f"  Question: 'show me employees in India with their salaries'")
print(f"  Detected relevant tables: {tables}")

prompt = injector_demo.build_system_prompt(tables[:2])
lines  = prompt.split('\n')
print(f"\n  System prompt preview (first 15 lines):")
for line in lines[:15]:
    print(f"    {line}")
print(f"    ... ({len(lines)} total lines)")

print(f"\n✅ Phase 1 complete — AI provider + schema injector + SQL generator ready.")
print(f"   Next: Phase 2 — FastAPI layer + Oracle execution via gateway\n")
