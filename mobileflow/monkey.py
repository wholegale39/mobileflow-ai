"""Monkey 自动探索 —— 无人值守随机操作，发现崩溃 / 死循环 / 权限阻塞。

和现有「用例生成 → Agent 执行 → 自愈 → 记忆」互补：
用例生成是"有目的地造用例"，Monkey 是"无目的地探索找 UI 分支和崩溃"。

三种策略：
  - entropy：优先从未操作过的元素/区域挑选，覆盖更广
  - random：纯随机
  - coverage：等价于 entropy（activity 覆盖最大化需要真实 UI 图，简化退化）

崩溃检测五类：闪退 / ANR / stuck / 权限弹窗 / activity 异常。
"""
from __future__ import annotations

import base64
import hashlib
import json
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mobileflow.ui_tree import _parse_nodes


@dataclass
class MonkeyReport:
    total_steps: int
    crashes: list[dict[str, Any]]
    activities: set[str]
    element_types: dict[str, int]
    trajectory_path: Path | None
    screenshots_dir: Path | None


# 随机输入用英文词表（避免中文输入法干扰）
_INPUT_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789"

# 权限弹窗关键词 → 拒绝文案
_DENY_KEYS = ("拒绝", "deny", "don't allow", "disallow")
_ALLOW_KEYS = ("允许", "allow", "permit")


def _ui_hash(xml: str) -> str:
    """从 XML 直接压缩出稳定哈希（排除 bounds 微动）。"""
    nodes = _parse_nodes(xml)
    parts = []
    for n in nodes:
        text = (n.get("text", "") or "").strip()
        desc = (n.get("content-desc", "") or "").strip()
        rid = (n.get("resource-id", "") or "").strip().split("/")[-1]
        label = text or desc
        parts.append(f"{label}|{rid}|{n.get('clickable','')}")
    return hashlib.md5("\n".join(parts).encode()).hexdigest()


def _is_interactable(n: dict[str, str]) -> bool:
    return n.get("clickable") == "true" or "EditText" in n.get("class", "")


def _is_permission_dialog(nodes: list[dict[str, str]]) -> dict[str, str] | None:
    """检测权限弹窗：含 允许/允许类 和 拒绝类 按钮。返回拒绝按钮节点或 None。"""
    allow_hit = False
    deny_node: dict[str, str] | None = None
    for n in nodes:
        text = ((n.get("text", "") or "") + " " + (n.get("content-desc", "") or "")).strip().lower()
        if any(k in text for k in _ALLOW_KEYS):
            allow_hit = True
        if any(k in text for k in _DENY_KEYS):
            deny_node = n
    return deny_node if allow_hit and deny_node else None


def _random_input(rng: random.Random, n: int = 6) -> str:
    """生成 2-8 位随机英文+数字短串。"""
    n = rng.randint(2, min(8, n))
    return "".join(rng.choice(_INPUT_CHARS) for _ in range(n))


