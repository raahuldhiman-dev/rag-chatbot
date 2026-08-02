from ._compat import OpenAICompatibleProvider


class GroqProvider(OpenAICompatibleProvider):
    name = "groq"
    display_name = "Groq (Llama)"
    base_url = "https://api.groq.com/openai/v1"
