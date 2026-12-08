from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from prometheus_fastapi_instrumentator import Instrumentator
import psycopg2
import redis
import json
import os

app = FastAPI()
Instrumentator().instrument(app).expose(app)
cache = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)

def get_db():
    return psycopg2.connect(os.getenv("DATABASE_URL"))

def log_history(cur, question_id: int, action: str, changed_by: str):
    cur.execute(
        "INSERT INTO question_history (question_id, action, changed_by) VALUES (%s, %s, %s)",
        (question_id, action, changed_by)
    )

class QuestionIn(BaseModel):
    question: str
    options: list[str]
    answer: str
    category_id: int

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/categories")
def get_categories():
    cached = cache.get("categories")
    if cached:
        return json.loads(cached)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, name FROM categories")
    rows = cur.fetchall()
    conn.close()
    data = [{"id": row[0], "name": row[1]} for row in rows]
    cache.set("categories", json.dumps(data), ex=60)
    return data

@app.get("/questions/{category_id}")
def get_questions(category_id: int):
    cached = cache.get(f"questions:{category_id}")
    if cached:
        return json.loads(cached)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM categories WHERE id = %s", (category_id,))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Nie ma takiej kategorii")
    cur.execute("SELECT id, question, options FROM questions WHERE category_id = %s AND is_archived = FALSE", (category_id,))
    rows = cur.fetchall()
    conn.close()
    data = [{"id": row[0], "question": row[1], "options": row[2]} for row in rows]
    cache.set(f"questions:{category_id}", json.dumps(data), ex=60)
    return data

@app.get("/question/{category_id}")
def get_question(category_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM categories WHERE id = %s", (category_id,))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Nie ma takiej kategorii")
    cur.execute("SELECT id, question, options FROM questions WHERE category_id = %s AND is_archived = FALSE ORDER BY RANDOM() LIMIT 1", (category_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Brak pytań w tej kategorii")
    return {"id": row[0], "question": row[1], "options": row[2]}

@app.get("/check/{question_id}/{answer}")
def check_answer(question_id: int, answer: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT answer FROM questions WHERE id = %s", (question_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Nie ma takiego pytania")
    return {"correct": row[0] == answer}

@app.post("/questions", status_code=201)
def add_question(q: QuestionIn, user: str = "anonim"):
    if not q.question.strip() or not q.answer.strip():
        raise HTTPException(status_code=400, detail="Pytanie i odpowiedź nie mogą być puste")
    if len(q.options) < 2:
        raise HTTPException(status_code=400, detail="Podaj co najmniej 2 opcje")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM categories WHERE id = %s", (q.category_id,))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Nie ma takiej kategorii")
    cur.execute(
        "INSERT INTO questions (question, options, answer, category_id) VALUES (%s, %s, %s, %s) RETURNING id",
        (q.question, q.options, q.answer, q.category_id)
    )
    new_id = cur.fetchone()[0]
    log_history(cur, new_id, "CREATE", user)
    conn.commit()
    conn.close()
    cache.delete(f"questions:{q.category_id}")
    return {"id": new_id, "question": q.question, "options": q.options, "answer": q.answer, "category_id": q.category_id}

@app.delete("/questions/{question_id}")
def delete_question(question_id: int, user: str = "anonim"):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "UPDATE questions SET is_archived = TRUE WHERE id = %s AND is_archived = FALSE RETURNING category_id",
        (question_id,)
    )
    archived = cur.fetchone()
    if not archived:
        conn.close()
        raise HTTPException(status_code=404, detail="Nie ma takiego pytania")
    log_history(cur, question_id, "ARCHIVE", user)
    cur.execute(
        "SELECT COUNT(*) FROM question_history WHERE action = 'ARCHIVE' AND changed_at > NOW() - INTERVAL '1 minute'"
    )
    if cur.fetchone()[0] >= 3:
        cur.execute("INSERT INTO alerts (message) VALUES (%s)", ("Wykryto masowe usuwanie pytań!",))
    conn.commit()
    conn.close()
    cache.delete(f"questions:{archived[0]}")
    return {"deleted_id": question_id, "archived": True}

@app.get("/archive")
def get_archive():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, question, options FROM questions WHERE is_archived = TRUE")
    rows = cur.fetchall()
    conn.close()
    return [{"id": row[0], "question": row[1], "options": row[2]} for row in rows]

@app.post("/questions/{question_id}/restore")
def restore_question(question_id: int, user: str = "anonim"):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "UPDATE questions SET is_archived = FALSE WHERE id = %s AND is_archived = TRUE RETURNING category_id",
        (question_id,)
    )
    restored = cur.fetchone()
    if not restored:
        conn.close()
        raise HTTPException(status_code=404, detail="Nie ma takiego pytania w archiwum")
    log_history(cur, question_id, "RESTORE", user)
    conn.commit()
    conn.close()
    cache.delete(f"questions:{restored[0]}")
    return {"restored_id": question_id, "archived": False}

@app.get("/alerts")
def get_alerts():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, message, created_at FROM alerts ORDER BY created_at DESC")
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "message": r[1], "created_at": r[2].isoformat()} for r in rows]

@app.get("/questions/{question_id}/history")
def get_question_history(question_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM questions WHERE id = %s", (question_id,))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Nie ma takiego pytania")
    cur.execute(
        "SELECT id, question_id, action, changed_by, changed_at FROM question_history WHERE question_id = %s ORDER BY changed_at DESC",
        (question_id,)
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "question_id": r[1],
            "action": r[2],
            "changed_by": r[3],
            "changed_at": r[4].isoformat()
        }
        for r in rows
    ]
