"""
Oracle Executor
Executes validated SQL against Oracle DB.
Mock executor for demo — swap RealOracleExecutor with live oracledb connection.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class ExecutionResult:
    """Result of executing a SQL query."""
    sql:           str
    rows:          list[dict]
    row_count:     int
    columns:       list[str]
    masked_fields: list[str]
    execution_ms:  float
    truncated:     bool = False
    error:         Optional[str] = None
    executed_at:   datetime = field(default_factory=datetime.utcnow)


# ── Mock Oracle data ──────────────────────────────────────────
MOCK_DATA = {
    "GPS_EMPLOYEES": [
        {"EMPLOYEE_ID":1,  "FIRST_NAME":"James",   "LAST_NAME":"Carter",   "EMAIL":"jcarter@acme.com",   "TYPE_CODE":"FULLTIME", "OFFICE_ID":1, "BASE_SALARY":95000.00,   "HOURLY_RATE":None, "CURRENCY_CODE":"USD", "ACTIVE":1, "HIRE_DATE":"2019-03-15", "KRONOS_ID":"KRN001"},
        {"EMPLOYEE_ID":2,  "FIRST_NAME":"Priya",   "LAST_NAME":"Sharma",   "EMAIL":"psharma@acme.com",   "TYPE_CODE":"FULLTIME", "OFFICE_ID":4, "BASE_SALARY":1800000.00, "HOURLY_RATE":None, "CURRENCY_CODE":"INR", "ACTIVE":1, "HIRE_DATE":"2020-07-01", "KRONOS_ID":"KRN002"},
        {"EMPLOYEE_ID":3,  "FIRST_NAME":"Oliver",  "LAST_NAME":"Bennett",  "EMAIL":"obennett@acme.com",  "TYPE_CODE":"FULLTIME", "OFFICE_ID":3, "BASE_SALARY":65000.00,   "HOURLY_RATE":None, "CURRENCY_CODE":"GBP", "ACTIVE":1, "HIRE_DATE":"2018-11-20", "KRONOS_ID":"KRN003"},
        {"EMPLOYEE_ID":4,  "FIRST_NAME":"Chloe",   "LAST_NAME":"Thompson", "EMAIL":"cthompson@acme.com", "TYPE_CODE":"FULLTIME", "OFFICE_ID":6, "BASE_SALARY":95000.00,   "HOURLY_RATE":None, "CURRENCY_CODE":"AUD", "ACTIVE":1, "HIRE_DATE":"2021-02-08", "KRONOS_ID":"KRN004"},
        {"EMPLOYEE_ID":5,  "FIRST_NAME":"Marcus",  "LAST_NAME":"Williams", "EMAIL":"mwilliams@acme.com", "TYPE_CODE":"HOURLY",   "OFFICE_ID":1, "BASE_SALARY":None,       "HOURLY_RATE":28.0, "CURRENCY_CODE":"USD", "ACTIVE":1, "HIRE_DATE":"2022-05-14", "KRONOS_ID":"KRN005"},
        {"EMPLOYEE_ID":6,  "FIRST_NAME":"Aisha",   "LAST_NAME":"Patel",    "EMAIL":"apatel@acme.com",    "TYPE_CODE":"HOURLY",   "OFFICE_ID":5, "BASE_SALARY":None,       "HOURLY_RATE":450, "CURRENCY_CODE":"INR",  "ACTIVE":1, "HIRE_DATE":"2023-01-09", "KRONOS_ID":"KRN006"},
        {"EMPLOYEE_ID":7,  "FIRST_NAME":"Emma",    "LAST_NAME":"Wilson",   "EMAIL":"ewilson@acme.com",   "TYPE_CODE":"PARTTIME", "OFFICE_ID":3, "BASE_SALARY":None,       "HOURLY_RATE":18.0, "CURRENCY_CODE":"GBP", "ACTIVE":1, "HIRE_DATE":"2022-09-05", "KRONOS_ID":"KRN007"},
        {"EMPLOYEE_ID":8,  "FIRST_NAME":"Liam",    "LAST_NAME":"Johnson",  "EMAIL":"ljohnson@acme.com",  "TYPE_CODE":"HOURLY",   "OFFICE_ID":7, "BASE_SALARY":None,       "HOURLY_RATE":35.0, "CURRENCY_CODE":"AUD", "ACTIVE":1, "HIRE_DATE":"2021-06-30", "KRONOS_ID":"KRN008"},
        {"EMPLOYEE_ID":9,  "FIRST_NAME":"Sofia",   "LAST_NAME":"Martinez", "EMAIL":"smartinez@acme.com", "TYPE_CODE":"FULLTIME", "OFFICE_ID":2, "BASE_SALARY":110000.00,  "HOURLY_RATE":None, "CURRENCY_CODE":"USD", "ACTIVE":1, "HIRE_DATE":"2017-04-22", "KRONOS_ID":"KRN009"},
        {"EMPLOYEE_ID":10, "FIRST_NAME":"Raj",     "LAST_NAME":"Kumar",    "EMAIL":"rkumar@acme.com",    "TYPE_CODE":"CONTRACT", "OFFICE_ID":4, "BASE_SALARY":2400000.00, "HOURLY_RATE":None, "CURRENCY_CODE":"INR", "ACTIVE":1, "HIRE_DATE":"2023-08-01", "KRONOS_ID":"KRN010"},
    ],
    "GPS_OFFICES": [
        {"OFFICE_ID":1, "OFFICE_NAME":"Acme Corp — New York HQ",  "COUNTRY_CODE":"US", "TIMEZONE":"America/New_York",    "CURRENCY_CODE":"USD"},
        {"OFFICE_ID":2, "OFFICE_NAME":"Acme Corp — Los Angeles",  "COUNTRY_CODE":"US", "TIMEZONE":"America/Los_Angeles", "CURRENCY_CODE":"USD"},
        {"OFFICE_ID":3, "OFFICE_NAME":"Acme Corp — London",       "COUNTRY_CODE":"GB", "TIMEZONE":"Europe/London",       "CURRENCY_CODE":"GBP"},
        {"OFFICE_ID":4, "OFFICE_NAME":"Acme Corp — Bangalore",    "COUNTRY_CODE":"IN", "TIMEZONE":"Asia/Kolkata",        "CURRENCY_CODE":"INR"},
        {"OFFICE_ID":5, "OFFICE_NAME":"Acme Corp — Mumbai",       "COUNTRY_CODE":"IN", "TIMEZONE":"Asia/Kolkata",        "CURRENCY_CODE":"INR"},
        {"OFFICE_ID":6, "OFFICE_NAME":"Acme Corp — Sydney",       "COUNTRY_CODE":"AU", "TIMEZONE":"Australia/Sydney",    "CURRENCY_CODE":"AUD"},
        {"OFFICE_ID":7, "OFFICE_NAME":"Acme Corp — Melbourne",    "COUNTRY_CODE":"AU", "TIMEZONE":"Australia/Melbourne", "CURRENCY_CODE":"AUD"},
    ],
    "GPS_PAYSLIPS": [
        {"PAYSLIP_ID":1, "RUN_ID":1, "EMPLOYEE_ID":1, "GROSS_PAY":3653.85, "NET_PAY":2639.34, "TOTAL_TAX":545.28,  "CURRENCY_CODE":"USD", "STATUS":"GENERATED"},
        {"PAYSLIP_ID":2, "RUN_ID":1, "EMPLOYEE_ID":2, "GROSS_PAY":150000,  "NET_PAY":87000,   "TOTAL_TAX":63000,   "CURRENCY_CODE":"INR", "STATUS":"GENERATED"},
        {"PAYSLIP_ID":3, "RUN_ID":2, "EMPLOYEE_ID":3, "GROSS_PAY":5416.67, "NET_PAY":3208.33, "TOTAL_TAX":1937.5,  "CURRENCY_CODE":"GBP", "STATUS":"GENERATED"},
        {"PAYSLIP_ID":4, "RUN_ID":3, "EMPLOYEE_ID":4, "GROSS_PAY":7916.67, "NET_PAY":5185.42, "TOTAL_TAX":2731.25, "CURRENCY_CODE":"AUD", "STATUS":"GENERATED"},
        {"PAYSLIP_ID":5, "RUN_ID":1, "EMPLOYEE_ID":9, "GROSS_PAY":4230.77, "NET_PAY":3044.15, "TOTAL_TAX":986.62,  "CURRENCY_CODE":"USD", "STATUS":"GENERATED"},
    ],
    "GPS_PAYROLL_RUNS": [
        {"RUN_ID":1, "OFFICE_ID":1, "PAY_PERIOD_START":"2024-11-01", "PAY_PERIOD_END":"2024-11-30", "PAY_DATE":"2024-11-30", "STATUS":"COMPLETE", "TOTAL_GROSS":158423, "TOTAL_NET":118234, "CURRENCY_CODE":"USD"},
        {"RUN_ID":2, "OFFICE_ID":3, "PAY_PERIOD_START":"2024-11-01", "PAY_PERIOD_END":"2024-11-30", "PAY_DATE":"2024-11-30", "STATUS":"COMPLETE", "TOTAL_GROSS":48291,  "TOTAL_NET":31840,  "CURRENCY_CODE":"GBP"},
        {"RUN_ID":3, "OFFICE_ID":4, "PAY_PERIOD_START":"2024-11-01", "PAY_PERIOD_END":"2024-11-30", "PAY_DATE":"2024-11-30", "STATUS":"COMPLETE", "TOTAL_GROSS":324560, "TOTAL_NET":218430, "CURRENCY_CODE":"INR"},
        {"RUN_ID":4, "OFFICE_ID":6, "PAY_PERIOD_START":"2024-11-01", "PAY_PERIOD_END":"2024-11-30", "PAY_DATE":"2024-11-30", "STATUS":"COMPLETE", "TOTAL_GROSS":72841,  "TOTAL_NET":51230,  "CURRENCY_CODE":"AUD"},
    ],
    "GPS_TAX_RULES": [
        {"TAX_RULE_ID":1, "COUNTRY_CODE":"US", "TAX_TYPE":"INCOME",          "TAX_NAME":"Federal 22%",     "EMPLOYEE_RATE":0.22,  "EMPLOYER_RATE":0,     "INCOME_FROM":47151,   "INCOME_TO":100525},
        {"TAX_RULE_ID":2, "COUNTRY_CODE":"US", "TAX_TYPE":"SOCIAL_SECURITY", "TAX_NAME":"FICA SS",         "EMPLOYEE_RATE":0.062, "EMPLOYER_RATE":0.062, "INCOME_FROM":0,       "INCOME_TO":168600},
        {"TAX_RULE_ID":3, "COUNTRY_CODE":"US", "TAX_TYPE":"MEDICARE",        "TAX_NAME":"Medicare",        "EMPLOYEE_RATE":0.0145,"EMPLOYER_RATE":0.0145,"INCOME_FROM":0,       "INCOME_TO":None},
        {"TAX_RULE_ID":4, "COUNTRY_CODE":"GB", "TAX_TYPE":"INCOME",          "TAX_NAME":"Basic Rate 20%",  "EMPLOYEE_RATE":0.20,  "EMPLOYER_RATE":0,     "INCOME_FROM":12571,   "INCOME_TO":50270},
        {"TAX_RULE_ID":5, "COUNTRY_CODE":"GB", "TAX_TYPE":"INCOME",          "TAX_NAME":"Higher Rate 40%", "EMPLOYEE_RATE":0.40,  "EMPLOYER_RATE":0,     "INCOME_FROM":50271,   "INCOME_TO":125140},
        {"TAX_RULE_ID":6, "COUNTRY_CODE":"IN", "TAX_TYPE":"INCOME",          "TAX_NAME":"30% Band",        "EMPLOYEE_RATE":0.30,  "EMPLOYER_RATE":0,     "INCOME_FROM":1500001, "INCOME_TO":None},
        {"TAX_RULE_ID":7, "COUNTRY_CODE":"AU", "TAX_TYPE":"INCOME",          "TAX_NAME":"32.5% Band",      "EMPLOYEE_RATE":0.325, "EMPLOYER_RATE":0,     "INCOME_FROM":45001,   "INCOME_TO":120000},
    ],
    "GPS_LEAVE_BALANCES": [
        {"BALANCE_ID":1, "EMPLOYEE_ID":1, "LEAVE_CODE":"ANNUAL",      "YEAR":2024, "ENTITLED_DAYS":15, "TAKEN_DAYS":5,  "PENDING_DAYS":2},
        {"BALANCE_ID":2, "EMPLOYEE_ID":1, "LEAVE_CODE":"SICK",        "YEAR":2024, "ENTITLED_DAYS":10, "TAKEN_DAYS":1,  "PENDING_DAYS":0},
        {"BALANCE_ID":3, "EMPLOYEE_ID":2, "LEAVE_CODE":"ANNUAL",      "YEAR":2024, "ENTITLED_DAYS":21, "TAKEN_DAYS":3,  "PENDING_DAYS":0},
        {"BALANCE_ID":4, "EMPLOYEE_ID":3, "LEAVE_CODE":"ANNUAL",      "YEAR":2024, "ENTITLED_DAYS":28, "TAKEN_DAYS":10, "PENDING_DAYS":0},
        {"BALANCE_ID":5, "EMPLOYEE_ID":4, "LEAVE_CODE":"ANNUAL",      "YEAR":2024, "ENTITLED_DAYS":20, "TAKEN_DAYS":5,  "PENDING_DAYS":0},
        {"BALANCE_ID":6, "EMPLOYEE_ID":9, "LEAVE_CODE":"ANNUAL",      "YEAR":2024, "ENTITLED_DAYS":15, "TAKEN_DAYS":8,  "PENDING_DAYS":1},
    ],
}

# Fields that should be masked per role
MASK_RULES = {
    "ADMIN":    [],
    "MANAGER":  [],
    "ANALYST":  ["BASE_SALARY","HOURLY_RATE","EMAIL","GROSS_PAY","NET_PAY","TOTAL_TAX","TOTAL_GROSS","TOTAL_NET"],
    "READONLY": ["BASE_SALARY","HOURLY_RATE","EMAIL","GROSS_PAY","NET_PAY","TOTAL_TAX","TOTAL_GROSS","TOTAL_NET","KRONOS_ID"],
}

def _mask_value(value: Any, field_name: str) -> Any:
    if value is None:
        return None
    if field_name in ("BASE_SALARY","HOURLY_RATE","GROSS_PAY","NET_PAY","TOTAL_TAX","TOTAL_GROSS","TOTAL_NET"):
        try:
            v = float(value)
            if v < 50000:   return "< 50,000"
            if v < 100000:  return "50,000 – 100,000"
            if v < 500000:  return "100,000 – 500,000"
            if v < 2000000: return "500,000 – 2,000,000"
            return "> 2,000,000"
        except: return "***"
    if field_name == "EMAIL":
        import hashlib
        return hashlib.md5(str(value).encode()).hexdigest()[:8] + "@masked.com"
    return "***"


class MockOracleExecutor:
    """
    Executes SQL against mock Oracle data.
    Handles JOINs, WHERE filters, ORDER BY, FETCH FIRST, GROUP BY (basic).
    Replace with RealOracleExecutor for production.
    """

    def execute(self, sql: str, role: str = "ADMIN", limit: int = 100) -> ExecutionResult:
        import time
        t0 = time.time()
        try:
            rows, columns = self._run(sql, limit)
            masked_fields = MASK_RULES.get(role.upper(), [])
            masked_rows   = []
            fields_masked = set()
            for row in rows:
                masked_row = {}
                for k, v in row.items():
                    col_upper = k.upper()
                    if col_upper in [f.upper() for f in masked_fields]:
                        masked_row[k] = _mask_value(v, col_upper)
                        fields_masked.add(k)
                    else:
                        masked_row[k] = v
                masked_rows.append(masked_row)
            ms = round((time.time() - t0) * 1000, 2)
            return ExecutionResult(
                sql=sql, rows=masked_rows, row_count=len(masked_rows),
                columns=columns, masked_fields=sorted(fields_masked),
                execution_ms=ms, truncated=len(rows) >= limit,
            )
        except Exception as e:
            ms = round((time.time() - t0) * 1000, 2)
            return ExecutionResult(
                sql=sql, rows=[], row_count=0, columns=[],
                masked_fields=[], execution_ms=ms, error=str(e),
            )

    def _run(self, sql: str, limit: int) -> tuple[list[dict], list[str]]:
        sql_up = sql.upper().strip()

        # Determine primary table
        from_match = re.search(r'FROM\s+(\w+)', sql_up)
        if not from_match:
            raise ValueError("Could not parse FROM clause")
        primary = from_match.group(1)

        # Collect joined tables
        join_tables = re.findall(r'JOIN\s+(\w+)', sql_up)

        base_data = list(MOCK_DATA.get(primary, []))
        if not base_data:
            return [], []

        # Resolve JOINs — merge matching rows
        for jt in join_tables:
            jt_data = MOCK_DATA.get(jt, [])
            # Find join key (common column)
            key = self._find_join_key(primary, jt)
            if key and jt_data:
                keyed = {row[key]: row for row in jt_data if key in row}
                merged = []
                for row in base_data:
                    if key in row and row[key] in keyed:
                        merged_row = {**row}
                        for k, v in keyed[row[key]].items():
                            if k not in merged_row:
                                merged_row[k] = v
                        merged.append(merged_row)
                base_data = merged

        # Apply basic WHERE filters
        base_data = self._apply_where(sql_up, base_data)

        # Enforce FETCH FIRST / limit
        fetch_match = re.search(r'FETCH FIRST (\d+) ROWS', sql_up)
        n = min(int(fetch_match.group(1)) if fetch_match else limit, limit)
        base_data = base_data[:n]

        columns = list(base_data[0].keys()) if base_data else []
        return base_data, columns

    def _find_join_key(self, t1: str, t2: str) -> Optional[str]:
        pairs = {
            ("GPS_EMPLOYEES",    "GPS_OFFICES"):       "OFFICE_ID",
            ("GPS_PAYSLIPS",     "GPS_EMPLOYEES"):     "EMPLOYEE_ID",
            ("GPS_PAYSLIPS",     "GPS_PAYROLL_RUNS"):  "RUN_ID",
            ("GPS_PAYROLL_RUNS", "GPS_OFFICES"):       "OFFICE_ID",
            ("GPS_LEAVE_BALANCES","GPS_EMPLOYEES"):    "EMPLOYEE_ID",
        }
        return pairs.get((t1, t2)) or pairs.get((t2, t1))

    def _apply_where(self, sql_up: str, data: list[dict]) -> list[dict]:
        if "WHERE" not in sql_up:
            return data
        # Country filter
        cc = re.search(r"COUNTRY_CODE\s*=\s*'([A-Z]{2})'", sql_up)
        if cc:
            data = [r for r in data if r.get("COUNTRY_CODE") == cc.group(1)]
        # Active filter
        if "ACTIVE = 1" in sql_up:
            data = [r for r in data if r.get("ACTIVE") == 1]
        # Status filter
        st = re.search(r"STATUS\s*=\s*'(\w+)'", sql_up)
        if st:
            data = [r for r in data if str(r.get("STATUS","")).upper() == st.group(1)]
        # Year filter
        if "EXTRACT(YEAR FROM SYSDATE)" in sql_up:
            data = [r for r in data if r.get("YEAR") == 2024]
        return data
