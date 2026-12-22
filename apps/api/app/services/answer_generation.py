"""Evidence assembly policy shared by configured generation adapters."""

import re
from collections.abc import Sequence

from app.services.contracts import (
    Evidence,
    GenerationRequest,
    GenerationResult,
    LLMProvider,
    RetrievalRequest,
    Retriever,
)


class EvidenceBackedAnswerGenerator:
    def __init__(self, retriever: Retriever, provider: LLMProvider, minimum_evidence: int = 1) -> None:
        self.retriever = retriever
        self.provider = provider
        self.minimum_evidence = minimum_evidence

    async def answer(self, request: RetrievalRequest) -> GenerationResult:
        evidence = await self.retriever.retrieve(request)
        return await self.answer_with_evidence(request, evidence)

    async def answer_with_evidence(
        self, request: RetrievalRequest, evidence: Sequence[Evidence]
    ) -> GenerationResult:
        conversation = conversation_response(request.query)
        if conversation is not None:
            return conversation
        if len(evidence) < self.minimum_evidence:
            return GenerationResult(
                answer=(
                    "I could not verify that from the approved information available. "
                    "Please contact the organization directly."
                ),
                abstained=True,
                provider="policy",
                model="evidence-threshold-v1",
            )
        result = await self.provider.generate(
            GenerationRequest(question=request.query, evidence=evidence, language=request.language)
        )
        retrieved_source_ids = {item.reference_id for item in evidence}
        if (not result.abstained and not result.cited_source_ids) or not set(result.cited_source_ids).issubset(retrieved_source_ids):
            return GenerationResult(
                answer=(
                    "I could not verify that from the approved information available. "
                    "Please contact the organization directly."
                ),
                abstained=True,
                provider="policy",
                model="citation-validation-v1",
            )
        return result


_CONVERSATION_PHRASES = {
    "greeting": (
        "hi", "hello", "hey", "hiya", "howdy", "hi there", "hello there", "hey there",
        "good morning", "good morning there", "good afternoon", "good evening", "how are you",
        "how are you doing", "how is it going", "how's it going", "whats up", "what's up",
        "how do you do", "greetings", "good day", "morning", "afternoon", "evening",
        "hello assistant", "hi assistant", "hey assistant", "hello ace", "hi ace",
    ),
    "thanks": (
        "thanks", "thank you", "thank you so much", "thanks so much", "many thanks", "thx",
        "ty", "i appreciate it", "i really appreciate it", "much appreciated", "thanks a lot",
        "thanks again", "thanks for your help", "thank you for your help", "thank you very much",
        "okay thanks", "ok thanks", "alright thanks", "noted thanks", "alright thank you",
        "okay thank you", "cheers",
    ),
    "acknowledgment": (
        "ok", "okay", "alright", "all right", "sure", "noted", "understood", "got it",
        "i understand", "makes sense", "that makes sense", "right", "fine", "cool", "great",
        "perfect", "awesome", "excellent", "lovely", "i see", "gotcha", "copy that", "roger that",
        "all clear", "sounds good", "that works", "will do", "okay then", "alright then",
        "okay noted", "alright noted", "got it thanks", "understood thanks", "great thanks",
        "noted with thanks", "no problem",
    ),
    "confirmation": (
        "yes", "yep", "yeah", "sure thing", "no", "nope", "not really", "maybe", "i think so",
        "i don't know", "i do not know",
    ),
    "farewell": (
        "bye", "goodbye", "bye bye", "bye for now", "see ya", "see you", "see you later",
        "catch you later", "talk to you later", "take care",
        "good night", "have a good day", "have a nice day", "have a good evening", "i have to go",
        "thats all", "that's all", "that's all for now", "thank you bye", "thanks bye",
    ),
    "polite": ("please", "please help", "help please", "excuse me", "pardon", "pardon me"),
    "apology": ("sorry", "i am sorry", "i'm sorry", "my apologies", "i apologize", "my bad"),
    "identity": ("who are you", "what can you do"),
}


_CONVERSATION_RESPONSES = {
    "greeting": (
        "Hello! I'm here to help with information from this website. What would you like to know?",
        "greeting-v2",
    ),
    "thanks": (
        "You're welcome! Let me know if you'd like help with anything else from this website.",
        "thanks-v1",
    ),
    "acknowledgment": (
        "Alright! I'm here if you have another question about this website.",
        "acknowledgment-v1",
    ),
    "confirmation": (
        "Okay! Let me know what you'd like to ask, and I'll do my best to help.",
        "confirmation-v1",
    ),
    "farewell": (
        "Goodbye! Feel free to come back whenever you need information from this website.",
        "farewell-v1",
    ),
    "polite": (
        "Of course. What can I help you find?",
        "polite-v1",
    ),
    "apology": (
        "No worries! What can I help you with?",
        "apology-v1",
    ),
    "identity": (
        "I'm the website assistant. I can answer questions using the information approved on this website.",
        "identity-v1",
    ),
}


def _normalize_conversation_phrase(text: str) -> str:
    text = text.casefold().replace("’", "'")
    return " ".join(re.sub(r"[^\w\s']", " ", text).split())


_CONVERSATION_LOOKUP = {
    _normalize_conversation_phrase(phrase): category
    for category, phrases in _CONVERSATION_PHRASES.items()
    for phrase in phrases
}


def conversation_response(message: str) -> GenerationResult | None:
    """Answer common standalone social phrases without searching or inventing facts."""
    normalized = _normalize_conversation_phrase(message.strip())
    category = _CONVERSATION_LOOKUP.get(normalized)
    if category is None:
        return None
    answer, model = _CONVERSATION_RESPONSES[category]
    return GenerationResult(answer=answer, provider="conversation", model=model)


# Keep the prior helper name for any integrations that imported it directly.
greeting_response = conversation_response
