import os
from dotenv import load_dotenv

load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
MODEL_NAME = "gemini-flash-lite-latest"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384

CHUNK_SIZE = 700
CHUNK_OVERLAP = 100
MAX_RESUMES = 5

ATS_WEIGHT = 0.80
SEMANTIC_WEIGHT = 0.20

DATABASE_PATH = "database/resume_ai.db"
