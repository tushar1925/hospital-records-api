# Hospital Records API — Tushar Majhi

An independent, AI-assisted educational project prepared for Tushar Majhi's software developer portfolio. The implementation uses fictional records only.

**Portfolio:** [tushar1925.github.io](https://tushar1925.github.io/) · **Interactive browser demo:** [Try the API demo](https://tushar1925.github.io/api-demo.html).

## Run locally

Use Python 3.10+.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs for Swagger UI. Use POST /auth/token with the educational demo login:
```json
{"username":"demo","password":"portfolio-demo"}
```
Copy the returned token into the Authorize prompt. Try the patient/clinician list, appointment creation and update, and patient history. All records are fabricated.

Optional environment variables: HOSPITAL_DEMO_DB, HOSPITAL_DEMO_JWT_SECRET and HOSPITAL_DEMO_PASSWORD. For a fresh database, the app creates a demo account using the configured password. Set a private password and signing secret before considering any deployment. Never use this learning project with real health data; it has not received a production-security or clinical assessment.

## Main API routes

- POST /auth/token – demo login and JWT issuance
- GET /patients – sample patient list
- GET /clinicians – sample clinician list
- POST /appointments – create with typed date/time and relational checks
- PATCH /appointments/{appointment_id} – status and notes update
- GET /patients/{patient_id}/history – linked appointments
- GET /health – service status

The portfolio's interactive explorer is a browser simulation; this Python server runs locally as described above.

## Tests

```sh
python -m unittest -v test_api
```
