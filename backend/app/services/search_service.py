"""Search service for natural language querying with RAG."""

from typing import List, Dict, Any, Optional, Set
import re

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from app.models import SearchResponse, SourceReference, Citation


class SearchService:
    """Service for semantic search with natural language responses."""
    
    def __init__(
        self,
        openai_api_key: str,
        llm_model: str = "gpt-4o-mini"
    ):
        """Initialize search service."""
        self.llm = ChatOpenAI(
            model=llm_model,
            openai_api_key=openai_api_key,
            temperature=0.1
        )
        
        self.response_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a helpful assistant that answers questions based on the provided context from uploaded documents.

Your task is to:
1. Answer the user's question based ONLY on the provided context
2. If the answer is not in the context, say "I couldn't find information about this in the uploaded documents."
3. Be concise but comprehensive
4. Reference the source documents in your answer using [Source N] notation
5. Provide specific quotes or data from the sources when relevant

Context from uploaded documents:
{context}

Remember: Only use information from the provided context. Do not make up information."""),
            ("human", "{question}")
        ])
        
        self.chain = self.response_prompt | self.llm | StrOutputParser()
    
    def _extract_cited_sources(self, response_text: str) -> Set[int]:
        """Extract source numbers that were cited in the response (e.g., [Source 3])."""
        # Find all patterns like [Source 1], [Source 2], etc.
        pattern = r'\[Source (\d+)\]'
        matches = re.findall(pattern, response_text)
        return {int(match) for match in matches}
    
    def _filter_sources(
        self, 
        all_sources: List[SourceReference], 
        cited_source_indices: Set[int]
    ) -> List[SourceReference]:
        """
        Filter sources to only include:
        1. The source with the highest relevance score
        2. Sources that were actually cited in the response
        """
        if not all_sources:
            return []
        
        # Find the index of the source with highest relevance score (0-indexed)
        highest_score_idx = max(
            range(len(all_sources)),
            key=lambda i: all_sources[i].citation.relevance_score
        )
        
        # Collect indices to keep (0-indexed)
        indices_to_keep = set()
        
        # Always include the highest scoring source
        indices_to_keep.add(highest_score_idx)
        
        # Include cited sources (convert from 1-indexed to 0-indexed)
        for cited_idx in cited_source_indices:
            if 0 < cited_idx <= len(all_sources):
                indices_to_keep.add(cited_idx - 1)
        
        # Filter and return sources, maintaining original order
        filtered_sources = [
            all_sources[i] for i in sorted(indices_to_keep)
        ]
        
        return filtered_sources
    
    async def generate_response(
        self,
        query: str,
        search_results: List[Dict[str, Any]]
    ) -> SearchResponse:
        """Generate natural language response with citations."""
        if not search_results:
            return SearchResponse(
                success=True,
                query=query,
                natural_language_response="I couldn't find any relevant information in the uploaded documents for your query.",
                sources=[],
                total_sources_found=0
            )
        
        # Build context from search results
        context_parts = []
        sources = []
        
        for idx, result in enumerate(search_results, 1):
            context_parts.append(f"[Source {idx}] (File: {result['filename']})\n{result['text']}\n")
            
            citation = Citation(
                file_id=result["file_id"],
                filename=result["filename"],
                page_number=result.get("page_number"),
                chunk_index=result["chunk_index"],
                relevance_score=result["score"]
            )
            
            source_ref = SourceReference(
                citation=citation,
                source_text=result["text"],
                context_before=None,
                context_after=None
            )
            sources.append(source_ref)
        
        context = "\n".join(context_parts)
        
        # Generate response using LLM
        try:
            response_text = await self.chain.ainvoke({
                "context": context,
                "question": query
            })
        except Exception as e:
            response_text = f"Error generating response: {str(e)}"
        
        # Extract which sources were actually cited in the response
        cited_source_indices = self._extract_cited_sources(response_text)
        
        # Filter sources to only include:
        # 1. The source with highest relevance score
        # 2. Sources that were cited in the response
        filtered_sources = self._filter_sources(sources, cited_source_indices)
        
        return SearchResponse(
            success=True,
            query=query,
            natural_language_response=response_text,
            sources=filtered_sources,
            total_sources_found=len(filtered_sources)
        )

