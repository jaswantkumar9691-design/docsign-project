# Document Signature App — Backend (FastAPI)

A DocuSign-style backend: upload a PDF, place signatures on it, share a
signing link, finalize an immutable signed copy, and keep a full audit
trail. Built with FastAPI + SQLAlchemy + JWT + PyMuPDF.

## What's implemented

- **Auth**: register / login (JWT)
- **Documents**: upload PDF, list, view detail, download original,
  download the finalized signed copy, delete
- **Signatures**: place a signature (typed text or a drawn/uploaded image)
  at a normalized position on any page; list/remove before finalizing
- **Shareable signing links**: every document gets a random `share_token`.
  Anyone with the link (`/api/public/sign/{token}`) can view the PDF and
  add their signature — **no account needed**. This is how you'd send a
  document to a client or candidate for signing.
- **Finalize**: burns every placed signature into the PDF (via PyMuPDF),
  saves it as a separate, immutable file, and computes a SHA-256 hash for
  tamper-evidence. Once finalized, no more signatures can be added.
- **Audit trail**: every upload, view, signature, and finalize action is
  logged with who did it and when — `GET /api/audit/{doc_id}`.

## API summary

```
POST   /api/auth/register
POST   /api/auth/login
GET    /api/auth/me

POST   /api/docs/upload                 (multipart file upload)
GET    /api/docs
GET    /api/docs/{id}
GET    /api/docs/{id}/download
GET    /api/docs/{id}/download-signed
POST   /api/docs/{id}/finalize
DELETE /api/docs/{id}

POST   /api/signatures                  (owner places their own signature)
GET    /api/signatures/{doc_id}
DELETE /api/signatures/field/{field_id}

GET    /api/public/sign/{token}         (no auth — for link recipients)
GET    /api/public/sign/{token}/file
POST   /api/public/sign/{token}         (external signer adds a signature)

GET    /api/audit/{doc_id}
```

Full interactive docs at `/docs` once running.

**Signature coordinates** (`x`, `y`, `width`, `height`) are all **fractions
of the page size, 0.0–1.0** — not pixels. This keeps placement correct no
matter what zoom level the PDF was rendered at in the browser. A signature
box in the bottom-right corner of a page might be `x: 0.7, y: 0.9, width:
0.2, height: 0.06`, for example.

---

## 1. Run it locally

```bash
cd docsign-backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env            # edit SECRET_KEY

uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/docs**.

Uploaded PDFs land in `./storage/uploads/{doc_id}/original.pdf`; finalized
signed copies land in `./storage/signed/{doc_id}/signed.pdf`. Both folders
are created automatically.

## 2. Example flow (curl)

```bash
BASE=http://127.0.0.1:8000

# Register + login
curl -s -X POST $BASE/api/auth/register -H "Content-Type: application/json" -d '{
  "email": "owner@firm.com", "password": "Passw0rd!", "full_name": "Case Owner"
}'
TOKEN=$(curl -s -X POST $BASE/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=owner@firm.com&password=Passw0rd!" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $TOKEN"

# Upload a PDF
DOC=$(curl -s -X POST $BASE/api/docs/upload -H "$AUTH" -F "file=@contract.pdf")
DOC_ID=$(echo $DOC | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
SHARE_LINK=$(echo $DOC | python3 -c "import sys,json;print(json.load(sys.stdin)['share_link'])")
echo "Send this link to the signer: $SHARE_LINK"

# Owner places their own signature (page 0, near bottom-right)
curl -s -X POST $BASE/api/signatures -H "$AUTH" -H "Content-Type: application/json" -d "{
  \"document_id\": $DOC_ID, \"page_number\": 0,
  \"x\": 0.65, \"y\": 0.85, \"width\": 0.25, \"height\": 0.06,
  \"field_type\": \"TEXT\", \"value\": \"Case Owner\"
}"

# ...an external signer, using the share link, adds their own — no login:
TOKEN_PART=$(echo $SHARE_LINK | sed 's#.*/sign/##')
curl -s -X POST $BASE/api/public/sign/$TOKEN_PART -H "Content-Type: application/json" -d '{
  "page_number": 0, "x": 0.1, "y": 0.85, "width": 0.25, "height": 0.06,
  "field_type": "TEXT", "value": "Jane Signer",
  "signer_name": "Jane Signer", "signer_email": "jane@client.com"
}'

