"""The language model side of Ask Sanket: a conversation that can ask for tool calls.

`AskModel` and `AskSession` are what the chat loop depends on; `GeminiAskModel` is the
implementation, built with the same key and model as the rest of the app. A session keeps the
provider's own record of the conversation, so a provider can keep what it needs (such as the
signatures of its earlier turns) without the chat loop knowing.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, cast

import httpx
from google import genai
from google.genai import errors, types
from pydantic import SecretStr

from sanket.extraction.llm import (
    HTTP_TOO_MANY_REQUESTS,
    MAX_ERROR_CHARS,
    RETRY_ATTEMPTS,
    RETRY_STATUS_CODES,
    ChatMessage,
    LlmError,
    LlmRateLimitError,
    _quota_details,
)

TEMPERATURE = 0.2


@dataclass(frozen=True)
class ToolDeclaration:
    name: str
    description: str
    # A JSON schema of the arguments.
    parameters: Mapping[str, Any]


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True)
class ToolResult:
    name: str
    content: Mapping[str, Any]


@dataclass(frozen=True)
class ModelTurn:
    """What the model said: text, tool calls, or both."""

    text: str = ""
    calls: tuple[ToolCall, ...] = field(default_factory=tuple)


class AskSession(Protocol):
    def send_user(self, text: str) -> ModelTurn: ...

    def send_results(self, results: Sequence[ToolResult], allow_tools: bool) -> ModelTurn:
        """Give the model what its calls returned. With `allow_tools` false it must answer."""
        ...


class AskModel(Protocol):
    def session(
        self,
        system_prompt: str,
        history: Sequence[ChatMessage],
        tools: Sequence[ToolDeclaration],
    ) -> AskSession: ...


class GeminiAskSession:
    def __init__(
        self,
        client: genai.Client,
        model: str,
        system_prompt: str,
        history: Sequence[ChatMessage],
        tools: Sequence[ToolDeclaration],
    ) -> None:
        self._client = client
        self._model = model
        self._system_prompt = system_prompt
        self._tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=tool.name,
                        description=tool.description,
                        parameters_json_schema=dict(tool.parameters),
                    )
                    for tool in tools
                ]
            )
        ]
        self._contents = [
            types.Content(
                role="model" if message.role == "assistant" else "user",
                parts=[types.Part(text=message.text)],
            )
            for message in history
        ]

    def send_user(self, text: str) -> ModelTurn:
        self._contents.append(types.Content(role="user", parts=[types.Part(text=text)]))
        return self._generate(allow_tools=True)

    def send_results(self, results: Sequence[ToolResult], allow_tools: bool) -> ModelTurn:
        parts = [
            types.Part.from_function_response(name=result.name, response=dict(result.content))
            for result in results
        ]
        self._contents.append(types.Content(role="user", parts=parts))
        return self._generate(allow_tools=allow_tools)

    def _generate(self, allow_tools: bool) -> ModelTurn:
        config = types.GenerateContentConfig(
            system_instruction=self._system_prompt,
            temperature=TEMPERATURE,
            tools=cast(Any, self._tools) if allow_tools else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        try:
            response = self._client.models.generate_content(
                model=self._model, contents=self._contents, config=config
            )
        except (errors.APIError, httpx.HTTPError) as error:
            message = f"{type(error).__name__}: {str(error)[:MAX_ERROR_CHARS]}"
            if isinstance(error, errors.APIError) and error.code == HTTP_TOO_MANY_REQUESTS:
                retry_after, daily = _quota_details(error.details)
                raise LlmRateLimitError(message, retry_after, daily) from error
            raise LlmError(message) from error
        candidates = response.candidates or []
        content = candidates[0].content if candidates else None
        if content is None or not content.parts:
            return ModelTurn()
        # The turn is kept as the provider sent it, so the next request carries it back intact.
        self._contents.append(content)
        calls = tuple(
            ToolCall(part.function_call.name or "", dict(part.function_call.args or {}))
            for part in content.parts
            if part.function_call is not None
        )
        text = "".join(part.text for part in content.parts if part.text and not part.thought)
        return ModelTurn(text=text.strip(), calls=calls)


class GeminiAskModel:
    """Gemini with function calling. Not paced or backed off: a person is waiting, so a provider
    limit is reported at once."""

    def __init__(self, api_key: SecretStr, model: str, client: genai.Client | None = None) -> None:
        self.model = model
        self._client = client or genai.Client(
            api_key=api_key.get_secret_value(),
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(
                    attempts=RETRY_ATTEMPTS, http_status_codes=RETRY_STATUS_CODES
                )
            ),
        )

    def session(
        self,
        system_prompt: str,
        history: Sequence[ChatMessage],
        tools: Sequence[ToolDeclaration],
    ) -> AskSession:
        return GeminiAskSession(self._client, self.model, system_prompt, history, tools)
