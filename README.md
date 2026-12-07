# Quizy i Bank Pytań

Projekt w ramach przedmiotu **Metody Wirtualizacji**  
Politechnika Poznańska, Cyberbezpieczeństwo 3 semestr

## 👥 Skład zespołu
* **Gracjan Antonowicz** (`@antonowiczcz`)
* **Michał Trojan** (`@michuu0`)

---

## 🚀 Uruchomienie projektu

### 1. Zmienne środowiskowe (.env)
W celu nadpisania domyślnej konfiguracji bazy danych należy utworzyć plik `.env` w katalogu głównym projektu (w przeciwnym razie użyte zostaną wartości domyślne z `docker-compose.yml`):
```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=secretpassword
POSTGRES_DB=mydb
DATABASE_URL=postgresql://postgres:secretpassword@db:5432/mydb
```

### 2. Start aplikacji
```bash
docker compose up --build
```
*(W tle: `docker compose up --build -d`)*

### 3. Dostęp w przeglądarce
* **Frontend (Streamlit):** http://localhost:8501
* **Dokumentacja API (Swagger):** http://localhost:8000/docs

### 4. Zatrzymanie
```bash
docker compose down
```
Z usunięciem wolumenu bazy danych (przydatne np. po zmianach w `db/init.sql`):
```bash
docker compose down -v
```

---

## 🏗️ Architektura projektu

Aplikacja składa się z **3 kontenerów** połączonych wspólną siecią bridge `quiz-network`:

1. **db** - baza danych PostgreSQL 15 (`postgres:15-alpine`), inicjalizowana skryptem `db/init.sql`, z trwałym wolumenem `pgdata`. Zawiera 3 tabele:
   * `categories` - kategorie pytań,
   * `questions` - pytania quizowe (z kolumną `is_archived` do miękkiego usuwania),
   * `question_history` - historia zmian pytań (`CREATE`, `ARCHIVE`, `RESTORE`).
2. **backend** - REST API w FastAPI (port `8000`), łączące się z bazą pod adresem `db:5432`. Posiada `healthcheck` na endpoincie `/health`.
3. **frontend** - aplikacja webowa w Streamlit (port `8501`), uruchamiana dopiero po przejściu `healthcheck` backendu (`condition: service_healthy`). Łączy się z API pod adresem `http://backend:8000` i udostępnia dwa widoki: **Quiz** oraz **Baza pytań** (z podglądem historii zmian, archiwizacją i przywracaniem pytań).

---

## 📡 API - endpointy

Wszystkie odpowiedzi są w formacie **JSON**.

---

### `GET /health`
Sprawdzenie czy serwer backendu działa.

**Odpowiedź `200`:**
```json
{ "status": "ok" }
```

---

### `GET /categories`
Lista wszystkich kategorii pytań.

**Odpowiedź `200`:**
```json
[
  { "id": 1, "name": "Geografia" },
  { "id": 2, "name": "Matematyka" }
]
```

---

### `GET /questions/{category_id}`
Lista wszystkich aktywnych (niezarchiwizowanych) pytań z danej kategorii.

**Parametr:** `category_id` - ID kategorii (liczba całkowita)

**Odpowiedź `200`:**
```json
[
  {
    "id": 1,
    "question": "Jaka jest stolica Polski?",
    "options": ["Kraków", "Warszawa", "Gdańsk", "Wrocław"]
  }
]
```

**Odpowiedź `404`** - kategoria nie istnieje:
```json
{ "detail": "Nie ma takiej kategorii" }
```

---

### `GET /question/{category_id}`
Losowe pojedyncze aktywne pytanie z danej kategorii.

**Parametr:** `category_id` - ID kategorii (liczba całkowita)

**Odpowiedź `200`:**
```json
{
  "id": 1,
  "question": "Jaka jest stolica Polski?",
  "options": ["Kraków", "Warszawa", "Gdańsk", "Wrocław"]
}
```

**Odpowiedź `404`** - kategoria nie istnieje lub brak aktywnych pytań:
```json
{ "detail": "Nie ma takiej kategorii" }
```

---

### `GET /check/{question_id}/{answer}`
Sprawdzenie czy odpowiedź jest poprawna.

**Parametry:** `question_id` - ID pytania, `answer` - udzielona odpowiedź

