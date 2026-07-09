"""Script d'ingestion incrementale de nouvelles lois dans la base vectorielle.

Usage :
    # Avec un fichier texte (metadonnees en arguments) :
    python -m src.ingest_new_law --file loi.txt --number L1234-5 --title "Titre" --status VIGUEUR

    # Avec un fichier contenant un en-tete YAML :
    python -m src.ingest_new_law --file loi.txt

    # Avec un dossier entier de fichiers :
    python -m src.ingest_new_law --dir nouvelles_lois/

Format des fichiers avec en-tete YAML :
    ---
    number: L1234-5
    title: Duree du travail
    status: VIGUEUR
    ---
    Texte de l'article ici...
"""

import argparse
import hashlib
import sys
from pathlib import Path

from src.vector_db import VectorDB

# Taille de chunk calibree sur les donnees existantes (moyenne ~955 chars, mediane ~770)
CHUNK_SIZE = 900
CHUNK_OVERLAP = 100
VECTOR_DB_PATH = "chroma_code_du_travail"


# ── Parsing du fichier ────────────────────────────────

def parse_law_file(file_path: Path, cli_meta: dict | None = None) -> dict:
    """Lit un fichier de loi et extrait le texte + les metadonnees.

    Si le fichier contient un en-tete YAML (entre ---), les metadonnees
    sont extraites de l'en-tete. Sinon, elles doivent etre fournies
    via *cli_meta*.
    """
    content = file_path.read_text(encoding="utf-8")

    metadata = {}
    body = content

    # Tenter de parser un en-tete YAML
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            header = parts[1].strip()
            body = parts[2].strip()
            for line in header.splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    metadata[key.strip()] = value.strip()

    # Les arguments CLI ecrasent l'en-tete YAML
    if cli_meta:
        for key, value in cli_meta.items():
            if value is not None:
                metadata[key] = value

    # Valider les champs obligatoires
    required = ["number"]
    missing = [f for f in required if f not in metadata]
    if missing:
        raise ValueError(
            f"Metadonnees manquantes pour {file_path.name}: {', '.join(missing)}. "
            f"Ajoutez un en-tete YAML ou passez --number en argument."
        )

    # Valeurs par defaut
    metadata.setdefault("title", "")
    metadata.setdefault("status", "VIGUEUR")
    metadata.setdefault("subtitles", "")

    return {"text": body, "metadata": metadata}


# ── Chunking ──────────────────────────────────────────

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Decoupe un texte en morceaux de *chunk_size* caracteres avec *overlap*.

    Le decoupage tente de couper sur les fins de phrases (. ou \\n)
    pour ne pas couper au milieu d'une phrase.
    """
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size

        # Si on n'est pas au bout, chercher un point de coupure propre
        if end < len(text):
            # Chercher le dernier saut de ligne ou point dans la zone
            best_cut = text.rfind("\n", start + chunk_size // 2, end)
            if best_cut == -1:
                best_cut = text.rfind(". ", start + chunk_size // 2, end)
            if best_cut != -1:
                end = best_cut + 1

        chunks.append(text[start:end].strip())

        # Avancer avec overlap
        start = end - overlap
        if start >= len(text):
            break

    # Retirer les chunks vides
    return [c for c in chunks if c]


# ── Construction des chunks pour ChromaDB ─────────────

def build_chunks(law_data: dict) -> list[dict]:
    """Transforme un article parse en chunks prets pour VectorDB.add_chunks()."""
    meta = law_data["metadata"]
    text = law_data["text"]
    number = meta["number"]

    # Generer un doc_id deterministe
    doc_id = f"NEW_{hashlib.md5(f'{number}_{text[:100]}'.encode()).hexdigest()[:12]}"

    # Decouper le texte
    text_chunks = chunk_text(text)

    chunks = []
    for i, chunk_text_content in enumerate(text_chunks, 1):
        chunk_id = f"{doc_id}_{i}"

        # Formater le chunk_text comme dans le parquet existant :
        # "Code du travail - Article {number}\n{title}\n{texte}"
        formatted_text = f"Code du travail - Article {number}"
        if meta.get("title"):
            formatted_text += f"\n{meta['title']}"
        if meta.get("subtitles"):
            formatted_text += f"\n{meta['subtitles']}"
        formatted_text += f"\n{chunk_text_content}"

        chunks.append({
            "chunk_id": chunk_id,
            "chunk_text": formatted_text,
            "metadata": {
                "doc_id": doc_id,
                "number": number,
                "title": meta.get("title", ""),
                "subtitles": meta.get("subtitles", ""),
                "status": meta.get("status", "VIGUEUR"),
                "text": text,  # texte complet de l'article
            },
        })

    return chunks


# ── Point d'entree ────────────────────────────────────

def ingest_file(file_path: Path, vector_db: VectorDB, cli_meta: dict | None = None):
    """Ingere un seul fichier de loi."""
    print(f"\n--- Traitement de : {file_path.name}")

    law_data = parse_law_file(file_path, cli_meta)
    chunks = build_chunks(law_data)

    print(f"    Article {law_data['metadata']['number']} | "
          f"{len(chunks)} chunk(s) | "
          f"status={law_data['metadata']['status']}")

    nb = vector_db.add_chunks(chunks)
    return nb


def main():
    parser = argparse.ArgumentParser(
        description="Ingestion incrementale de nouvelles lois dans la base vectorielle."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--file", type=str, help="Chemin vers un fichier de loi (.txt)")
    group.add_argument("--dir", type=str, help="Chemin vers un dossier de fichiers de loi")

    parser.add_argument("--number", type=str, help="Numero de l'article (ex: L1234-5)")
    parser.add_argument("--title", type=str, help="Titre de l'article")
    parser.add_argument("--status", type=str, default=None, help="Statut (defaut: VIGUEUR)")
    parser.add_argument("--subtitles", type=str, default=None, help="Sous-titres")
    parser.add_argument("--db-path", type=str, default=VECTOR_DB_PATH, help="Chemin de la base vectorielle")

    args = parser.parse_args()

    cli_meta = {
        "number": args.number,
        "title": args.title,
        "status": args.status,
        "subtitles": args.subtitles,
    }
    # Retirer les cles None pour ne pas ecraser les valeurs YAML
    cli_meta = {k: v for k, v in cli_meta.items() if v is not None}

    # Charger la base vectorielle existante
    print(f"[...] Chargement de la base vectorielle ({args.db_path})...")
    vector_db = VectorDB(vector_db_path=args.db_path)

    # Collecter les fichiers
    if args.file:
        files = [Path(args.file)]
    else:
        dir_path = Path(args.dir)
        if not dir_path.is_dir():
            print(f"[ERREUR] Le dossier '{args.dir}' n'existe pas.")
            sys.exit(1)
        files = sorted(dir_path.glob("*.txt"))
        if not files:
            print(f"[ERREUR] Aucun fichier .txt trouve dans '{args.dir}'.")
            sys.exit(1)

    # Ingerer chaque fichier
    total = 0
    for file_path in files:
        if not file_path.exists():
            print(f"[ERREUR] Fichier introuvable : {file_path}")
            continue
        total += ingest_file(file_path, vector_db, cli_meta if cli_meta else None)

    print(f"\n{'='*40}")
    print(f"[TERMINE] {total} chunk(s) ajoute(s) au total depuis {len(files)} fichier(s).")


if __name__ == "__main__":
    main()
