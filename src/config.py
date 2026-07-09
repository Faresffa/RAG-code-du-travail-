import os
from dotenv import load_dotenv

load_dotenv()

EMBEDDING_MODEL_NAME = "distiluse-base-multilingual-cased-v2"
LLM_MODEL_NAME = "llama-3.3-70b-versatile"
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODERATION_MODEL = "openai/gpt-oss-safeguard-20b"