**Odpowiedź `200`:**
```json
{ "correct": true }
```

**Odpowiedź `404`** - pytanie nie istnieje:
```json
{ "detail": "Nie ma takiego pytania" }
```

---

### `POST /questions`
Dodanie nowego pytania i zapisanie wpisu `CREATE` w historii zmian.

**Opcjonalny parametr query:** `user` - nazwa użytkownika (domyślnie `anonim`)

**Body (JSON):**
```json
{
  "question": "Jaka jest stolica Niemiec?",
  "options": ["Berlin", "Monachium", "Hamburg", "Kolonia"],
  "answer": "Berlin",
  "category_id": 1
}
```

**Odpowiedź `201`:**
```json
{
  "id": 21,
  "question": "Jaka jest stolica Niemiec?",
  "options": ["Berlin", "Monachium", "Hamburg", "Kolonia"],
  "answer": "Berlin",
  "category_id": 1
}
```

**Odpowiedź `400`** - błędne dane (puste pola lub mniej niż 2 opcje):
```json
{ "detail": "Pytanie i odpowiedź nie mogą być puste" }
```

**Odpowiedź `404`** - kategoria nie istnieje:
```json
{ "detail": "Nie ma takiej kategorii" }
```

---

### `DELETE /questions/{question_id}`
Miękkie usuwanie pytania - oznacza pytanie jako zarchiwizowane (`is_archived = TRUE`) i zapisuje wpis `ARCHIVE` w historii zmian.

**Parametr:** `question_id` - ID pytania (liczba całkowita)  
**Opcjonalny parametr query:** `user` - nazwa użytkownika (domyślnie `anonim`)

**Odpowiedź `200`:**
```json
{ "deleted_id": 21, "archived": true }
```

**Odpowiedź `404`** - pytanie nie istnieje lub jest już w archiwum:
```json
{ "detail": "Nie ma takiego pytania" }
```

---

### `GET /archive`
Lista wszystkich zarchiwizowanych pytań (`is_archived = TRUE`).

**Odpowiedź `200`:**
```json
[
  {
    "id": 21,
    "question": "Jaka jest stolica Niemiec?",
    "options": ["Berlin", "Monachium", "Hamburg", "Kolonia"]
  }
]
```

---

### `POST /questions/{question_id}/restore`
Przywrócenie zarchiwizowanego pytania (`is_archived = FALSE`) i zapisanie wpisu `RESTORE` w historii zmian.

**Parametr:** `question_id` - ID pytania (liczba całkowita)  
**Opcjonalny parametr query:** `user` - nazwa użytkownika (domyślnie `anonim`)

**Odpowiedź `200`:**
```json
{ "restored_id": 21, "archived": false }
```

**Odpowiedź `404`** - pytanie nie istnieje w archiwum:
```json
{ "detail": "Nie ma takiego pytania w archiwum" }
```

---

### `GET /questions/{question_id}/history`
Pobranie historii zmian dla wybranego pytania (posortowanej od najnowszej).

**Parametr:** `question_id` - ID pytania (liczba całkowita)

**Odpowiedź `200`:**
```json
[
  {
    "id": 1,
    "question_id": 21,
    "action": "CREATE",
    "changed_by": "anonim",
    "changed_at": "2026-12-07T12:00:00"
  }
]
```

**Odpowiedź `404`** - pytanie nie istnieje:
```json
{ "detail": "Nie ma takiego pytania" }
```

---

## 🧪 Uruchomienie testów

Testy automatyczne API znajdują się w pliku `backend/test_main.py` i wykorzystują `pytest` oraz `FastAPI TestClient` (sprawdzają wszystkie endpointy, walidację błędów `400`/`404`, archiwizację, przywracanie oraz historię zmian).

Po uruchomieniu kontenerów (`docker compose up -d`, wymagany jest działający kontener `db`) wszystkie testy można uruchomić komendą:

```bash
docker compose exec backend pytest
```

---

## 🤖 Wykorzystanie AI

W projekcie wykorzystano pomoc narzędzi sztucznej inteligencji do:
* wygenerowania części pytań startowych w pliku `db/init.sql`,
* wsparcia przy tworzeniu wybranych fragmentów kodu w `frontend/app.py` oraz `backend/main.py`,
* przygotowania i aktualizacji dokumentacji `README.md`.
