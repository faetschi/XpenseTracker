import base64
from app.interfaces.scanner import ReceiptScanner
from app.db.schemas import ExpenseCreate
from app.core.config import settings
from app.core.prompts import receipt_analysis_prompt
from app.utils.ai_parsing import parse_ai_response

import mimetypes

class OpenAIScanner(ReceiptScanner):
    def __init__(self):
        # Lazy: the SDK costs ~650 modules of startup time and RAM on the Pi.
        from openai import OpenAI
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL

    def _encode_image(self, image_path):
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')

    def scan_receipt(self, image_path: str) -> ExpenseCreate:
        base64_image = self._encode_image(image_path)
        
        # Determine MIME type
        mime_type, _ = mimetypes.guess_type(image_path)
        if not mime_type:
            mime_type = "image/jpeg"

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": receipt_analysis_prompt()},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{base64_image}",
                                # Receipt print is small; low detail misreads digits (e.g. years).
                                "detail": "high",
                            },
                        },
                    ],
                }
            ],
            response_format={"type": "json_object"},
            # Reasoning models spend part of this budget before answering; unused tokens are not billed.
            max_completion_tokens=2000,
        )

        choice = response.choices[0]
        if choice.finish_reason == "length":
            raise ValueError("AI receipt scan was cut off before finishing")
        content = choice.message.content
        return parse_ai_response(content, image_path)
