"""The model layer: any server with the HTTP interface of OpenAI, such as Ollama, llama.cpp or vLLM.

Nothing else in the code knows which model answers.
"""

import json
import os
from typing import Any, Protocol

import httpx
import numpy as np
from pydantic import BaseModel
from pydantic_core import from_json


class ModelError(Exception):
    """The model server is missing, or its answer can't be used."""


class Cache(Protocol):
    """Keeps answers of the model, so that a question that was asked before needs no model server."""

    def recall(self, request: str) -> str | None: ...
    def remember(self, request: str, answer: str) -> None: ...


class Model:
    def __init__(self, cache: Cache | None = None) -> None:
        self.cache = cache
        self.chat = os.environ.get("DEALGRAPH_CHAT_MODEL", "gemma4:e4b-it-qat")
        self.embedding = os.environ.get("DEALGRAPH_EMBEDDING_MODEL", "embeddinggemma-2:270m")
        key = os.environ.get("DEALGRAPH_MODEL_KEY")
        self.http = httpx.Client(
            base_url=os.environ.get("DEALGRAPH_MODEL_URL", "http://localhost:11434/v1"),
            headers={"Authorization": f"Bearer {key}"} if key else {},
            timeout=900,
        )

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        request = json.dumps([path, body], ensure_ascii=False, sort_keys=True)
        if self.cache and (known := self.cache.recall(request)):
            return json.loads(known)
        answer = self._ask(path, body)
        if self.cache:
            self.cache.remember(request, json.dumps(answer))
        return answer

    def _ask(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            answer = self.http.post(path, json=body)
            answer.raise_for_status()
            return answer.json()
        except httpx.HTTPStatusError as e:
            raise ModelError(f"{e.request.url} answered {e.response.status_code}: {e.response.text[:300]}") from e
        except (httpx.HTTPError, ValueError) as e:
            raise ModelError(f"no usable answer from the model server at {self.http.base_url}: {e}") from e

    def embed(self, texts: list[str]) -> np.ndarray:
        """One row of length 1 for each text."""
        answer = self._post("embeddings", {"model": self.embedding, "input": texts})
        rows = sorted(answer["data"], key=lambda row: row["index"])
        if len(rows) != len(texts):
            raise ModelError(f"asked for {len(texts)} vectors, got {len(rows)}")
        vectors = np.array([row["embedding"] for row in rows], dtype=np.float32)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    def fill(self, form: type[BaseModel], task: str, text: str, most: int = 1500) -> Any:
        """Let the model fill in a form about a text. An answer that is longer than `most` tokens is cut off."""
        body = {
            "model": self.chat,
            "messages": [{"role": "system", "content": task}, {"role": "user", "content": text}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "form", "strict": True, "schema": form.model_json_schema()},
            },
            "temperature": 0,
            "max_tokens": most,
            "reasoning_effort": "none",  # thinking takes minutes and the form does not get better
            "chat_template_kwargs": {"enable_thinking": False},
        }
        content = self._post("chat/completions", body)["choices"][0]["message"]["content"]
        try:
            return from_json(content, allow_partial=True)
        except ValueError as e:
            raise ModelError(f"the model did not answer in JSON: {content[:300]}") from e
