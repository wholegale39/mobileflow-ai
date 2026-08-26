"""vision.py 覆盖率补充测试：_parse_elements 分支 + _call_vision（mock urlopen，零网络）。"""
from __future__ import annotations

import io
import json
import urllib.error
from unittest.mock import MagicMock

import pytest

from mobileflow.vision import VisionChannel


# ---------- _parse_elements 静态方法（纯函数，直接调用） ----------


def test_parse_elements_full_fields_coerces_int():
    """正常数组含全部字段；x/y 为字符串数字时强制转 int。"""
    raw = json.dumps([
        {"name": "购买", "x": "540", "y": "1200", "type": "button", "note": "红色按钮"},
        {"name": "搜索框", "x": 300.9, "y": 200.2, "type": "input", "note": ""},
    ])
    out = VisionChannel._parse_elements(raw)
    assert len(out) == 2
    assert out[0] == {
        "name": "购买", "x": 540, "y": 1200,
        "type": "button", "note": "红色按钮",
    }
    assert isinstance(out[0]["x"], int) and isinstance(out[0]["y"], int)
    # float 也被截断为 int
    assert out[1]["x"] == 300 and isinstance(out[1]["x"], int)


def test_parse_elements_strips_json_fence():
    raw = '```json\n[{"name": "确定", "x": 10, "y": 20, "type": "button"}]\n```'
    out = VisionChannel._parse_elements(raw)
    assert out == [{"name": "确定", "x": 10, "y": 20,
                    "type": "button", "note": ""}]


def test_parse_elements_invalid_json_returns_empty():
    assert VisionChannel._parse_elements("[{broken json!!}]") == []


def test_parse_elements_top_level_object_with_inner_array():
    """实测行为：对象内嵌数组时，find("[") 提取到内层数组并正常解析。"""
    out = VisionChannel._parse_elements('{"elements": [{"name": "a", "x": 5, "y": 6}]}')
    assert len(out) == 1
    assert out[0]["name"] == "a"


def test_parse_elements_object_without_brackets_returns_empty():
    """纯对象（无任何方括号）→ 无 [] 区间 → 空列表。"""
    assert VisionChannel._parse_elements('{"说明": "没有数组"}') == []


def test_parse_elements_non_list_guard(monkeypatch):
    """防御分支：提取区间解析结果不是 list 时返回空（monkeypatch 模块级 json）。"""
    import types

    from mobileflow import vision as vision_mod

    fake_json = types.SimpleNamespace(
        loads=lambda s: {"unexpected": True},
        JSONDecodeError=json.JSONDecodeError,
    )
    monkeypatch.setattr(vision_mod, "json", fake_json)
    try:
        assert VisionChannel._parse_elements('[fake payload]') == []
    finally:
        monkeypatch.undo()


def test_parse_elements_skips_bad_items():
    """非 dict 元素、x/y 无法转 int 的元素被跳过，好元素保留。"""
    raw = json.dumps([
        "not-a-dict",
        {"name": "坏项", "x": "abc", "y": 5},
        {"name": "坏项2", "x": 5, "y": None},
        {"name": "好项", "x": 111, "y": 222, "type": "button"},
    ])
    out = VisionChannel._parse_elements(raw)
    assert len(out) == 1
    assert out[0]["name"] == "好项"
    assert out[0]["x"] == 111


def test_parse_elements_no_brackets_returns_empty():
    assert VisionChannel._parse_elements("没有任何括号的普通文本输出") == []


# ---------- _call_vision：mock urllib.request.urlopen ----------


def _fake_urlopen_response(payload: bytes) -> MagicMock:
    resp = MagicMock()
    resp.read.return_value = payload
    # 支持上下文管理器用法（虽然当前实现未用 with，保持通用）
    resp.__enter__.return_value = resp
    return resp


def test_call_vision_returns_content_text(monkeypatch):
    v = VisionChannel(api_key="sk-test-key", base_url="https://mock.test/v1")
    captured = {}

    def fake_urlopen(req, timeout=60):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["timeout"] = timeout
        body = json.loads(req.data.decode())
        captured["model"] = body["model"]
        content = "  屏幕显示商品详情页  "
        return _fake_urlopen_response(
            json.dumps({"choices": [{"message": {"content": content}}]}).encode()
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    out = v._call_vision("base64img==", "描述这张图")
    assert out == "屏幕显示商品详情页"  # 已 strip
    assert captured["url"] == "https://mock.test/v1/chat/completions"
    assert captured["auth"] == "Bearer sk-test-key"
    assert captured["timeout"] == 60
    assert captured["model"] == v.model


def test_call_vision_no_key_raises_runtime_error(monkeypatch, tmp_path):
    """环境变量无 key 且 MOBILEFLOW_ENV_FILE 指向不存在的文件 → RuntimeError。"""
    monkeypatch.delenv("MOBILEFLOW_VISION_API_KEY", raising=False)
    monkeypatch.delenv("AGNES_API_KEY", raising=False)
    monkeypatch.setenv("MOBILEFLOW_ENV_FILE", str(tmp_path / "does-not-exist.env"))
    v = VisionChannel(api_key="")
    with pytest.raises(RuntimeError, match="缺 API key"):
        v._call_vision("img", "prompt")


def test_call_vision_http_error_raises_runtime_error(monkeypatch):
    """urlopen 抛 HTTPError → 转 RuntimeError 并包含 HTTP 状态码。"""
    v = VisionChannel(api_key="sk-x")

    def raise_http_error(req, timeout=60):
        raise urllib.error.HTTPError(
            url=req.full_url, code=429, msg="Too Many Requests",
            hdrs={}, fp=io.BytesIO(b'{"error": "rate limited"}'),
        )

    monkeypatch.setattr("urllib.request.urlopen", raise_http_error)
    with pytest.raises(RuntimeError, match=r"HTTP 429.*rate limited"):
        v._call_vision("img", "prompt")


# ---------- 补充覆盖：.env 文件读 key + content 为 null 的响应 ----------


def test_call_vision_reads_key_from_env_file(monkeypatch, tmp_path):
    """key 从 MOBILEFLOW_ENV_FILE 文件读取（带引号剥除），请求携带该 key。"""
    env_file = tmp_path / "test.env"
    env_file.write_text('# comment\nAGNES_API_KEY="sk-from-env-file"\n', encoding="utf-8")
    monkeypatch.delenv("MOBILEFLOW_VISION_API_KEY", raising=False)
    monkeypatch.setenv("MOBILEFLOW_ENV_FILE", str(env_file))
    v = VisionChannel(api_key="")

    def fake_urlopen(req, timeout=60):
        assert req.get_header("Authorization") == "Bearer sk-from-env-file"
        return _fake_urlopen_response(b'{"choices":[{"message":{"content":"ok"}}]}')

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert v._call_vision("img", "p") == "ok"


def test_call_vision_null_content_returns_empty_string(monkeypatch):
    """choices 里 content 为 null → 返回空串而非报错。"""
    v = VisionChannel(api_key="sk-x")
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=60: _fake_urlopen_response(
            b'{"choices":[{"message":{"content":null}}]}'
        ),
    )
    assert v._call_vision("img", "p") == ""
