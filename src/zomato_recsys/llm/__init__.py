"""Phase 3: Groq-backed prompts and chat completion."""

from zomato_recsys.llm.config import GroqSettings, load_groq_settings
from zomato_recsys.llm.groq_adapter import GroqChatClient
from zomato_recsys.llm.parse import parse_ranking_json, strip_json_fence
from zomato_recsys.llm.prompt import build_recommendation_messages
from zomato_recsys.llm.types import LLMResult, ParsedRanking, RankedPick

__all__ = [
    "GroqChatClient",
    "GroqSettings",
    "LLMResult",
    "ParsedRanking",
    "RankedPick",
    "build_recommendation_messages",
    "load_groq_settings",
    "parse_ranking_json",
    "strip_json_fence",
]