# Owner finalizes — burns both signatures into an immutable signed PDF
curl -s -X POST $BASE/api/docs/$DOC_ID/finalize -H "$AUTH"

# Download the signed result
curl -s $BASE/api/docs/$DOC_ID/download-signed -H "$AUTH" -o signed-contract.pdf

# Full audit trail
curl -s $BASE/api/audit/$DOC_ID -H "$AUTH"
```

---

## 3. Deploy (Docker — recommended)

This project ships with a `Dockerfile` and `render.yaml` specifically so
you **don't** hit the Python-version auto-detection problems that native
buildpack deploys can run into (pip trying to compile a package from
source against whatever Python version the host happens to pick). Docker
gives you full control: the image is pinned to `python:3.12-slim`,
period.

### Deploy to Render with the Dockerfile

1. Push this project to a GitHub repo.
2. In Render: **New +** → **Blueprint** → connect the repo. Render will
   read `render.yaml` and set everything up automatically (Docker
   environment, env vars, a generated `SECRET_KEY`).
3. Once deployed, copy your service's URL (e.g.
   `https://docsign-backend.onrender.com`) and set it as the
   `PUBLIC_BASE_URL` environment variable in the Render dashboard, then
   redeploy — this is what makes the `share_link` in API responses point
   at the right place.

### Deploy anywhere else that runs Docker

```bash
docker build -t docsign-backend .
docker run -p 8000:8000 --env-file .env docsign-backend
```

Works the same way on Railway, Fly.io, a VPS, etc. — anywhere that can
run a Dockerfile.

### ⚠️ Important: storage is not persistent on Render's free plan

Render's **free** web service plan has an ephemeral filesystem — the
`storage/` folder (uploaded PDFs, signed PDFs) and the SQLite database
get wiped every time the service restarts or redeploys. That's fine for
demoing/portfolio purposes, but for anything real:

- **Database**: point `DATABASE_URL` at a real Postgres instance (Render
  has a free Postgres tier) instead of SQLite.
- **Files**: swap local disk storage for S3-compatible object storage
  (AWS S3, Cloudflare R2, Supabase Storage). `app/services/storage.py` is
  the one file that would need updating — the rest of the app doesn't
  care where bytes physically live.
- Alternatively, Render's **paid** plans support a persistent disk you
  can mount at `/app/storage`, which needs no code changes at all — just
  uncomment a `disk:` block in `render.yaml`.

---

## 4. Project structure

```
docsign-backend/
├── Dockerfile
├── render.yaml
├── requirements.txt
├── .env.example
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models/           # User, Document, SignatureField, AuditLog
│   ├── schemas/           # Pydantic request/response models
│   ├── auth/              # JWT, password hashing, ownership checks
│   ├── routers/           # auth, documents, signatures, public, audit
│   └── services/
│       ├── pdf_service.py # PyMuPDF: embed signatures, hash, page count
│       ├── storage.py     # file save/validate/delete
│       └── audit.py       # audit log helper
```

## 5. Note on this environment

Same honest caveat as before: this sandbox has no internet access, so I
couldn't `pip install`, build the Docker image, or run this end-to-end
myself. Every file was syntax-checked (`py_compile` — all clean) and the
dependency versions were specifically chosen based on confirmed Python
3.10–3.14 wheel availability (to avoid the exact Rust-compile failures we
just fixed on your other project). Your first `docker build` /
`uvicorn app.main:app --reload` is the real test — paste me any error and
I'll fix it fast.
