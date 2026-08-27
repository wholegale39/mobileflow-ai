"""Monkey 测试专用 MockDriver。"""
from __future__ import annotations

import base64
from typing import Any


XML_OK = """
<hierarchy>
  <node class="android.widget.Button" resource-id="com.app:id/login"
        text="登录" clickable="true" bounds="[0,0][100,50]" />
  <node class="android.widget.EditText" resource-id="com.app:id/name"
        text="" clickable="true" bounds="[0,60][200,100]" />
  <node class="android.widget.TextView" text="Hello" clickable="false" bounds="[0,110][100,140]" />
  <node class="android.widget.Button" resource-id="com.app:id/cancel"
        text="取消" clickable="true" bounds="[0,150][100,200]" />
</hierarchy>
"""

XML_PERMISSION = """
<hierarchy>
  <node class="android.widget.TextView" text="允许访问相机吗？" clickable="false" bounds="[0,0][300,50]" />
  <node class="android.widget.Button" text="允许" clickable="true" bounds="[100,100][200,150]" />
  <node class="android.widget.Button" text="拒绝" clickable="true" bounds="[210,100][310,150]" />
</hierarchy>
"""

XML_EMPTY = "<hierarchy></hierarchy>"

XML_LAUNCHER = """
<hierarchy activity="com.android.launcher3.Launcher">
  <node class="android.widget.TextView" text="Home" clickable="false" />
</hierarchy>
"""

XML_ANR = "<hierarchy><node class=\"android.widget.FrameLayout\" clickable=\"false\" /></hierarchy>"


class MockDriver:
    def __init__(
        self,
        *,
        page_source_side_effect: list[str] | None = None,
        execute_side_effect: list[Any] | None = None,
        screenshot_b64: str | None = "iVBORw0KGgo=",  # 1x1 png base64
    ) -> None:
        self.page_source_side_effect = page_source_side_effect or [XML_OK]
        self.execute_side_effect = execute_side_effect or ["ok"]
        self._screenshot_b64 = screenshot_b64
        self.page_source_calls: list[int] = []
        self.execute_calls: list[dict[str, Any]] = []

    def page_source(self) -> str:
        idx = len(self.page_source_calls)
        self.page_source_calls.append(idx)
        if idx < len(self.page_source_side_effect):
            v = self.page_source_side_effect[idx]
            if isinstance(v, Exception):
                raise v
            return v
        return self.page_source_side_effect[-1]

    def execute_action(self, action: dict[str, Any]) -> str:
        self.execute_calls.append(action)
        idx = len(self.execute_calls) - 1
        if idx < len(self.execute_side_effect):
            v = self.execute_side_effect[idx]
            if isinstance(v, Exception):
                raise v
            return str(v) if v is not None else "ok"
        return "ok"

    def screenshot_b64(self) -> str | None:
        return self._screenshot_b64
