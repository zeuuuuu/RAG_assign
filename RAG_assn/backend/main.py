from fastapi import FastAPI, HTTPException, File, UploadFile, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
import os
import time
from typing import Optional
from fastapi.middleware.cors import CORSMiddleware
import shutil
from pathlib import Path

# Correct base path
BASE_DIR = os.path.dirname(os.path.dirname(__file__))

app = FastAPI(
    title="PDF RAG Question Answering System",
    description="Full RAG with LLM synthesis and Source citation",
    version="1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static files under /static so API routes are reachable
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "frontend")), name="static")

# Import rag pipeline
from rag_pipeline import rag  

# PDFs folder
UPLOAD_DIR = Path(BASE_DIR) / "PDFs"
UPLOAD_DIR.mkdir(exist_ok=True)

class Question(BaseModel):
    text: str

# Global timing trackers
index_build_time_ms: Optional[float] = None
last_retrieval_time_ms: Optional[float] = None
last_query_text: Optional[str] = None


def rebuild_index():
    """Rebuild FAISS index + chunks from current PDFs in folder"""
    global index_build_time_ms
    pdf_files = list(UPLOAD_DIR.glob("*.pdf"))
    count = len(pdf_files)
    print(f"Rebuilding RAG index from {count} PDF(s)...")

    start = time.time()
    rag.build_index(pdf_folder=str(UPLOAD_DIR))  # This resets rag.chunks and rag.index
    end = time.time()

    index_build_time_ms = round((end - start) * 1000, 2)
    print(f"RAG index rebuilt in {index_build_time_ms} ms")


@app.get("/", response_class=HTMLResponse)
async def root():
    index_path = os.path.join(BASE_DIR, "frontend", "index.html")
    if not os.path.exists(index_path):
        return "<h1>Error: frontend/index.html not found!</h1>"
    with open(index_path, "r", encoding="utf-8") as f:
        return f.read()


# UPLOAD PDF → Save + Rebuild Index
@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        return JSONResponse({"error": "Only PDF files allowed"}, status_code=400)

    file_path = UPLOAD_DIR / file.filename
    if file_path.exists():
        return JSONResponse({"warning": "File already exists, overwriting..."}, status_code=200)

    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    rebuild_index()
    return {"filename": file.filename, "status": "uploaded & indexed"}


# DELETE PDF → Remove file + Rebuild Index
@app.delete("/delete")
async def delete_pdf(filename: str = Form(...)):
    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        return JSONResponse({"error": "File not found"}, status_code=404)

    file_path.unlink()
    rebuild_index()  # Critical: clears index if no PDFs remain
    return {"status": "deleted", "filename": filename}


# LIST UPLOADED PDFs
@app.get("/files")
async def list_files():
    files = [f.name for f in UPLOAD_DIR.iterdir() if f.suffix.lower() == ".pdf"]
    return {"files": sorted(files)}


# ASK QUESTION
@app.post("/ask")
async def ask_question(q: Question):
    global last_retrieval_time_ms, last_query_text

    if not q.text or not q.text.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    last_query_text = q.text.strip()

    # Check if any PDFs are loaded
    if not hasattr(rag, "chunks") or len(rag.chunks) == 0:
        return {
            "answer": "No PDFs have been uploaded yet. Please upload a document first!",
            "sources": [],
            "timing_ms": {
                "retrieval_ms": 0,
                "index_build_ms": index_build_time_ms or 0
            }
        }

    try:
        start = time.time()
        result = rag.ask(last_query_text)
        end = time.time()
        last_retrieval_time_ms = round((end - start) * 1000, 2)

        print(f"Query: {last_query_text!r} → Answered in {last_retrieval_time_ms} ms")

        return {
            "answer": str(result.get("answer", "No answer generated.")),
            "sources": result.get("sources", []),
            "timing_ms": {
                "retrieval_ms": last_retrieval_time_ms,
                "index_build_ms": index_build_time_ms or 0
            }
        }

    except Exception as e:
        print(f"Error in /ask: {e}")
        return {
            "answer": "Sorry, something went wrong while processing your question.",
            "sources": [],
            "timing_ms": {
                "retrieval_ms": last_retrieval_time_ms or 0,
                "index_build_ms": index_build_time_ms or 0
            }
        }


# HEALTH CHECK
@app.get("/health")
async def health():
    chunks_count = getattr(rag.index, "ntotal", 0) if hasattr(rag, "index") and rag.index else 0
    pdfs_loaded = bool(getattr(rag, "chunks", None)) and len(rag.chunks) > 0

    return {
        "status": "OK",
        "pdf_count": len(list(UPLOAD_DIR.glob("*.pdf"))),
        "chunks_in_index": chunks_count,
        "pdfs_loaded": pdfs_loaded,
        "index_build_time_ms": index_build_time_ms,
        "last_retrieval_time_ms": last_retrieval_time_ms,
        "last_query": last_query_text
    }