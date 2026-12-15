import os
import re
import math
import glob
from typing import List, Dict, Any, Optional
from sqlmodel import Session, select
from app.core.config import settings
from app.db import engine
from app.models.rag_chunk import RAGChunk


class DocumentChunk:
    def __init__(
        self,
        doc_id: str,
        title: str,
        content: str,
        concept_id: Optional[str] = None,
        student_id: Optional[str] = None,
        document_id: Optional[str] = None,
    ):
        self.doc_id = doc_id
        self.title = title
        self.content = content
        self.concept_id = concept_id
        self.student_id = student_id  # None = course material (global); str = student-specific
        self.document_id = document_id  # Links to Document model
        self.vector_dict: Dict[str, float] = {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "content": self.content,
            "concept_id": self.concept_id or "general",
            "student_id": self.student_id or "",
            "document_id": self.document_id or "",
        }


class RAGPipeline:
    def __init__(self):
        self.chunks: List[DocumentChunk] = []     # Global course material chunks
        self.student_chunks: Dict[str, List[DocumentChunk]] = {}  # Per-student document chunks
        self.vocab: Dict[str, int] = {}
        self.idf: Dict[str, float] = {}
        self._is_indexed = False
        self._azure_indexed = False

    def _tokenize(self, text: str) -> List[str]:
        return re.findall(r'\b[a-zA-Z0-9_-]{2,}\b', text.lower())

    def chunk_text(self, text: str, chunk_size: int = 400, overlap: int = 80) -> List[str]:
        """Split text into overlapping word chunks preserving sentence boundaries where possible."""
        words = text.split()
        if len(words) <= chunk_size:
            return [text.strip()]
        
        chunks = []
        start = 0
        while start < len(words):
            end = min(start + chunk_size, len(words))
            chunk_words = words[start:end]
            chunks.append(" ".join(chunk_words).strip())
            if end == len(words):
                break
            start += (chunk_size - overlap)
        return chunks

    def _build_local_index(self):
        """Index all markdown notes in course_material directory into local hybrid vector/keyword store."""
        self.chunks.clear()
        self.vocab.clear()
        self.idf.clear()
        
        material_files = glob.glob(os.path.join(settings.COURSE_MATERIAL_DIR, "*.md"))
        material_files += glob.glob(os.path.join(settings.COURSE_MATERIAL_DIR, "*.txt"))
        doc_count = 0
        doc_term_freqs = []

        for file_path in material_files:
            filename = os.path.basename(file_path)
            title = filename.replace(".md", "").replace(".txt", "").replace("_", " ").title()
            
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    full_text = f.read()
                
                raw_chunks = self.chunk_text(full_text)
                for idx, chunk_str in enumerate(raw_chunks):
                    safe_filename = re.sub(r'[^a-zA-Z0-9_]', '_', filename.replace(".md", "").replace(".txt", ""))
                    chunk_id = f"{safe_filename}_part{idx+1}"
                    chunk_obj = DocumentChunk(
                        doc_id=chunk_id,
                        title=f"{title} (Section {idx+1})",
                        content=chunk_str,
                        student_id=None,  # Global course material
                    )
                    self.chunks.append(chunk_obj)
                    
                    tokens = set(self._tokenize(chunk_str))
                    doc_term_freqs.append(tokens)
                    doc_count += 1
            except Exception as e:
                print(f"[RAGPipeline] Error reading {file_path}: {e}")

        # Compute TF-IDF IDF values
        self._compute_idf(doc_term_freqs)
        self._build_vectors(self.chunks)
        self._is_indexed = True

    def _compute_idf(self, doc_term_freqs: List):
        """Compute IDF scores from a list of sets of document terms."""
        if not doc_term_freqs:
            return
        doc_count = len(doc_term_freqs)
        all_terms = set()
        for doc_terms in doc_term_freqs:
            all_terms.update(doc_terms)
        
        for term in all_terms:
            doc_freq = sum(1 for doc_terms in doc_term_freqs if term in doc_terms)
            self.idf[term] = math.log(1.0 + (doc_count - doc_freq + 0.5) / (doc_freq + 0.5))

    def _build_vectors(self, chunks: List[DocumentChunk]):
        """Build TF-IDF weighted vector representations for chunks."""
        for chunk in chunks:
            tokens = self._tokenize(chunk.content)
            vec = {}
            for t in tokens:
                vec[t] = vec.get(t, 0) + 1
            norm = 0.0
            for t, count in vec.items():
                val = count * self.idf.get(t, 1.0)
                vec[t] = val
                norm += val * val
            norm = math.sqrt(norm) if norm > 0 else 1.0
            chunk.vector_dict = {t: v / norm for t, v in vec.items()}

    def index_student_document(
        self,
        document_id: str,
        student_id: str,
        text: str,
        title: str,
    ) -> int:
        """
        Index a student's uploaded document into the per-student RAG store.
        Returns the number of chunks indexed.
        """
        # Remove any existing chunks from this document
        if student_id in self.student_chunks:
            self.student_chunks[student_id] = [
                c for c in self.student_chunks[student_id]
                if c.document_id != document_id
            ]
        else:
            self.student_chunks[student_id] = []

        raw_chunks = self.chunk_text(text, chunk_size=350, overlap=70)
        new_chunks = []
        doc_term_freqs = []

        for idx, chunk_str in enumerate(raw_chunks):
            safe_doc_id = re.sub(r'[^a-zA-Z0-9_]', '_', document_id)
            chunk_id = f"std_{safe_doc_id}_part{idx+1}"
            chunk_obj = DocumentChunk(
                doc_id=chunk_id,
                title=f"{title} (Part {idx+1})",
                content=chunk_str,
                student_id=student_id,
                document_id=document_id,
            )
            new_chunks.append(chunk_obj)
            doc_term_freqs.append(set(self._tokenize(chunk_str)))

        # Update IDF with new terms and rebuild vectors
        # Merge existing IDF terms for simplicity (incremental approximation)
        all_freqs = doc_term_freqs
        for term_set in all_freqs:
            for term in term_set:
                if term not in self.idf:
                    self.idf[term] = 1.0  # Default weight for new terms

        self._build_vectors(new_chunks)
        self.student_chunks[student_id].extend(new_chunks)
        # Retrieval must survive a process restart.  Store the exact chunks that
        # were indexed, not only the uploaded binary file.
        with Session(engine) as session:
            existing = session.exec(select(RAGChunk).where(RAGChunk.document_id == document_id)).all()
            for chunk in existing:
                session.delete(chunk)
            for idx, chunk in enumerate(new_chunks):
                session.add(RAGChunk(id=chunk.doc_id, student_id=student_id, document_id=document_id, position=idx, title=chunk.title, content=chunk.content))
            session.commit()
        
        print(f"[RAGPipeline] Indexed {len(new_chunks)} chunks for student '{student_id}', doc '{document_id}'.")

        # Optionally sync to Azure Search
        if settings.is_azure_search_configured and settings.AI_MODE.lower() == "azure":
            self._sync_student_chunks_to_azure(new_chunks)

        return len(new_chunks)

    def remove_student_document(self, document_id: str, student_id: str):
        """Remove all chunks belonging to a specific document from the student's index."""
        if student_id in self.student_chunks:
            before = len(self.student_chunks[student_id])
            self.student_chunks[student_id] = [
                c for c in self.student_chunks[student_id]
                if c.document_id != document_id
            ]
            removed = before - len(self.student_chunks[student_id])
            print(f"[RAGPipeline] Removed {removed} chunks for doc '{document_id}' from student '{student_id}'.")
        with Session(engine) as session:
            stored = session.exec(select(RAGChunk).where(RAGChunk.document_id == document_id, RAGChunk.student_id == student_id)).all()
            chunk_ids = [chunk.id for chunk in stored]
            for chunk in stored:
                session.delete(chunk)
            session.commit()

        if settings.is_azure_search_configured and settings.AI_MODE.lower() == "azure":
            self._delete_student_chunks_from_azure(document_id, student_id, chunk_ids)

    @staticmethod
    def _odata_escape(value: str) -> str:
        return value.replace("'", "''")

    def _delete_student_chunks_from_azure(self, document_id: str, student_id: str, chunk_ids: List[str]):
        """Remove deleted student document chunks from Azure AI Search."""
        try:
            from azure.core.credentials import AzureKeyCredential
            from azure.search.documents import SearchClient

            client = SearchClient(
                endpoint=settings.AZURE_AI_SEARCH_ENDPOINT,
                index_name=settings.AZURE_AI_SEARCH_INDEX_NAME,
                credential=AzureKeyCredential(settings.AZURE_AI_SEARCH_KEY),
            )
            if not chunk_ids:
                safe_doc = self._odata_escape(document_id)
                safe_stu = self._odata_escape(student_id)
                results = client.search(
                    search_text="*",
                    filter=f"document_id eq '{safe_doc}' and student_id eq '{safe_stu}'",
                    select=["doc_id"],
                )
                chunk_ids = [r["doc_id"] for r in results if r.get("doc_id")]
            if chunk_ids:
                client.delete_documents(documents=[{"doc_id": cid} for cid in chunk_ids])
        except Exception as exc:
            print(f"[RAGPipeline] Warning deleting Azure Search chunks for doc '{document_id}': {exc}")

    def load_persisted_student_chunks(self):
        """Restore student-only retrieval state from SQLite after application restart."""
        self.student_chunks.clear()
        with Session(engine) as session:
            stored = session.exec(select(RAGChunk).order_by(RAGChunk.student_id, RAGChunk.document_id, RAGChunk.position)).all()
        restored = []
        for chunk in stored:
            value = DocumentChunk(doc_id=chunk.id, title=chunk.title, content=chunk.content, student_id=chunk.student_id, document_id=chunk.document_id)
            self.student_chunks.setdefault(chunk.student_id, []).append(value)
            restored.append(value)
        for chunk in restored:
            for token in self._tokenize(chunk.content):
                self.idf.setdefault(token, 1.0)
        self._build_vectors(restored)
        return len(restored)

    def _generate_azure_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate Azure OpenAI embeddings for text using the configured embedding deployment."""
        if not texts:
            return []

        from openai import AzureOpenAI

        client = AzureOpenAI(
            api_key=settings.AZURE_OPENAI_API_KEY,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_version=settings.AZURE_OPENAI_API_VERSION,
        )

        # Keep requests reasonably sized while preserving input order.
        embeddings: List[List[float]] = []
        batch_size = 16

        for start in range(0, len(texts), batch_size):
            batch = texts[start:start + batch_size]
            response = client.embeddings.create(
                model=settings.AZURE_OPENAI_EMBEDDING_DEPLOYMENT,
                input=batch,
            )
            batch_embeddings = [item.embedding for item in response.data]

            if len(batch_embeddings) != len(batch):
                raise RuntimeError(
                    "Azure OpenAI returned an unexpected number of embeddings."
                )

            embeddings.extend(batch_embeddings)

        if len(embeddings) != len(texts):
            raise RuntimeError(
                "Azure OpenAI returned an unexpected total number of embeddings."
            )

        return embeddings

    def _sync_student_chunks_to_azure(self, chunks: List[DocumentChunk]):
        """Upload student document chunks and their embeddings to Azure AI Search."""
        try:
            from azure.core.credentials import AzureKeyCredential
            from azure.search.documents import SearchClient
            client = SearchClient(
                endpoint=settings.AZURE_AI_SEARCH_ENDPOINT,
                index_name=settings.AZURE_AI_SEARCH_INDEX_NAME,
                credential=AzureKeyCredential(settings.AZURE_AI_SEARCH_KEY)
            )
            embeddings = self._generate_azure_embeddings([c.content for c in chunks])
            docs = []
            for chunk, embedding in zip(chunks, embeddings):
                doc = chunk.to_dict()
                doc["content_vector"] = embedding
                docs.append(doc)
            results = client.upload_documents(documents=docs)
            failed = [result for result in results if not result.succeeded]
            if failed:
                raise RuntimeError("Azure AI Search rejected one or more material sections.")
        except Exception as e:
            raise RuntimeError("Your material could not be indexed in Azure AI Search. Please try again shortly.") from e

    def sync_to_azure_search(self) -> Dict[str, Any]:
        """Creates Azure AI Search index schema if needed and uploads all curriculum chunks."""
        if not settings.is_azure_search_configured:
            return {"status": "skipped", "reason": "Azure AI Search not configured in .env"}

        try:
            from azure.core.credentials import AzureKeyCredential
            from azure.search.documents.indexes import SearchIndexClient
            from azure.search.documents.indexes.models import (
                SearchIndex,
                SimpleField,
                SearchableField,
                SearchField,
                SearchFieldDataType,
                VectorSearch,
                HnswAlgorithmConfiguration,
                VectorSearchProfile,
            )
            from azure.search.documents import SearchClient

            endpoint = settings.AZURE_AI_SEARCH_ENDPOINT
            key = settings.AZURE_AI_SEARCH_KEY
            index_name = settings.AZURE_AI_SEARCH_INDEX_NAME

            index_client = SearchIndexClient(endpoint=endpoint, credential=AzureKeyCredential(key))

            try:
                existing_index = index_client.get_index(index_name)
                field_names = {field.name for field in existing_index.fields}

                if "content_vector" not in field_names:
                    existing_index.fields.append(
                        SearchField(
                            name="content_vector",
                            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                            searchable=True,
                            vector_search_dimensions=1536,
                            vector_search_profile_name="content-vector-profile",
                        )
                    )

                    existing_index.vector_search = VectorSearch(
                        algorithms=[
                            HnswAlgorithmConfiguration(name="content-hnsw")
                        ],
                        profiles=[
                            VectorSearchProfile(
                                name="content-vector-profile",
                                algorithm_configuration_name="content-hnsw"
                            )
                        ]
                    )

                    index_client.create_or_update_index(existing_index)
                    print(
                        f"[RAGPipeline] Added vector search support to existing "
                        f"Azure AI Search index '{index_name}'."
                    )
                else:
                    print(
                        f"[RAGPipeline] Azure AI Search index '{index_name}' "
                        f"already has vector search support."
                    )

            except Exception:
                fields = [
                    SimpleField(name="doc_id", type=SearchFieldDataType.String, key=True),
                    SearchableField(name="title", type=SearchFieldDataType.String, filterable=True, sortable=True),
                    SearchableField(name="content", type=SearchFieldDataType.String),
                    SimpleField(name="concept_id", type=SearchFieldDataType.String, filterable=True, facetable=True),
                    SimpleField(name="student_id", type=SearchFieldDataType.String, filterable=True),
                    SimpleField(name="document_id", type=SearchFieldDataType.String, filterable=True),
                    SearchField(
                        name="content_vector",
                        type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                        searchable=True,
                        vector_search_dimensions=1536,
                        vector_search_profile_name="content-vector-profile",
                    ),
                ]
                vector_search = VectorSearch(
                    algorithms=[
                        HnswAlgorithmConfiguration(name="content-hnsw")
                    ],
                    profiles=[
                        VectorSearchProfile(
                            name="content-vector-profile",
                            algorithm_configuration_name="content-hnsw"
                        )
                    ]
                )

                index = SearchIndex(
                    name=index_name,
                    fields=fields,
                    vector_search=vector_search
                )
                index_client.create_index(index)
                print(f"[RAGPipeline] Created Azure AI Search index '{index_name}'.")

            if not self._is_indexed or not self.chunks:
                self._build_local_index()

            search_client = SearchClient(endpoint=endpoint, index_name=index_name, credential=AzureKeyCredential(key))
            embeddings = self._generate_azure_embeddings([c.content for c in self.chunks])
            docs_to_upload = []
            for chunk, embedding in zip(self.chunks, embeddings):
                doc = chunk.to_dict()
                doc["content_vector"] = embedding
                docs_to_upload.append(doc)

            if docs_to_upload:
                search_client.upload_documents(documents=docs_to_upload)
                self._azure_indexed = True
                print(f"[RAGPipeline] Uploaded {len(docs_to_upload)} course chunks to Azure AI Search.")
                return {
                    "status": "success",
                    "index_name": index_name,
                    "documents_uploaded": len(docs_to_upload)
                }
            return {"status": "empty", "message": "No chunks found to upload"}
        except Exception as e:
            print(f"[RAGPipeline] Azure AI Search indexing failed: {e}")
            return {"status": "error", "error": str(e)}

    def retrieve_grounding_chunks(
        self,
        query: str,
        concept_id: Optional[str] = None,
        student_id: Optional[str] = None,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve top-k grounding chunks.

        Priority order:
          1. Student's own uploaded documents (if student_id provided)
          2. Global course material
        Uses Azure OpenAI semantic embeddings + Azure AI Search vector/hybrid
        retrieval when Azure Search is configured, with the local TF-IDF store
        as a fallback.
        """
        # 1. Azure AI Search vector/hybrid retrieval (when configured)
        if settings.is_azure_search_configured and settings.AI_MODE.lower() == "azure":
            try:
                from azure.core.credentials import AzureKeyCredential
                from azure.search.documents import SearchClient
                from azure.search.documents.models import VectorizedQuery

                client = SearchClient(
                    endpoint=settings.AZURE_AI_SEARCH_ENDPOINT,
                    index_name=settings.AZURE_AI_SEARCH_INDEX_NAME,
                    credential=AzureKeyCredential(settings.AZURE_AI_SEARCH_KEY)
                )

                # Convert the natural-language query into the same 1536-D
                # embedding space used by content_vector.
                query_embedding = self._generate_azure_embeddings([query])[0]

                def search_azure(search_filter: Optional[str]) -> List[Dict[str, Any]]:
                    vector_query = VectorizedQuery(
                        vector=query_embedding,
                        k_nearest_neighbors=max(top_k, 10),
                        fields="content_vector",
                    )

                    results = client.search(
                        search_text=query,
                        vector_queries=[vector_query],
                        filter=search_filter,
                        top=top_k,
                    )

                    found: List[Dict[str, Any]] = []
                    for r in results:
                        found.append({
                            "doc_id": r.get("doc_id", "azure-doc"),
                            "title": r.get("title", "Study Material"),
                            "content": r.get("content", ""),
                            "score": round(
                                float(r.get("@search.score", 1.0)), 3
                            ),
                            "concept_id": r.get("concept_id"),
                            "student_id": r.get("student_id"),
                            "source": "azure_ai_search",
                        })
                    return found

                # Student material is searched first. This is important for
                # personal notes/code that may use terminology different from
                # the user's natural-language query (for example "fibonacci"
                # vs. a code function named "fib").
                if student_id:
                    safe_student_id = self._odata_escape(student_id)
                    student_filter = f"student_id eq '{safe_student_id}'"
                    student_results = search_azure(student_filter)
                    if student_results:
                        return student_results

                # Fall back to global course material.
                global_results = search_azure("student_id eq ''")
                if global_results:
                    return global_results

            except Exception as e:
                # Keep the existing behavior: Azure failures should be explicit
                # rather than silently returning unrelated grounding.
                raise RuntimeError(
                    "Azure AI Search is temporarily unavailable. "
                    "Please try again shortly."
                ) from e

        # 2. Local hybrid search
        if not self._is_indexed or not self.chunks:
            self._build_local_index()

        # Combine global course chunks + student's personal chunks
        all_chunks = list(self.chunks)
        if student_id and student_id in self.student_chunks:
            all_chunks = self.student_chunks[student_id] + all_chunks  # Student docs first

        query_tokens = self._tokenize(query)
        scored_chunks = []

        for chunk in all_chunks:
            # Boost student's own material
            student_boost = 0.4 if (student_id and chunk.student_id == student_id) else 0.0
            concept_bonus = 0.2 if (concept_id and chunk.concept_id == concept_id) else 0.0

            chunk_tokens = self._tokenize(chunk.content)
            match_score = 0.0
            for qt in query_tokens:
                if qt in chunk_tokens:
                    match_score += self.idf.get(qt, 1.0)

            cos_sim = 0.0
            if hasattr(chunk, "vector_dict"):
                for qt in query_tokens:
                    cos_sim += chunk.vector_dict.get(qt, 0.0)

            total_score = (match_score * 0.4) + (cos_sim * 0.4) + student_boost + concept_bonus
            scored_chunks.append((total_score, chunk))

        scored_chunks.sort(key=lambda x: x[0], reverse=True)

        top_results = []
        for score, chunk in scored_chunks[:top_k]:
            top_results.append({
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "content": chunk.content,
                "score": round(float(score), 3),
                "concept_id": chunk.concept_id,
                "student_id": chunk.student_id,
                "source": "student_doc" if chunk.student_id else "course_material"
            })

        return top_results


rag_pipeline = RAGPipeline()