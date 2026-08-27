"""Monkey 自动探索测试。"""
from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from mobileflow.monkey import MonkeyExplorer, _is_interactable, _is_permission_dialog, _parse_nodes
from tests._monkey_stub import (
    MockDriver,
    XML_ANR,
    XML_EMPTY,
    XML_LAUNCHER,
    XML_OK,
    XML_PERMISSION,
)


def _tmp(monkeypatch: pytest.MonkeyPatch) -> Path:
    p = Path("/tmp/monkey_test_out")
    if p.exists():
        for f in p.rglob("*"):
            if f.is_file():
                f.unlink()
    p.mkdir(parents=True, exist_ok=True)
    return p


def test_run_completes_max_steps(tmp_path: Path) -> None:
    drv = MockDriver()
    exp = MonkeyExplorer(drv, max_steps=5, max_session_min=1, output_dir=str(tmp_path))
    report = exp.run()
    assert report.total_steps == 5
    assert report.trajectory_path.exists()
    lines = report.trajectory_path.read_text().strip().split("\n")
    assert len(lines) == 5
    # 每行合法 json
    for ln in lines:
        obj = json.loads(ln)
        assert "action" in obj and "step" in obj and "ui_hash" in obj


def test_crash_on_action_exception_then_recover(tmp_path: Path) -> None:
    # 第一步 execute 抛异常 → 记 crash → home 重启 → 后续正常
    drv = MockDriver(execute_side_effect=[RuntimeError("boom"), "ok", "ok"])
    exp = MonkeyExplorer(drv, max_steps=3, max_session_min=1, output_dir=str(tmp_path))
    report = exp.run()
    assert any(c["type"] == "crash" for c in report.crashes)
    assert any("boom" in c["desc"] for c in report.crashes)
    # 重启时调用了 home
    assert any(c.get("action") == "home" for c in drv.execute_calls)


def test_stuck_detection_triggers_home(tmp_path: Path) -> None:
    # 连续相同 UI hash，触发 stuck → home 恢复
    drv = MockDriver(page_source_side_effect=[XML_OK] * 10)
    # 保证候选每次选到同一个元素，让动作都是 click，不改变 UI
    exp = MonkeyExplorer(drv, max_steps=10, max_session_min=1, output_dir=str(tmp_path), seed=1)
    report = exp.run()
    assert any(c["type"] == "stuck" for c in report.crashes)
    assert any(c.get("action") == "home" for c in drv.execute_calls)


def test_permission_dialog_auto_deny(tmp_path: Path) -> None:
    drv = MockDriver(page_source_side_effect=[XML_PERMISSION, XML_OK])
    exp = MonkeyExplorer(drv, max_steps=2, max_session_min=1, output_dir=str(tmp_path))
    report = exp.run()
    assert any(c["type"] == "permission" for c in report.crashes)
    # 拒绝点击应带 text="拒绝"
    deny_clicks = [c for c in drv.execute_calls if c.get("action") == "click"]
    assert any(c.get("target", {}).get("text") == "拒绝" for c in deny_clicks)


def test_focus_button_only_picks_clickable_button(tmp_path: Path) -> None:
    drv = MockDriver()
    exp = MonkeyExplorer(drv, max_steps=4, max_session_min=1, output_dir=str(tmp_path),
                         focus="button", seed=42)
    report = exp.run()
    assert report.total_steps > 0
    # 所有 click/long_click 的目标必须是 button（通过 resource_id 在 login/cancel 中）
    click_targets = [
        c.get("target", {}) for c in drv.execute_calls
        if c.get("action") in ("click", "long_click")
    ]
    for t in click_targets:
        rid = t.get("resource_id", "")
        assert "login" in rid or "cancel" in rid or rid == "", f"unexpected target: {t}"


def test_max_session_min_timeout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # 用递增计数器模拟时间流逝：每次调用 +1s，start=0，第2次=1 > max_session_sec(0.001*60=0.06)
    counter = {"v": 0.0}

    def fake_monotonic() -> float:
        counter["v"] += 1.0
        return counter["v"]

    monkeypatch.setattr("mobileflow.monkey.time.monotonic", fake_monotonic)
    drv = MockDriver()
    exp = MonkeyExplorer(drv, max_steps=1000, max_session_min=0.001, output_dir=str(tmp_path))
    report = exp.run()
    # 第一轮：start=fake()=>1.0，第二轮 while 检查 fake()=>2.0，差值 1.0 > 0.06 → break
    assert report.total_steps < 10


def test_empty_ui_records_crash(tmp_path: Path) -> None:
    drv = MockDriver(page_source_side_effect=[XML_EMPTY, XML_OK, XML_OK])
    exp = MonkeyExplorer(drv, max_steps=2, max_session_min=1, output_dir=str(tmp_path))
    report = exp.run()
    assert any("空" in c["desc"] for c in report.crashes)


def test_launcher_detected_as_crash(tmp_path: Path) -> None:
    drv = MockDriver(page_source_side_effect=[XML_LAUNCHER, XML_OK])
    exp = MonkeyExplorer(drv, max_steps=2, max_session_min=1, output_dir=str(tmp_path))
    report = exp.run()
    assert any("launcher" in c["desc"] for c in report.crashes)
    assert any(c.get("action") == "home" for c in drv.execute_calls)


def test_screenshot_saved_on_crash(tmp_path: Path) -> None:
    png_b64 = base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()
    drv = MockDriver(execute_side_effect=[RuntimeError("boom")], screenshot_b64=png_b64)
    exp = MonkeyExplorer(drv, max_steps=2, max_session_min=1, output_dir=str(tmp_path))
    exp.run()
    shots = list((tmp_path / "crashes").glob("crash_*.png"))
    assert len(shots) >= 1


def test_is_interactable() -> None:
    assert _is_interactable({"clickable": "true", "class": "Button"})
    assert _is_interactable({"clickable": "false", "class": "android.widget.EditText"})
    assert not _is_interactable({"clickable": "false", "class": "TextView"})


def test_is_permission_dialog() -> None:
    assert _is_permission_dialog(_parse_nodes(XML_PERMISSION)) is not None
    assert _is_permission_dialog(_parse_nodes(XML_OK)) is None
    assert _is_permission_dialog(_parse_nodes(XML_EMPTY)) is None
