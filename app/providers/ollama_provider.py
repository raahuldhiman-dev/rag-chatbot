from ._compat import OpenAICompatibleProvider


class OllamaProvider(OpenAICompatibleProvider):
    name = "ollama"
    display_name = "Ollama (local)"
    base_url = "http://localhost:11434/v1"

    def __init__(self, api_key: str, model: str, temperature: float = 0.2):
        super().__init__("ollama", model, temperature)

    def is_configured(self) -> bool:
        return True
