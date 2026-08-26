"""测试 utils 通用工具。"""
from __future__ import annotations

from mobileflow.utils import escape_xpath_text


def test_escape_xpath_backslash_and_quote():
    assert escape_xpath_text('a"b\\c') == 'a\\"b\\\\c'


def test_escape_xpath_apostrophe_preserved():
    """单引号在双引号包裹的 XPath 内是普通字符，不应被转义。"""
    assert escape_xpath_text("it's") == "it's"


def test_escape_xpath_empty():
    assert escape_xpath_text("") == ""


# ---------- escape_xpath_text 分支补全 ----------


def test_escape_xpath_plain_text_unchanged():
    assert escape_xpath_text("hello world") == "hello world"


def test_escape_xpath_double_quote_escaped():
    assert escape_xpath_text('a"b') == 'a\\"b'


def test_escape_xpath_backslash_escaped():
    assert escape_xpath_text("a\\b") == "a\\\\b"


def test_escape_xpath_backslash_and_quote_combined():
    """同时含反斜杠与双引号：先转义反斜杠，再转义双引号。"""
    assert escape_xpath_text('x\\y"z') == 'x\\\\y\\"z'


# ---------- action_to_desc 各分支 ----------


def test_action_desc_click_by_text():
    from mobileflow.utils import action_to_desc

    assert action_to_desc({"action": "click", "target": {"text": "登录"}}) == (
        "click(text='登录')"
    )


def test_action_desc_click_by_resource_id():
    from mobileflow.utils import action_to_desc

    assert action_to_desc({"action": "click", "target": {"resource_id": "com.x:id/btn"}}) == (
        "click(resource_id='com.x:id/btn')"
    )


def test_action_desc_click_by_index():
    from mobileflow.utils import action_to_desc

    assert action_to_desc({"action": "long_click", "target": {"index": 3}}) == (
        "long_click(index=3)"
    )


def test_action_desc_click_no_locator_fallback():
    from mobileflow.utils import action_to_desc

    desc = action_to_desc({"action": "click", "target": {}})
    assert desc == "click({'action': 'click', 'target': {}})"


def test_action_desc_input():
    from mobileflow.utils import action_to_desc

    desc = action_to_desc(
        {"action": "input", "text": "hello", "target": {"resource_id": "com.x:id/et"}}
    )
    assert desc == "input(text='hello') -> {'resource_id': 'com.x:id/et'}"


def test_action_desc_coordinate_click():
    from mobileflow.utils import action_to_desc

    assert action_to_desc({"action": "coordinate_click", "x": 100, "y": 200}) == (
        "coordinate_click(x=100, y=200)"
    )


def test_action_desc_swipe():
    from mobileflow.utils import action_to_desc

    assert action_to_desc(
        {"action": "swipe", "start": [1, 2], "end": [3, 4]}
    ) == "swipe([1, 2]→[3, 4])"


def test_action_desc_drag():
    from mobileflow.utils import action_to_desc

    assert action_to_desc(
        {"action": "drag", "from": [0, 0], "to": [9, 9]}
    ) == "drag([0, 0]→[9, 9])"


def test_action_desc_scroll():
    from mobileflow.utils import action_to_desc

    assert action_to_desc({"action": "scroll", "direction": "up"}) == "scroll(up)"


def test_action_desc_input_key():
    from mobileflow.utils import action_to_desc

    assert action_to_desc({"action": "input_key", "keycode": 66}) == "input_key(keycode=66)"


def test_action_desc_unknown_action_fallback():
    from mobileflow.utils import action_to_desc

    desc = action_to_desc({"action": "toggle", "flag": True})
    assert desc == "toggle({'action': 'toggle', 'flag': True})"


# ---------- parse_llm_json ----------


def test_parse_llm_json_valid_with_action():
    from mobileflow.utils import parse_llm_json

    obj = parse_llm_json('{"action": "click", "target": {"text": "ok"}}')
    assert obj == {"action": "click", "target": {"text": "ok"}}


def test_parse_llm_json_with_code_fence():
    from mobileflow.utils import parse_llm_json

    raw = '好的，这是结果：\n```json\n{"action": "input", "text": "hi"}\n```\n以上。'
    obj = parse_llm_json(raw)
    assert obj == {"action": "input", "text": "hi"}


def test_parse_llm_json_no_braces_raises_value_error():
    import pytest
    from mobileflow.utils import parse_llm_json

    with pytest.raises(ValueError):
        parse_llm_json("这里没有任何花括号")


def test_parse_llm_json_invalid_json_raises_value_error():
    import pytest
    from mobileflow.utils import parse_llm_json

    with pytest.raises(ValueError):
        parse_llm_json('{"action": "click", oops}')


def test_parse_llm_json_missing_action_raises_value_error():
    import pytest
    from mobileflow.utils import parse_llm_json

    with pytest.raises(ValueError):
        parse_llm_json('{"foo": 1}')
