from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction


def build_embedding_function(api_key: str, model: str):
    key = api_key or "not-configured"
    return OpenAIEmbeddingFunction(api_key=key, model_name=model)
