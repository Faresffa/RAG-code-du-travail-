"""Point d'entrée du serveur — API FastAPI pour le RAG Code du travail."""

import sys
import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.rag import Rag  # noqa: E402

VECTOR_DB_PATH = "chroma_code_du_travail"

rag_instance: Rag | None = None


# ── Lifespan ──────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global rag_instance
    try:
        print("[...] Chargement du modele et de la base vectorielle...")
        rag_instance = Rag(vector_db_path=VECTOR_DB_PATH)
        print("[OK] RAG initialise avec succes.")
    except Exception as exc:
        print(f"[WARN] Echec de l'initialisation du RAG : {exc}")
        print("   Le serveur demarre mais l'API /api/ask renverra une erreur 503.")
    yield


# ── App ───────────────────────────────────────────────

app = FastAPI(
    title="Code du Travail — Assistant Juridique IA",
    version="1.0.0",
    lifespan=lifespan,
)


# ── Schemas ───────────────────────────────────────────

class QuestionRequest(BaseModel):
    question: str


class SourceArticle(BaseModel):
    document: str
    metadata: dict


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceArticle]


# ── Routes ────────────────────────────────────────────

@app.post("/api/ask", response_model=AskResponse)
def ask(request: QuestionRequest):
    """Pose une question au RAG et renvoie la réponse avec les sources."""
    if rag_instance is None:
        raise HTTPException(
            status_code=503,
            detail="Le système RAG n'est pas initialisé. "
                   "Vérifiez que la base vectorielle existe dans le dossier "
                   f"'{VECTOR_DB_PATH}'.",
        )

    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="La question ne peut pas être vide.")

    try:
        answer, documents, metadatas = rag_instance.ask_rag(question)
        sources = [
            SourceArticle(document=doc, metadata=meta)
            for doc, meta in zip(documents, metadatas)
        ]
        return AskResponse(answer=answer, sources=sources)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Static files & SPA fallback ───────────────────────

app.mount("/static", StaticFiles(directory="frontend"), name="static")


@app.get("/")
async def serve_index():
    """Sert la page d'accueil."""
    return FileResponse("frontend/index.html")


# ── Main ──────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
