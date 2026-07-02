#!/usr/bin/env python3
"""RAG Pipeline — Knowledge base embedding and retrieval."""

import os, json, re, hashlib
from pathlib import Path


class RAGRetriever:
    """
    Lightweight RAG: loads knowledge base markdown files,
    chunks by topic, retrieves via keyword+semantic matching.
    """

    def __init__(self, kb_dir=None):
        self.kb_dir = Path(kb_dir or os.path.join(Path(__file__).parent.parent, "data", "knowledge_base"))
        self.chunks = []
        self._load_knowledge_base()

    def _load_knowledge_base(self):
        if not self.kb_dir.exists():
            return

        for md_file in sorted(self.kb_dir.glob("*.md")):
            with open(md_file, encoding="utf-8", errors="replace") as f:
                content = f.read()

            sections = re.split(r"\n## ", content)
            for section in sections:
                lines = section.strip().split("\n")
                heading = lines[0].strip().replace("#", "").strip() if lines else "general"
                body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""

                if body:
                    self.chunks.append({
                        "source": md_file.name,
                        "heading": heading,
                        "content": body,
                        "id": hashlib.md5((heading + body[:100]).encode()).hexdigest()[:8],
                    })

        print(f"RAG: Loaded {len(self.chunks)} chunks from {len(list(self.kb_dir.glob('*.md')))} files")

    def query(self, query_text, top_k=3):
        if not self.chunks:
            return []

        query_lower = query_text.lower()
        query_words = set(re.findall(r"[a-z]+", query_lower))

        disease_keywords = {"flu", "bird", "gumboro", "ranikhet", "coryza", "fowl", "coccidi", "salmon", "crd", "newcastle", "respiratory", "diarrhea", "vaccine", "symptom"}
        feed_keywords = {"feed", "daana", "charah", "corn", "maize", "soy", "protein", "nutrition", "starter", "grower", "finisher", "pellet", "cost"}
        market_keywords = {"price", "market", "mandi", "bhav", "rate", "festival", "sankranti", "diwali", "demand"}
        transport_keywords = {"transport", "truck", "route", "road", "delay", "kadapa", "hyderabad", "chennai"}

        scored = []
        for chunk in self.chunks:
            score = 0
            chunk_text = (chunk["heading"] + " " + chunk["content"]).lower()
            chunk_words = set(re.findall(r"[a-z]+", chunk_text))
            overlap = query_words & chunk_words
            score += len(overlap) * 2

            if query_words & disease_keywords and any(kw in chunk["source"] for kw in ["disease"]):
                score += 5
            if query_words & feed_keywords and any(kw in chunk["source"] for kw in ["feed", "nutrition"]):
                score += 5
            if query_words & market_keywords and any(kw in chunk["source"] for kw in ["mandi"]):
                score += 5
            if query_words & transport_keywords and any(kw in chunk["source"] for kw in ["mandi"]):
                score += 3

            phrases = re.findall(r'"[^"]+"', query_text)
            for phrase in phrases:
                if phrase.strip('"').lower() in chunk_text:
                    score += 10

            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)

        results = []
        for score, chunk in scored[:top_k]:
            snippet = chunk["content"][:300]
            qwords = list(query_words)
            for qw in qwords:
                idx = snippet.lower().find(qw)
                if idx > 0:
                    start = max(0, idx - 40)
                    end = min(len(snippet), idx + 60)
                    snippet = "..." + snippet[start:end] + "..."
                    break

            results.append({
                "source": chunk["source"],
                "heading": chunk["heading"],
                "snippet": snippet,
                "relevance_score": score,
                "chunk_id": chunk["id"],
            })

        return results
