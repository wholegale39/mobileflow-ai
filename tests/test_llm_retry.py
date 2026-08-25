"""LlmClient 可配置重试机制测试 —— 全部 mock，不联网。"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from openai import APIConnectionError, RateLimitError

from mobileflow.llm import LlmClient


def _mock_http_response():
    r = MagicMock()
    r.request = MagicMock()
    return r


def _make_resp(content: str = "ok"):
    msg = MagicMock()
    msg.content = content
    choice = MagicMock()
    choice.message = msg
    resp = MagicMock()
    resp.choices = [choice]
    return resp


def _rate_limit_err():
    return RateLimitError(message="429", response=_mock_http_response(), body=b"rl")


def _conn_err(msg: str = "conn"):
    return APIConnectionError(message=msg, request=_mock_http_response().request)


def _client(monkeypatch, **kwargs):
    monkeypatch.setenv("MOBILEFLOW_API_KEY", "«redacted:sk-…»")
    monkeypatch.setenv("OPENAI_API_KEY", "«redacted:sk-…»")
    return LlmClient(
        api_key="«redacted:sk-…»",
        model="test-model",
        max_retries=kwargs.pop("max_retries", 2),
        retry_backoff=kwargs.pop("retry_backoff", 0.0),
        **kwargs,
    )


class TestRetryOnRateLimit:
    def test_retries_then_succeeds(self, monkeypatch):
        client = _client(monkeypatch)
        mock_create = MagicMock(
            side_effect=[
                _rate_limit_err(),
                _conn_err("conn"),
                _make_resp("good"),
            ]
        )
        client.client.chat.completions.create = mock_create

        result = client.chat("sys", "user")
        assert result == "good"
        assert mock_create.call_count == 3

    def test_retries_on_chat_raw(self, monkeypatch):
        client = _client(monkeypatch)
        mock_create = MagicMock(
            side_effect=[
                _rate_limit_err(),
                _make_resp("raw-ok"),
            ]
        )
        client.client.chat.completions.create = mock_create

        assert client.chat_raw("hi") == "raw-ok"
        assert mock_create.call_count == 2


class TestExhaustedRetries:
    def test_exhausted_raises_runtime_error(self, monkeypatch):
        client = _client(monkeypatch, max_retries=2)
        mock_create = MagicMock(
            side_effect=[
                _rate_limit_err(),
                _rate_limit_err(),
                _rate_limit_err(),
            ]
        )
        client.client.chat.completions.create = mock_create

        with pytest.raises(RuntimeError, match="重试次数耗尽"):
            client.chat("sys", "user")
        # 原始尝试 + max_retries=2 次重试 = 3 次调用
        assert mock_create.call_count == 3

    def test_exhausted_last_error_propagated(self, monkeypatch):
        client = _client(monkeypatch, max_retries=1)
        mock_create = MagicMock(
            side_effect=[
                _conn_err("fail1"),
                _rate_limit_err(),
            ]
        )
        client.client.chat.completions.create = mock_create

        with pytest.raises(RuntimeError) as excinfo:
            client.chat("sys", "user")
        # 最后错误信息应挂到 RuntimeError
        assert excinfo.value.__cause__ is not None
        assert isinstance(excinfo.value.__cause__, RateLimitError)


class TestNoRetryWhenZero:
    def test_max_retries_zero_does_not_retry(self, monkeypatch):
        client = _client(monkeypatch, max_retries=0)
        mock_create = MagicMock(
            side_effect=_rate_limit_err()
        )
        client.client.chat.completions.create = mock_create

        with pytest.raises(RuntimeError, match="重试次数耗尽"):
            client.chat("sys", "user")
        # 不重试，只调用 1 次
        assert mock_create.call_count == 1


class TestRetryableFilter:
    def test_non_retryable_exception_not_retried(self, monkeypatch):
        class AppError(Exception):
            pass

        client = _client(monkeypatch)
        mock_create = MagicMock(side_effect=AppError("bad"))
        client.client.chat.completions.create = mock_create

        # AppError 不在 retryable_exceptions 里，直接冒泡
        with pytest.raises(AppError):
            client.chat("sys", "user")
        assert mock_create.call_count == 1

    def test_custom_retryable_filter(self, monkeypatch):
        class AppError(Exception):
            pass

        client = _client(monkeypatch, retryable_exceptions=(AppError,))
        mock_create = MagicMock(side_effect=[AppError("boom"), _make_resp("recovered")])
        client.client.chat.completions.create = mock_create

        assert client.chat_raw("x") == "recovered"
        assert mock_create.call_count == 2


class TestBackoffLogged:
    def test_warning_logged_on_retry(self, monkeypatch, caplog):
        import logging

        client = _client(monkeypatch, max_retries=1, retry_backoff=0.0)
        mock_create = MagicMock(
            side_effect=[
                _rate_limit_err(),
                _make_resp("good"),
            ]
        )
        client.client.chat.completions.create = mock_create

        with caplog.at_level(logging.WARNING):
            result = client.chat("sys", "user")
        assert result == "good"
        assert "重试" in caplog.text
