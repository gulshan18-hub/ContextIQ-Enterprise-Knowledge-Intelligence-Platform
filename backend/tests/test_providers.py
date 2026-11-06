from __future__ import annotations

from pydantic import SecretStr
import pytest

import app.services.providers as providers


def test_embeddings_are_returned_in_input_order(monkeypatch) -> None:
    settings = type(
        "EmbeddingSettings",
        (),
        {
            "embedding_provider": "openai",
            "embedding_api_key": SecretStr("test-key"),
            "embedding_model": "test-embedding-model",
            "embedding_api_base_url": "https://example.test/v1",
            "embedding_dimensions": 2,
        },
    )()
    monkeypatch.setattr(providers, "get_settings", lambda: settings)
    monkeypatch.setattr(
        providers,
        "_post_json",
        lambda *_args, **_kwargs: {
            "data": [
                {"index": 1, "embedding": [0.0, 1.0]},
                {"index": 0, "embedding": [1.0, 0.0]},
            ]
        },
    )

    assert providers.embed_texts(["first", "second"]) == [
        [1.0, 0.0],
        [0.0, 1.0],
    ]


def test_embedding_provider_rejects_non_finite_values(monkeypatch) -> None:
    settings = type(
        "EmbeddingSettings",
        (),
        {
            "embedding_provider": "openai",
            "embedding_api_key": SecretStr("test-key"),
            "embedding_model": "test-embedding-model",
            "embedding_api_base_url": "https://example.test/v1",
            "embedding_dimensions": 2,
        },
    )()
    monkeypatch.setattr(providers, "get_settings", lambda: settings)
    monkeypatch.setattr(
        providers,
        "_post_json",
        lambda *_args, **_kwargs: {
            "data": [{"index": 0, "embedding": [float("nan"), 1.0]}]
        },
    )

    with pytest.raises(providers.ProviderError, match="vector dimension"):
        providers.embed_texts(["question"])
