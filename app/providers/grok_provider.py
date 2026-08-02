from ._compat import OpenAICompatibleProvider


class GrokProvider(OpenAICompatibleProvider):
    name = "grok"
    display_name = "xAI Grok"
    base_url = "https://api.x.ai/v1"
