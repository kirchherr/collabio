from suite.llm_gateway.errors import ModelServiceError
from suite.llm_gateway.limits import model_deadline
from suite.llm_gateway.providers.transport import answer_text, request_json


class OpenAICompatibleProvider:
    def __init__(self, *, base_url: str, timeout_seconds: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def complete(self, *, model_id: str, prompt: str) -> str:
        deadline = model_deadline(self.timeout_seconds)
        payload = request_json(
            self.base_url,
            "/chat/completions",
            deadline,
            body={"model": model_id, "messages": [{"role": "user", "content": prompt}], "stream": False},
        )
        choices = payload.get("choices")
        if payload.get("model") != model_id or not isinstance(choices, list) or len(choices) != 1:
            raise ModelServiceError("Unexpected chat completion")
        choice = choices[0]
        if not isinstance(choice, dict) or choice.get("finish_reason") != "stop":
            raise ModelServiceError("Incomplete chat completion")
        message = choice.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant" or message.get("tool_calls"):
            raise ModelServiceError("Invalid chat message")
        return answer_text(message.get("content"))
