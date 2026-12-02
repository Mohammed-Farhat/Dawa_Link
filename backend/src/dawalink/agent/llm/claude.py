"""Claude, through Anthropic's API: the model of the evaluation and the demo (docs/agent.md §10).

The same class also reaches Claude **through OpenRouter**, which offers an endpoint in
Anthropic's own format: only the address and the key differ (`base_url`). Everything
below holds for both, because the request and the answer have the same shape.

What is particular to Claude models is kept here:
- **no sampling settings**: the API rejects `temperature`, `top_p` and `top_k`;
- **`effort` is always sent**, because its default differs from one model to another;
- **thinking is left to the model** (adaptive); its blocks are sent back unchanged on the
  next call of the same turn, as the API requires;
- **no forced tool choice**: the newer models reject it;
- **the same tools on every call of a turn**: the model's thinking is tied to the tool
  list it was made with, and a request that sends it back with another list is rejected.
  After a turn's last allowed tool call, a note of ours follows the tool results;
- a reply can stop with **`stop_reason: "refusal"`** when a safety classifier declines.

The SDK's own retries are off: the turn decides when a retry is worth it (N-36).
"""

from typing import Any, Literal

import anthropic

from dawalink.agent.llm.base import (
    AssistantTurn,
    LLMRefused,
    LLMRejected,
    LLMUnavailable,
    ModelReply,
    Prompt,
    ToolCall,
    ToolResults,
    Usage,
    UserText,
)

Effort = Literal["low", "medium", "high"]
# Room for the model's thinking and its reply. A reply itself is at most 1,200 characters.
MAX_OUTPUT_TOKENS = 8_000


class ClaudeModel:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        effort: Effort,
        base_url: str | None = None,
        client: anthropic.Anthropic | None = None,
    ) -> None:
        self.name = model
        self._effort = effort
        # `base_url` is set only for another door to the same models (OpenRouter).
        self._client = client or anthropic.Anthropic(
            api_key=api_key, base_url=base_url, max_retries=0
        )

    def request(self, prompt: Prompt) -> dict[str, Any]:
        """Exactly what is sent. Kept apart so a test can check it without any network."""
        system: list[dict[str, Any]] = [{"type": "text", "text": part} for part in prompt.system]
        if system:
            # Everything up to here never changes within a prompt version: the tools and
            # the fixed prompt parts are read from the cache on every later call.
            system[-1]["cache_control"] = {"type": "ephemeral"}
        return {
            "model": self.name,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "system": system,
            "tools": [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.parameters,
                }
                for tool in prompt.tools
            ],
            "messages": [self._message(message) for message in prompt.messages],
            "output_config": {"effort": self._effort},
        }

    @staticmethod
    def _message(message: Any) -> dict[str, Any]:
        if isinstance(message, UserText):
            return {"role": "user", "content": message.text}
        if isinstance(message, ToolResults):
            return {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": result.call_id,
                        "content": result.content,
                        "is_error": result.is_error,
                    }
                    for result in message.results
                ]
                # A note of ours goes after the results, in the same message.
                + ([{"type": "text", "text": message.note}] if message.note else []),
            }
        assert isinstance(message, AssistantTurn)
        if message.reply.raw is not None:
            # The model's own blocks, unchanged: its thinking blocks must come back as given.
            return {"role": "assistant", "content": message.reply.raw}
        blocks: list[dict[str, Any]] = []
        if message.reply.text:
            blocks.append({"type": "text", "text": message.reply.text})
        blocks += [
            {"type": "tool_use", "id": call.id, "name": call.name, "input": call.arguments}
            for call in message.reply.tool_calls
        ]
        return {"role": "assistant", "content": blocks}

    def complete(self, prompt: Prompt, *, timeout_s: float) -> ModelReply:
        try:
            response = self._client.messages.create(**self.request(prompt), timeout=timeout_s)
        except (anthropic.APITimeoutError, anthropic.APIConnectionError) as error:
            raise LLMUnavailable(type(error).__name__) from None
        except anthropic.APIStatusError as error:
            # Only the status and the error's type are kept: a provider's message can
            # quote the request, and a request is never written to a log.
            reason = f"{type(error).__name__} ({error.status_code})"
            if error.status_code in (408, 409, 429) or error.status_code >= 500:
                raise LLMUnavailable(reason) from None
            raise LLMRejected(reason) from None
        if response.stop_reason == "refusal":
            raise LLMRefused("the model declined to answer")
        if response.content is None:
            # A go-between can answer 200 with no content at all when the provider behind
            # it failed. That is a failure a retry can fix, never an empty reply.
            raise LLMUnavailable("an answer with no content")
        text = "".join(block.text for block in response.content if block.type == "text")
        calls = tuple(
            ToolCall(id=block.id, name=block.name, arguments=dict(block.input or {}))
            for block in response.content
            if block.type == "tool_use"
        )
        used = response.usage
        cached = used.cache_read_input_tokens or 0
        written = used.cache_creation_input_tokens or 0
        return ModelReply(
            text=text,
            tool_calls=calls,
            usage=Usage(
                input_tokens=used.input_tokens + cached + written,
                output_tokens=used.output_tokens,
                cached_tokens=cached,
                cache_write_tokens=written,
            ),
            raw=response.content,
        )
