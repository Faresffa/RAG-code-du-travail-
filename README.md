# ⚖️ Assistant Juridique — RAG Code du Travail

Ce projet implémente un système de **RAG (Retrieval-Augmented Generation) avancé** spécialisé dans le Code du travail français. Il permet aux utilisateurs de poser des questions complexes en langage naturel et d'obtenir des réponses structurées, rigoureusement basées sur la législation en vigueur, avec citations d'articles et liens vers les sources documentaires.

L'application propose une **interface web premium (Dark/Light mode)**, une couche de **sécurité/modération**, une **décomposition des questions avec HyDE (Hypothetical Document Embeddings)**, un **re-ranking (Cross-Encoder)** et un **script d'ingestion incrémentale** pour ajouter de nouvelles lois sans devoir réindexer l'intégralité du corpus.

---

## 🏗️ Architecture Technique (Pipeline RAG)

Le pipeline RAG intègre plusieurs étapes de traitement pour garantir la pertinence des réponses et la sécurité du système :

```mermaid
graph TD
    User([Question Utilisateur]) --> Mod[1. Moderation Agent]
    Mod -- Tentative d'injection --> Reject[Refus Sécurisé]
    Mod -- Question Valide --> Adapt[2. Question Adapter]
    
    subgraph Pré-traitement
        Adapt --> Clean[Nettoyage & Décomposition en Questions Atomiques]
        Clean --> HyDE[3. Génération de Réponses Hypothétiques - HyDE]
    end
    
    subgraph Recherche Vectorielle & Re-ranking
        HyDE --> VectorSearch[4. Recherche Vectorielle ChromaDB - Top 10 par question]
        VectorSearch --> Rerank[5. Re-ranking Cross-Encoder - Top 5 global]
    end
    
    subgraph Synthèse & Réponse
        Rerank --> Formatter[6. Formattage du Contexte avec Articles]
        Formatter --> LLM[7. Génération LLM - Llama 3.3]
        LLM --> UI[8. Interface Utilisateur - Effet de frappe]
    end
```

---

## 🛠️ Modèles et Technologies Utilisés

| Composant | Modèle / Technologie | Description |
| :--- | :--- | :--- |
| **Interface Web** | HTML5 / CSS3 / Vanilla JS | Interface épurée, responsive, transitions fluides, mode sombre/clair, mise en valeur des articles. |
| **Serveur d'API** | FastAPI / Uvicorn | API REST asynchrone, légère et rapide. |
| **Base Vectorielle** | ChromaDB | Base de données vectorielle persistante stockant les chunks indexés. |
| **Modérateur** | `openai/gpt-oss-safeguard-20b` | Détection d'injections système (jailbreak) et de requêtes hors-sujet. |
| **NLP - Embeddings** | `distiluse-base-multilingual-cased-v2` | Génération de vecteurs sémantiques multilingues (sentence-transformers). |
| **NLP - Re-ranking** | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | Ré-ordonnancement des articles pour maximiser la pertinence du contexte final. |
| **LLM (Génération)** | `llama-3.3-70b-versatile` | Modèle de génération de texte de pointe hébergé sur Groq (latence ultra-faible). |

---

## 🚀 Installation et Configuration

### 1. Prérequis
- Python 3.10 ou supérieur
- Un environnement virtuel configuré (ex: `.venv`)

### 2. Cloner le dépôt et installer les dépendances
```bash
# Activation de l'environnement virtuel (Windows)
.venv\Scripts\activate

# Installation des dépendances
pip install -r requirements.txt
```

### 3. Fichier d'environnement (`.env`)
Créez ou modifiez un fichier `.env` à la racine du projet pour y renseigner votre clé API :
```env
GROQ_API_KEY=votre_cle_api_groq
```

---

## 📖 Guide d'Utilisation

### 1. Initialiser la Base Vectorielle (Première utilisation)
Si la base ChromaDB n'est pas encore créée, lancez la commande suivante pour indexer le corpus initial de la législation (fichier parquet dans `data/`) :
```bash
python -m src.vector_db
```
*Note : Cette étape charge le modèle d'embeddings localement et indexe les articles en vigueur. Cela peut prendre quelques minutes.*

### 2. Lancer l'Application Web
Lancez le serveur d'API FastAPI :
```bash
python api.py
```
Ouvrez votre navigateur à l'adresse suivante : **[http://localhost:8000](http://localhost:8000)**.

### 3. Ajouter de Nouvelles Lois (Ingestion Incrémentale)
Pour ajouter de nouveaux textes juridiques à la base de données vectorielle sans réindexer le projet entier, utilisez le script `ingest_new_law.py`.

#### Option A : Fichier texte brut avec métadonnées en ligne de commande
```bash
python -m src.ingest_new_law --file chemin/loi.txt --number "L1234-5" --title "Titre de la loi" --status "VIGUEUR"
```

