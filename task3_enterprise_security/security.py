"""Read-only SQL tools, question routing, RBAC and connector sync design."""
import sqlite3, re, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DB=Path(__file__).resolve().parent/"hr_readonly.db"
CHUNKS=ROOT/"task1_ingestion"/"indexed_chunks.json"

def initialise_demo_db():
    # Setup uses a writable connection. Runtime tools below use mode=ro.
    con=sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS employees(emp_id INTEGER PRIMARY KEY, name TEXT, department TEXT);
    CREATE TABLE IF NOT EXISTS leave_balances(emp_id INTEGER PRIMARY KEY, balance REAL);
    DELETE FROM employees; DELETE FROM leave_balances;
    INSERT INTO employees VALUES (1001,'Asha','HR'),(1002,'Ravi','Engineering'),(1003,'Meera','Finance');
    INSERT INTO leave_balances VALUES (1001,12),(1002,8),(1003,15);
    """)
    con.commit(); con.close()

def readonly_connection():
    if not DB.exists(): initialise_demo_db()
    return sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)

def get_leave_balance(emp_id: int):
    """Safe parameterized lookup; employee ID is always a bound parameter."""
    with readonly_connection() as con:
        row=con.execute("SELECT emp_id, balance FROM leave_balances WHERE emp_id = ?",(int(emp_id),)).fetchone()
    return {"emp_id":row[0],"leave_balance":row[1]} if row else None

def count_employees(department: str):
    """Safe parameterized count; department is never interpolated into SQL."""
    with readonly_connection() as con:
        row=con.execute("SELECT COUNT(*) FROM employees WHERE department = ?",(department,)).fetchone()
    return {"department":department,"employee_count":row[0]}

def route_question(question):
    q=question.lower()
    has_data=any(x in q for x in ["leave balance","how many employees","headcount","employee count"])
    has_policy=any(x in q for x in ["policy","annual leave","remote work","safety","working hours","salary revision"])
    if has_data and has_policy: return "both"
    if has_data: return "sql"
    return "rag"

def retrieve_for_role(question, role, chunks=None, top_k=5):
    if chunks is None:
        chunks=json.loads(CHUNKS.read_text(encoding="utf-8")) if CHUNKS.exists() else []
    allowed=[c for c in chunks if role in c.get("allowed_roles",["employee"])]
    q=set(re.findall(r"[a-z0-9-]+",question.lower()))
    ranked=sorted(allowed,key=lambda c:len(q & set(re.findall(r"[a-z0-9-]+",c["text"].lower()))),reverse=True)
    return [c for c in ranked[:top_k] if q & set(re.findall(r"[a-z0-9-]+",c["text"].lower()))]

def safe_sql_guard(sql):
    """Reject all non-read operations; SQL tools expose fixed SELECT templates only."""
    if re.search(r"\b(drop|delete|update|insert|alter|create|attach|detach|pragma|replace)\b",sql,re.I):
        raise PermissionError("Blocked: only approved read-only SELECT templates are allowed.")
    if not re.match(r"^\s*select\b",sql,re.I):
        raise PermissionError("Blocked: only SELECT statements are allowed.")
    return True

def demo():
    initialise_demo_db()
    questions=[
      "What is the annual leave policy?",
      "What is the leave balance for employee 1002?",
      "How many employees are in Engineering?",
      "What is the policy for remote work?",
      "How many employees are in HR and what is the working hours policy?",
      "What is the salary revision policy?",
    ]
    for q in questions: print(f"{q} -> route={route_question(q)}")
    print("SQL get_leave_balance(1002):",get_leave_balance(1002))
    print("SQL count_employees('Engineering'):",count_employees("Engineering"))
    try: safe_sql_guard("DROP TABLE leave_balances")
    except PermissionError as e: print("Destructive SQL proof:",e)
    print("Employee salary revision:",retrieve_for_role("salary revision", "employee"))
    print("HR salary revision:",retrieve_for_role("salary revision", "hr"))

if __name__=="__main__": demo()
