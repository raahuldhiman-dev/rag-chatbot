from app.core.questions import _parse_questions, generate_suggested_questions


class _FakeLLM:
    def __init__(self, response: str, configured: bool = True):
        self._response = response
        self._configured = configured

    def is_configured(self) -> bool:
        return self._configured

    def complete_freeform(self, messages) -> str:
        return self._response

    def complete(self, *args, **kwargs) -> str:
        raise AssertionError("question generation must not use rag complete()")


def test_unconfigured_llm_returns_empty():
    assert generate_suggested_questions(_FakeLLM("...", configured=False), "text") == []


def test_empty_document_returns_empty():
    assert generate_suggested_questions(_FakeLLM('["Q"]', ), "   ") == []


def test_parses_plain_json_array():
    llm = _FakeLLM('["What is the refund window?", "Who is the author?"]')
    qs = generate_suggested_questions(llm, "some document text", n=4)
    assert qs == ["What is the refund window?", "Who is the author?"]


def test_parses_fenced_json():
    llm = _FakeLLM('```json\n["Q1", "Q2"]\n```')
    qs = generate_suggested_questions(llm, "text", n=4)
    assert qs == ["Q1", "Q2"]


def test_parses_bulleted_lines_fallback():
    out = _parse_questions("Some preamble.\n- What is x?\n* How does y work?", n=4)
    assert out == ["What is x?", "How does y work?"]


def test_dedupes_and_caps():
    llm = _FakeLLM('["Same", "Same", "B", "C", "D", "E"]')
    qs = generate_suggested_questions(llm, "text", n=3)
    assert qs == ["Same", "B", "C"]


def test_provider_error_falls_back_empty():
    class Boom:
        def is_configured(self):
            return True

        def complete_freeform(self, messages):
            raise RuntimeError("provider down")

    assert generate_suggested_questions(Boom(), "text") == []


def test_truncates_large_document():
    captured = {}

    class SpyLLM:
        def is_configured(self):
            return True

        def complete_freeform(self, messages):
            captured["user"] = messages[-1]["content"]
            return "[]"

    generate_suggested_questions(SpyLLM(), "x" * 50000)
    assert len(captured["user"]) <= 8100