class MonkeyExplorer:
    def __init__(
        self,
        driver: Any,
        *,
        max_steps: int = 200,
        max_session_min: float = 30.0,
        seed: int | None = None,
        strategy: str = "entropy",
        focus: str | None = None,
        output_dir: str = "./monkey_output",
        llm: Any = None,  # 可选，给崩溃场景写自然语言描述（本版暂用固定模板）
        app_package: str | None = None,
    ) -> None:
        self.driver = driver
        self.max_steps = max_steps
        self.max_session_sec = max_session_min * 60.0
        self.strategy = strategy
        self.focus = focus
        self.app_package = app_package
        self.llm = llm
        self.rng = random.Random(seed)
        self.output_dir = Path(output_dir)
        self.crashes_dir = self.output_dir / "crashes"
        self.crashes_dir.mkdir(parents=True, exist_ok=True)
        self.trajectory_path = self.output_dir / "trajectory.jsonl"

        # 状态
        self._crashes: list[dict[str, Any]] = []
        self._activities: set[str] = set()
        self._element_types: dict[str, int] = {}
        self._touched: set[str] = set()
        self._last_ui_hash: str | None = None
        self._stuck_streak = 0
        self._step = 0

    # ---------- 入口 ----------

    def run(self) -> MonkeyReport:
        start = time.monotonic()
        if self.app_package:
            self._open_app()

        while self._step < self.max_steps:
            if time.monotonic() - start > self.max_session_sec:
                break
            self._step_loop()

        return MonkeyReport(
            total_steps=self._step,
            crashes=list(self._crashes),
            activities=set(self._activities),
            element_types=dict(self._element_types),
            trajectory_path=self.trajectory_path,
            screenshots_dir=self.crashes_dir,
        )

    # ---------- 主循环单步 ----------

    def _step_loop(self) -> None:
        try:
            xml = self.driver.page_source()
        except Exception as e:  # noqa: BLE001
            self._record_crash(f"page_source 失败: {e}")
            self._restart_app()
            return

        nodes = _parse_nodes(xml)
        cur_hash = _ui_hash(xml)
        self._record_activity(xml)

        # 空 UI → 闪退
        if not nodes:
            self._record_crash("UI 树为空（疑似闪退）")
            self._restart_app()
            return

        # ANR 简单检测：连续两次 hash 相同且元素极少
        if cur_hash == self._last_ui_hash and len(nodes) <= 2:
            self._record_crash("疑似 ANR：UI 极少且无变化")
            self._restart_app()
            return

        # stuck 检测
        if self._same_hash(cur_hash):
            self._stuck_streak += 1
            if self._stuck_streak >= 3:
                self._crashes.append({
                    "type": "stuck",
                    "steps_before": self._step,
                    "ui_hash": cur_hash,
                    "desc": f"UI 连续 {self._stuck_streak} 步无变化",
                })
                self._stuck_streak = 0
                self.driver.execute_action({"action": "home"})
                return
        else:
            self._stuck_streak = 0

        # 权限弹窗
        deny = _is_permission_dialog(nodes)
        if deny:
            self._crashes.append({
                "type": "permission",
                "steps_before": self._step,
                "ui_hash": cur_hash,
                "desc": "检测到权限弹窗，自动拒绝",
            })
            self.driver.execute_action({"action": "click", "target": {"text": deny.get("text", "") or deny.get("content-desc", "")}})
            self._record(nodes, cur_hash, {"action": "deny_permission", "element": deny})
            return

        # 选元素+动作
        candidates = self._filter_candidates(nodes)
        if not candidates:
            self._step += 1
            return

        idx, elem = self._pick(candidates)
        action = self._make_action(elem)

        try:
            result = self.driver.execute_action(action)
        except Exception as e:  # noqa: BLE001
            self._record_crash(f"动作执行异常: {e}")
            self._restart_app()
            return

        self._record(nodes, cur_hash, action, result)

    # ---------- 元素筛选 & 选择 ----------

    def _filter_candidates(self, nodes: list[dict[str, str]]) -> list[tuple[int, dict[str, str]]]:
        out: list[tuple[int, dict[str, str]]] = []
        for i, n in enumerate(nodes):
            if not _is_interactable(n):
                continue
            if self.focus == "button":
                if "Button" not in n.get("class", ""):
                    continue
            elif self.focus == "text":
                cls = n.get("class", "")
                if "Text" not in cls:
                    continue
            out.append((i, n))
        return out

    def _pick(self, candidates: list[tuple[int, dict[str, str]]]) -> tuple[int, dict[str, str]]:
        if self.strategy in ("entropy", "coverage"):
            # 优先从未操作过的元素中挑
            unseen = [(i, n) for (i, n) in candidates if self._elem_key(n) not in self._touched]
            pool = unseen or candidates
        else:
            pool = candidates
        return self.rng.choice(pool)

    def _elem_key(self, n: dict[str, str]) -> str:
        rid = (n.get("resource-id") or "").strip()
        if rid:
            return f"rid:{rid.split('/')[-1]}"
        text = (n.get("text") or n.get("content-desc") or "").strip()
        return f"text:{text}" if text else ""

    # ---------- 动作构造 ----------

    def _make_action(self, elem: dict[str, str]) -> dict[str, Any]:
        cls = elem.get("class", "")
        rid = (elem.get("resource-id") or "").strip()
        text = (elem.get("text") or "").strip()
        desc = (elem.get("content-desc") or "").strip()
        target: dict[str, Any] = {}
        if rid:
            target["resource_id"] = rid
        elif text:
            target["text"] = text
        elif desc:
            target["text"] = desc

        # EditText → input
        if "EditText" in cls:
            return {"action": "input", "target": target, "text": _random_input(self.rng)}

        clickable = elem.get("clickable") == "true"
        r = self.rng.random()
        if clickable and r < 0.7:
            return {"action": "click", "target": target}
        if clickable and r < 0.85:
            return {"action": "long_click", "target": target}
        if r < 0.95:
            return {"action": "scroll", "direction": self.rng.choice(["up", "down"])}
        return {"action": "click", "target": target}

    # ---------- 事件记录 ----------

    def _record(
        self,
        nodes: list[dict[str, str]],
        ui_hash: str,
        action: dict[str, Any],
        result: str = "",
    ) -> None:
        self._step += 1
        # 元素类型分布
        classes = [n.get("class", "unknown").split(".")[-1] for n in nodes]
        for c in classes:
            self._element_types[c] = self._element_types.get(c, 0) + 1
        # 记录已操作
        target = action.get("target") or {}
        rid = target.get("resource_id") or target.get("text")
        if rid:
            self._touched.add(f"rid:{rid}")
        # trajectory JSONL
        self.trajectory_path.parent.mkdir(parents=True, exist_ok=True)
        with self.trajectory_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({
                "ts": time.time(),
                "step": self._step,
                "action": action,
                "result": result,
                "ui_hash": ui_hash,
            }, ensure_ascii=False) + "\n")

    def _same_hash(self, h: str) -> bool:
        if h == self._last_ui_hash:
            return True
        self._last_ui_hash = h
        return False

    def _record_activity(self, xml: str) -> None:
        # 从 XML 根节点找 activity 属性（部分设备会在根 node 带 activity）
        m = __import__("re").search(r'activity="([^"]+)"', xml)
        if m:
            self._activities.add(m.group(1))
        # launcher 异常检测（闪退回桌面）
        if "launcher" in xml.lower():
            self._record_crash("activity 跳回 launcher（闪退）")
            self._restart_app()

    def _record_crash(self, desc: str) -> None:
        self._crashes.append({
            "type": "crash",
            "steps_before": self._step,
            "ui_hash": self._last_ui_hash or "",
            "desc": desc,
        })
        self._save_screenshot()

    # ---------- 崩溃处理 & 重启 ----------

    def _save_screenshot(self) -> None:
        try:
            b64 = self.driver.screenshot_b64()
        except Exception:  # noqa: BLE001
            return
        if not b64:
            return
        name = f"crash_{len(self._crashes)}_{(self._last_ui_hash or 'x')[:8]}.png"
        path = self.crashes_dir / name
        try:
            path.write_bytes(base64.b64decode(b64))
        except Exception:  # noqa: BLE001
            return

    def _open_app(self) -> None:
        if not self.app_package:
            return
        try:
            self.driver.execute_action({"action": "open_app", "package": self.app_package})
        except Exception:  # noqa: BLE001
            return

    def _restart_app(self) -> None:
        try:
            self.driver.execute_action({"action": "home"})
        except Exception:  # noqa: BLE001
            pass
        if self.app_package:
            self._open_app()
        self._last_ui_hash = None
        self._stuck_streak = 0
