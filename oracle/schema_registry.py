"""
Schema Registry
Holds Oracle table definitions used to build the AI system prompt.
The AI needs to know the schema to generate correct SQL.
In production, this is loaded live from Oracle's data dictionary.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ColumnDef:
    name:        str
    data_type:   str
    nullable:    bool = True
    description: str = ""
    is_pk:       bool = False
    is_fk:       bool = False
    fk_table:    Optional[str] = None


@dataclass
class TableDef:
    name:        str
    description: str
    columns:     list[ColumnDef] = field(default_factory=list)
    sample_rows: list[dict]      = field(default_factory=list)

    def to_prompt_text(self) -> str:
        """Render as SQL CREATE TABLE + comments for the AI prompt."""
        lines = [f"-- {self.description}", f"CREATE TABLE {self.name} ("]
        col_lines = []
        for c in self.columns:
            null = "NULL" if c.nullable else "NOT NULL"
            pk   = " PRIMARY KEY" if c.is_pk else ""
            fk   = f" -- FK → {c.fk_table}" if c.is_fk else ""
            desc = f" -- {c.description}" if c.description else ""
            col_lines.append(f"  {c.name:<25} {c.data_type:<20} {null}{pk}{fk}{desc}")
        lines.append(",\n".join(col_lines))
        lines.append(");")
        if self.sample_rows:
            lines.append(f"-- Sample data: {self.sample_rows[0]}")
        return "\n".join(lines)


# ── Oracle GPS schema ─────────────────────────────────────────
GPS_SCHEMA: list[TableDef] = [
    TableDef(
        name="GPS_EMPLOYEES",
        description="Employee master — all employees across all offices and countries",
        columns=[
            ColumnDef("EMPLOYEE_ID",   "NUMBER(10)",    False, "Unique employee ID",    is_pk=True),
            ColumnDef("EXTERNAL_ID",   "VARCHAR2(20)",  False, "External system ID"),
            ColumnDef("FIRST_NAME",    "VARCHAR2(100)", False, "First name"),
            ColumnDef("LAST_NAME",     "VARCHAR2(100)", False, "Last name"),
            ColumnDef("EMAIL",         "VARCHAR2(200)", False, "Work email address"),
            ColumnDef("TYPE_CODE",     "VARCHAR2(20)",  False, "FULLTIME|HOURLY|PARTTIME|CONTRACT|INTERN"),
            ColumnDef("OFFICE_ID",     "NUMBER(10)",    False, "Office FK",  is_fk=True, fk_table="GPS_OFFICES"),
            ColumnDef("BASE_SALARY",   "NUMBER(15,2)",  True,  "Annual salary (for salaried employees)"),
            ColumnDef("HOURLY_RATE",   "NUMBER(10,2)",  True,  "Hourly rate (for hourly employees)"),
            ColumnDef("CURRENCY_CODE", "VARCHAR2(3)",   False, "ISO currency: USD GBP INR AUD"),
            ColumnDef("HIRE_DATE",     "DATE",          False, "Date of hire"),
            ColumnDef("KRONOS_ID",     "VARCHAR2(20)",  True,  "Kronos UKG external ID"),
            ColumnDef("ACTIVE",        "NUMBER(1)",     False, "1=active 0=terminated"),
        ],
        sample_rows=[
            {"EMPLOYEE_ID":1,"FIRST_NAME":"James","LAST_NAME":"Carter","TYPE_CODE":"FULLTIME","CURRENCY_CODE":"USD","BASE_SALARY":95000},
            {"EMPLOYEE_ID":2,"FIRST_NAME":"Priya","LAST_NAME":"Sharma","TYPE_CODE":"FULLTIME","CURRENCY_CODE":"INR","BASE_SALARY":1800000},
        ],
    ),
    TableDef(
        name="GPS_OFFICES",
        description="Office locations — one row per company office",
        columns=[
            ColumnDef("OFFICE_ID",    "NUMBER(10)",    False, "Unique office ID", is_pk=True),
            ColumnDef("OFFICE_NAME",  "VARCHAR2(200)", False, "Full office name"),
            ColumnDef("COUNTRY_CODE", "VARCHAR2(2)",   False, "ISO country: US GB IN AU"),
            ColumnDef("TIMEZONE",     "VARCHAR2(50)",  False, "IANA timezone"),
            ColumnDef("CURRENCY_CODE","VARCHAR2(3)",   False, "Local currency"),
        ],
        sample_rows=[
            {"OFFICE_ID":1,"OFFICE_NAME":"Acme Corp — New York HQ","COUNTRY_CODE":"US"},
            {"OFFICE_ID":4,"OFFICE_NAME":"Acme Corp — Bangalore",  "COUNTRY_CODE":"IN"},
        ],
    ),
    TableDef(
        name="GPS_PAYSLIPS",
        description="Monthly payslips — one row per employee per pay period",
        columns=[
            ColumnDef("PAYSLIP_ID",   "NUMBER(10)",   False, "Unique payslip ID", is_pk=True),
            ColumnDef("RUN_ID",       "NUMBER(10)",   False, "Payroll run FK", is_fk=True, fk_table="GPS_PAYROLL_RUNS"),
            ColumnDef("EMPLOYEE_ID",  "NUMBER(10)",   False, "Employee FK",    is_fk=True, fk_table="GPS_EMPLOYEES"),
            ColumnDef("GROSS_PAY",    "NUMBER(15,2)", False, "Gross pay before deductions"),
            ColumnDef("NET_PAY",      "NUMBER(15,2)", False, "Take-home pay after all deductions"),
            ColumnDef("TOTAL_TAX",    "NUMBER(15,2)", False, "Total tax withheld"),
            ColumnDef("CURRENCY_CODE","VARCHAR2(3)",  False, "Pay currency"),
            ColumnDef("STATUS",       "VARCHAR2(20)", False, "GENERATED|APPROVED|PAID"),
        ],
        sample_rows=[
            {"PAYSLIP_ID":1,"EMPLOYEE_ID":1,"GROSS_PAY":3653.85,"NET_PAY":2639.34,"CURRENCY_CODE":"USD"},
        ],
    ),
    TableDef(
        name="GPS_PAYROLL_RUNS",
        description="Payroll run history — one row per office per pay period",
        columns=[
            ColumnDef("RUN_ID",           "NUMBER(10)", False, "Unique run ID", is_pk=True),
            ColumnDef("OFFICE_ID",        "NUMBER(10)", False, "Office FK", is_fk=True, fk_table="GPS_OFFICES"),
            ColumnDef("PAY_PERIOD_START", "DATE",       False, "Period start date"),
            ColumnDef("PAY_PERIOD_END",   "DATE",       False, "Period end date"),
            ColumnDef("PAY_DATE",         "DATE",       False, "Actual payment date"),
            ColumnDef("STATUS",           "VARCHAR2(20)",False, "PENDING|COMPLETE|FAILED"),
            ColumnDef("TOTAL_GROSS",      "NUMBER(15,2)",False,"Sum of all gross pay"),
            ColumnDef("TOTAL_NET",        "NUMBER(15,2)",False,"Sum of all net pay"),
            ColumnDef("CURRENCY_CODE",    "VARCHAR2(3)", False,"Run currency"),
        ],
        sample_rows=[
            {"RUN_ID":1,"OFFICE_ID":1,"STATUS":"COMPLETE","TOTAL_GROSS":158423,"CURRENCY_CODE":"USD"},
        ],
    ),
    TableDef(
        name="GPS_TAX_RULES",
        description="Tax bracket rules per country — used by the payroll engine",
        columns=[
            ColumnDef("TAX_RULE_ID",    "NUMBER(10)",    False, "Unique rule ID", is_pk=True),
            ColumnDef("COUNTRY_CODE",   "VARCHAR2(2)",   False, "ISO country code"),
            ColumnDef("TAX_TYPE",       "VARCHAR2(30)",  False, "INCOME|SOCIAL_SECURITY|MEDICARE"),
            ColumnDef("TAX_NAME",       "VARCHAR2(100)", False, "Human-readable tax name"),
            ColumnDef("EMPLOYEE_RATE",  "NUMBER(6,4)",   False, "Employee contribution rate 0–1"),
            ColumnDef("EMPLOYER_RATE",  "NUMBER(6,4)",   False, "Employer contribution rate 0–1"),
            ColumnDef("INCOME_FROM",    "NUMBER(15,2)",  True,  "Lower income bracket bound"),
            ColumnDef("INCOME_TO",      "NUMBER(15,2)",  True,  "Upper income bracket bound (NULL=no limit)"),
        ],
        sample_rows=[
            {"TAX_RULE_ID":1,"COUNTRY_CODE":"US","TAX_NAME":"Federal 22%","EMPLOYEE_RATE":0.22},
        ],
    ),
    TableDef(
        name="GPS_LEAVE_BALANCES",
        description="Leave balances per employee per year",
        columns=[
            ColumnDef("BALANCE_ID",    "NUMBER(10)",   False, "Unique balance ID", is_pk=True),
            ColumnDef("EMPLOYEE_ID",   "NUMBER(10)",   False, "Employee FK", is_fk=True, fk_table="GPS_EMPLOYEES"),
            ColumnDef("LEAVE_CODE",    "VARCHAR2(20)", False, "ANNUAL|SICK|MATERNITY|PATERNITY|BEREAVEMENT"),
            ColumnDef("YEAR",          "NUMBER(4)",    False, "Calendar year"),
            ColumnDef("ENTITLED_DAYS", "NUMBER(5,1)",  False, "Days entitled"),
            ColumnDef("TAKEN_DAYS",    "NUMBER(5,1)",  False, "Days taken"),
            ColumnDef("PENDING_DAYS",  "NUMBER(5,1)",  False, "Days pending approval"),
        ],
        sample_rows=[
            {"EMPLOYEE_ID":1,"LEAVE_CODE":"ANNUAL","YEAR":2024,"ENTITLED_DAYS":15,"TAKEN_DAYS":5},
        ],
    ),
]


class SchemaRegistry:
    """
    Provides Oracle schema information to the AI prompt builder.
    In production, loads live from Oracle data dictionary views.
    """

    def __init__(self, tables: list[TableDef] = None):
        self._tables = {t.name: t for t in (tables or GPS_SCHEMA)}

    def get_table(self, name: str) -> Optional[TableDef]:
        return self._tables.get(name.upper())

    def get_all_tables(self) -> list[TableDef]:
        return list(self._tables.values())

    def get_table_names(self) -> list[str]:
        return list(self._tables.keys())

    def to_prompt_schema(self, table_names: list[str] = None) -> str:
        """Render selected (or all) tables as SQL DDL for injection into the AI prompt."""
        tables = (
            [self._tables[n.upper()] for n in table_names if n.upper() in self._tables]
            if table_names else list(self._tables.values())
        )
        return "\n\n".join(t.to_prompt_text() for t in tables)

    def get_schema_summary(self) -> list[dict]:
        return [
            {
                "table":       t.name,
                "description": t.description,
                "columns":     len(t.columns),
                "column_names":[c.name for c in t.columns],
            }
            for t in self._tables.values()
        ]
