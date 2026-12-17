"""BM25 + TF-IDF vector retrieval + RRF + optional cross-encoder reranking."""
import json, re, sys
from pathlib import Path
from collections import defaultdict
ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT/"task1_ingestion"/"indexed_chunks.json"

def load_chunks():
    if not CHUNKS.exists():
        from task1_ingestion.ingest import ingest_files
        ingest_files()
    return json.loads(CHUNKS.read_text(encoding="utf-8"))

def tokens(text):
    return re.findall(r"[a-z0-9-]+", text.lower())

class HybridSearch:
    def __init__(self, chunks):
        self.chunks = chunks
        corpus = [tokens(c["text"]) for c in chunks]
        try:
            from rank_bm25 import BM25Okapi
            self.bm25 = BM25Okapi(corpus)
        except ImportError:
            self.bm25 = None
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.vectorizer = TfidfVectorizer(token_pattern=r"(?u)\b[\w-]+\b")
        self.matrix = self.vectorizer.fit_transform([c["text"] for c in chunks]) if chunks else None

    def _rank(self, scores, top_k):
        return [i for i in sorted(range(len(scores)), key=lambda i: float(scores[i]), reverse=True)[:top_k] if scores[i] > 0]

    def bm25_search(self, query, top_k=20):
        if not self.chunks: return []
        if self.bm25:
            scores = self.bm25.get_scores(tokens(query))
        else:
            q = set(tokens(query))
            scores = [sum(t in q for t in tokens(c["text"])) for c in self.chunks]
        return self._rank(scores, top_k)

    def vector_search(self, query, top_k=20):
        if self.matrix is None: return []
        qv = self.vectorizer.transform([query])
        scores = (self.matrix @ qv.T).toarray().ravel()
        return self._rank(scores, top_k)

    def hybrid_search(self, query, top_k=20, k=60):
        """Reciprocal Rank Fusion: score(d)=sum(1/(k+rank))."""
        fused = defaultdict(float)
        for ranking in (self.bm25_search(query, top_k), self.vector_search(query, top_k)):
            for rank, idx in enumerate(ranking, 1):
                fused[idx] += 1.0/(k+rank)
        return [i for i,_ in sorted(fused.items(), key=lambda x:x[1], reverse=True)[:top_k]]

    def rerank(self, query, candidates, keep=5):
        candidates = candidates[:20]
        try:
            from sentence_transformers import CrossEncoder
            if not hasattr(self, "_cross_encoder"):
                self._cross_encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
            pairs = [[query, self.chunks[i]["text"]] for i in candidates]
            scores = self._cross_encoder.predict(pairs)
            return [i for i,_ in sorted(zip(candidates,scores), key=lambda x:float(x[1]), reverse=True)[:keep]]
        except Exception:
            # Deterministic lexical fallback so the project runs without model downloads.
            q=set(tokens(query))
            scored=[(i, len(q & set(tokens(self.chunks[i]["text"])))) for i in candidates]
            return [i for i,_ in sorted(scored,key=lambda x:x[1],reverse=True)[:keep]]

    def texts(self, ids):
        return [self.chunks[i] for i in ids]

def run_benchmark():
    chunks=load_chunks(); engine=HybridSearch(chunks)
    tests=[
      ("What is annual leave entitlement?", "company_policy.pdf"),
      ("What is policy code HR-204?", "company_policy.pdf"),
      ("How early should leave be requested?", "company_policy.pdf"),
      ("How many days can be carried forward?", "company_policy.pdf"),
      ("What is the standard working schedule?", "employee_handbook.docx"),
      ("How many remote days can staff request?", "employee_handbook.docx"),
      ("Where should hazards be reported?", "scanned_safety_policy.pdf"),
      ("What is safety code SAFE-101?", "scanned_safety_policy.pdf"),
      ("What leave balance does employee 1002 have?", "leave_data.xlsx"),
      ("Which department has 24 staff?", "leave_data.xlsx"),
    ]
    methods={"BM25":engine.bm25_search,"Vector":engine.vector_search,"Hybrid":engine.hybrid_search}
    hits={name:0 for name in methods}; hits["Hybrid + reranker"]=0
    print("Question | BM25 | Vector | Hybrid | Hybrid+rerank")
    for q,source in tests:
        row=[]
        for name,fn in methods.items():
            ids=fn(q,20); ok=any(engine.chunks[i]["source"]==source for i in ids[:3])
            hits[name]+=int(ok); row.append("Y" if ok else "N")
        ids=engine.rerank(q,engine.hybrid_search(q,20),5)
        ok=any(engine.chunks[i]["source"]==source for i in ids[:3])
        hits["Hybrid + reranker"]+=int(ok); row.append("Y" if ok else "N")
        print(q,"|"," | ".join(row))
    print("Hit rate @3:", " | ".join(f"{k} {v}/10" for k,v in hits.items()))
    print("Note: benchmark scores are measured from this included sample corpus; they are not guaranteed to match the assessment's illustrative expected output.")

if __name__=="__main__": run_benchmark()
