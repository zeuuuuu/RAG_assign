import faiss
import numpy as np
from typing import List, Dict, Optional
from loaders.pdf_loader import load_all_pdfs
from embeddings.embedder import chunk_text, embed_texts
from llm import ask_llm


class RAGSystem:
    def __init__(self):
        self.index = None
        self.chunks: List[str] = []
        self.metadata: List[Dict] = []
        self.dimension = 384

    # -----------------------------
    # Build FAISS index
    # -----------------------------
    def build_index(self, pdf_folder: str):
        docs = load_all_pdfs(pdf_folder)

        all_chunks = []
        all_meta = []

        for text, company, filename, page in docs:
            for chunk in chunk_text(text):
                all_chunks.append(chunk)
                all_meta.append({
                    "company": company,
                    "file": filename,
                    "page": page
                })

        if not all_chunks:
            return

        embeddings = embed_texts(all_chunks)

        self.index = faiss.IndexFlatL2(self.dimension)
        self.index.add(embeddings.astype("float32"))

        self.chunks = all_chunks
        self.metadata = all_meta

    # -----------------------------
    # Query classification helpers
    # -----------------------------
    def is_comparison_query(self, question: str) -> bool:
        keywords = ["compare", "difference", "all companies", "between", "across"]
        q = question.lower()
        return any(k in q for k in keywords)

    def extract_company_from_question(
        self, question: str, companies: List[str]
    ) -> Optional[str]:
        q = question.lower()
        for c in companies:
            if c.lower() in q:
                return c
        return None

    # -----------------------------
    # Ask pipeline
    # -----------------------------
    def ask(self, question: str, k: int = 5):
        if not self.index or self.index.ntotal == 0:
            return {"answer": "No documents indexed.", "sources": []}

        is_compare = self.is_comparison_query(question)
        search_k = 30 if is_compare else k

        q_vec = embed_texts([question])
        _, I = self.index.search(q_vec.astype("float32"), search_k)

        grouped_context: Dict[str, List[str]] = {}
        sources = []

        known_companies = list(
            set(m["company"] for m in self.metadata if m["company"] != "UNKNOWN_COMPANY")
        )

        company_from_question = self.extract_company_from_question(
            question, known_companies
        )

        # -----------------------------
        # Retrieve + filter chunks
        # -----------------------------
        for idx in I[0]:
            meta = self.metadata[idx]

            
            if company_from_question and meta["company"] != company_from_question:
                continue

            company = meta["company"]
            grouped_context.setdefault(company, [])
            grouped_context[company].append(self.chunks[idx])

            sources.append({
                "company": company,
                "file": meta["file"],
                "page": meta["page"],
                "snippet": self.chunks[idx][:200] + "..."
            })

        if not grouped_context:
            if company_from_question:
                return {
                    "answer": f"No information found for {company_from_question} in the uploaded documents.",
                    "sources": []
                }
            return {
                "answer": "No relevant information found in the uploaded documents.",
                "sources": []
            }

        # -----------------------------
        # Build context
        # -----------------------------
        context_blocks = []
        for company, texts in grouped_context.items():
            block = f"Company: {company}\n" + "\n".join(texts[:5])
            context_blocks.append(block)

        context = "\n\n---\n\n".join(context_blocks)

        # -----------------------------
        # Prompt
        # -----------------------------
        prompt = f"""
You are an insurance policy analyst.

STRICT RULES:
- Use ONLY the provided context.
- If the question mentions a specific company, answer ONLY for that company.
- Do NOT include other companies.
- If information is missing, say "Not mentioned".
- Do NOT infer or assume anything.

Context:
{context}

Question:
{question}

Answer (concise, factual):
"""

        answer = ask_llm(prompt, max_tokens=300)

        return {
            "answer": answer,
            "sources": sources
        }


# Global instance
rag = RAGSystem()
