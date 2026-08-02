from fastapi import APIRouter, Depends

from ..config import settings
from ..core.rag import answer_question
from ..core.vectorstore import VectorStore
from ..dependencies import get_llm, get_vectorstore
from ..models.schemas import ChatRequest, ChatResponse
from ..providers.base import LLMProvider

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(
    req: ChatRequest,
    store: VectorStore = Depends(get_vectorstore),
    llm: LLMProvider = Depends(get_llm),
) -> ChatResponse:
    result = answer_question(
        store,
        llm,
        req.question,
        top_k=settings.top_k,
        history=req.history,
        max_history_turns=settings.max_history_turns,
    )
    return ChatResponse(**result)