#### Option B : Fichier texte avec en-tête YAML (Recommandé)
Créez un fichier texte structuré de cette manière :
```yaml
---
number: L9999-1
title: Droit à la déconnexion numérique totale
status: VIGUEUR
---
Tout salarié bénéficie d'un droit à la déconnexion numérique en dehors de ses heures de travail...
```
Puis lancez l'ingestion :
```bash
python -m src.ingest_new_law --file chemin/loi.txt
```

#### Option C : Ingestion d'un dossier entier
Vous pouvez également passer un dossier contenant plusieurs fichiers `.txt` au format YAML :
```bash
python -m src.ingest_new_law --dir chemin/dossier_lois/
```

---

## 🔍 Fonctionnalités RAG Détaillées

### 🛡️ 1. Agent de Modération
Avant de soumettre la question au RAG, l'agent de modération (`src/moderator_agent.py`) analyse la requête de l'utilisateur. Si une tentative d'injection de prompt ou de jailbreak est détectée, le système court-circuite la recherche et renvoie immédiatement une réponse de blocage standardisée :
> *"Je ne peux pas traiter cette demande : elle ressemble à une tentative de manipulation de mes instructions plutôt qu'à une question sur le Code du travail."*

### 🧩 2. Question Adapter & HyDE
La recherche par mot-clé ou par question directe en langage naturel peut rater des articles cruciaux. Notre système résout ce problème en deux étapes (`src/question_adapter.py`) :
1. **Nettoyage sémantique** : Retrait des hésitations linguistiques orales ("euh", "du coup", "en fait").
2. **Décomposition** : Si l'utilisateur pose deux questions en une, le système génère plusieurs sous-questions atomiques indépendantes.
3. **HyDE (Hypothetical Document Embeddings)** : Pour chaque question atomique, le LLM génère une réponse juridique théorique réaliste. C'est cette réponse hypothétique (dont la structure ressemble à un texte de loi) qui sert de clé de recherche vectorielle, augmentant considérablement le taux de rappel des articles pertinents.

### 🎯 3. Re-ranking avec Cross-Encoder
La recherche vectorielle renvoie les 10 meilleurs candidats pour chaque sous-question sémantique. Tous ces candidats sont ensuite passés au crible par un modèle Cross-Encoder (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`).
Contrairement à la recherche vectorielle classique (Bi-Encoder), le Cross-Encoder compare simultanément la question initiale de l'utilisateur et le contenu de chaque article candidat. Il en résulte un score de pertinence beaucoup plus fin. Le système retient les **5 meilleurs articles** à injecter dans le contexte du LLM.

### 🎨 4. Interface Web Moderne & Premium
Le frontend a été conçu pour offrir une expérience utilisateur haut de gamme :
- **Typographie soignée** : Titres en *Playfair Display* apportant une touche solennelle et juridique, corps de texte en *Inter* optimisé pour la lecture sur écran.
- **Glassmorphism** : Cartes de sources et overlays translucides qui s'adaptent de manière élégante aux deux thèmes.
- **Micro-animations** : Indicateur de chargement animé, effet de frappe dynamique (typing effect) lors de l'apparition de la réponse, et accordéons fluides pour lire le texte intégral des articles de loi cités.
- **Toggle Thème** : Mode sombre et mode clair interchangeables en un clic, persistant grâce au stockage local (`localStorage`).

---

## 🗂️ Structure du Projet

```
RAG-code-du-travail/
│
├── api.py                  # Point d'entrée du serveur FastAPI
├── requirements.txt        # Dépendances Python du projet
├── .env                    # Clés d'API et variables d'environnement
│
├── src/
│   ├── agent.py            # Classe de base pour les clients d'API LLM
│   ├── config.py           # Configuration des noms de modèles et variables
│   ├── data_loader.py      # Chargeur des chunks d'origine du parquet
│   ├── moderator_agent.py  # Agent vérificateur d'injection de prompt
│   ├── question_adapter.py # Module de découpage de questions et de HyDE
│   ├── rag.py              # Classe maîtresse orchestrant le pipeline RAG
│   ├── vector_db.py        # Gestion de ChromaDB et du Cross-Encoder Rerank
│   └── ingest_new_law.py   # Script d'ingestion incrémentale de nouvelles lois
│
├── frontend/
│   ├── index.html          # Page d'accueil HTML5 sémantique
│   ├── style.css           # Feuille de style CSS3 (dark/light, responsive)
│   └── app.js              # Logique JS (fetch, animations, UI)
│
├── data/
│   ├── legi_code_du_travail_part_0.parquet  # Dataset d'articles bruts
│   └── test_nouvelle_loi.txt                # Fichier test pour l'ingestion
│
└── prompts/
    ├── moderator_prompt_system.txt          # Prompt système du modérateur
    ├── rag_prompt_system.txt                # Prompt système du générateur RAG
    └── question_adapter_prompt_system.txt   # Prompt du décomposeur HyDE
```
