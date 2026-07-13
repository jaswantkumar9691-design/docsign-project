from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app import models  # noqa: F401  registers models before create_all
from app.services.storage import ensure_dirs
from app.routers import auth, documents, signatures, public, audit

Base.metadata.create_all(bind=engine)
ensure_dirs()

app = FastAPI(
    title="Document Signature App API",
    description=(
        "Secure DocuSign-style backend: upload PDFs, place signatures, "
        "share signing links, finalize signed documents, and keep a full "
        "audit trail."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this to your frontend's origin in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(signatures.router)
app.include_router(public.router)
app.include_router(audit.router)


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "Document Signature App API"}
