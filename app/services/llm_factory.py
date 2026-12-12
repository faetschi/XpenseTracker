from app.interfaces.scanner import ReceiptScanner
from app.adapters.gemini_scanner import GeminiScanner
from app.adapters.openai_scanner import OpenAIScanner
from app.adapters.testing_scanner import TestingScanner
from app.core.config import settings

class LLMFactory:
    @staticmethod
    def get_scanner() -> ReceiptScanner:
        provider = settings.AI_PROVIDER.lower()
        
        if provider == "openai":
            return OpenAIScanner()
        elif provider == "gemini":
            return GeminiScanner()
        elif provider == "testing":
            return TestingScanner()
        else:
            # Default fallback
            return GeminiScanner()


def check_ai_connection(provider: str, api_key: str, model: str) -> str:
    """Send one tiny request with the given key and model; return a success message or raise ValueError with the cause.

    A real request is needed: the model-metadata endpoint still lists retired models that 404 on use.
    """
    provider = (provider or '').lower()
    if provider == 'testing':
        return 'The testing provider works offline; no connection needed.'
    if not api_key:
        raise ValueError(f'No API key set for {provider}.')
    if not model:
        raise ValueError('No model name set.')

    if provider == 'openai':
        from openai import APIConnectionError, AuthenticationError, NotFoundError, OpenAI, PermissionDeniedError
        try:
            OpenAI(api_key=api_key, timeout=20).chat.completions.create(
                model=model, messages=[{'role': 'user', 'content': 'ping'}], max_completion_tokens=16)
        except AuthenticationError:
            raise ValueError('OpenAI rejected the API key.')
        except NotFoundError:
            raise ValueError(f'Model "{model}" is not available on this key (retired or misspelled). Try gpt-4.1-mini.')
        except PermissionDeniedError:
            raise ValueError(f'This API key may not use "{model}".')
        except APIConnectionError:
            raise ValueError('Could not reach OpenAI; check the internet connection.')
        return f'Connected to OpenAI. "{model}" works.'

    if provider == 'gemini':
        import google.genai as genai
        from google.genai import types
        try:
            genai.Client(api_key=api_key).models.generate_content(
                model=model, contents='ping', config=types.GenerateContentConfig(max_output_tokens=8))
        except Exception as exc:  # the Gemini SDK reports key and model problems through one APIError type
            raise ValueError(f'Gemini request failed: {exc}')
        return f'Connected to Gemini. "{model}" works.'

    raise ValueError(f'Unknown AI provider "{provider}".')

