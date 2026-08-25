"""Agent RAG 阈值可配置 + 后置语义验证。"""
from __future__ import annotations

from unittest.mock import MagicMock

from mobileflow.agent import Agent
from mobileflow.driver import DryDriver


SAMPLE_UI = "<node index=0 text=确定/><node index=1 text=取消/>"


def _base_agent(llm, driver, **kwargs):
    from mobileflow.memory import MemoryEngine

    mem = MagicMock(spec=MemoryEngine)
    mem.lookup.return_value = None  # 精确未命中，走 RAG
    mem.stats.return_value = {"chains": 0, "stable": 0}

    agent = Agent(llm, driver, max_steps=5, memory=mem, skills=None, settle_wait=0.0, **kwargs)
    driver.page_source.return_value = SAMPLE_UI
    driver.execute_action.return_value = "ok"
    return agent


def _rag_recall(done_tail: bool = True):
    def _inner(task):
        actions = [{"action": "done"}] if done_tail else [{"action": "click", "target": {"text": "x"}}]
        return {"task": "相似", "similarity": 0.5, "actions": actions}

    return _inner


def test_rag_verify_passed(monkeypatch):
    """RAG 命中 + 后置验证全部通过 → via=memory_rag。"""
    llm = MagicMock()
    driver = MagicMock(spec=DryDriver)

    agent = _base_agent(llm, driver, rag_threshold=0.4)
    monkeypatch.setattr(agent, "_rag_recall", _rag_recall(done_tail=True))
    # _ui_hash 需要返回不同值模拟 UI 变化
    monkeypatch.setattr(agent, "_ui_hash", MagicMock(side_effect=["a", "b", "c", "d", "e", "f"]))

    result = agent.run("测试任务")
    assert result["via"] == "memory_rag"
    assert llm.call_count == 0


def test_rag_verify_failed_no_done(monkeypatch):
    """RAG 命中但动作链无 done 收尾 → 验证失败，降级在线决策。"""
    llm = MagicMock()
    llm.decide_action.return_value = {"action": "done", "summary": "完成"}
    driver = MagicMock(spec=DryDriver)

    agent = _base_agent(llm, driver, rag_threshold=0.4)
    monkeypatch.setattr(agent, "_rag_recall", _rag_recall(done_tail=False))
    monkeypatch.setattr(agent, "_ui_hash", MagicMock(side_effect=["a", "b", "c", "d", "e", "f"]))

    result = agent.run("测试任务")
    # 降级走在线决策，LLM 被调用
    assert llm.decide_action.called


def test_rag_threshold_too_high_no_hit(monkeypatch):
    """rag_threshold 设为极高值 → _rag_recall 返回 None → 走在线决策。"""
    llm = MagicMock()
    llm.decide_action.return_value = {"action": "done", "summary": "完成"}
    driver = MagicMock(spec=DryDriver)

    agent = _base_agent(llm, driver, rag_threshold=0.99)
    monkeypatch.setattr(agent, "_rag_recall", MagicMock(return_value=None))

    result = agent.run("新任务")
    assert llm.decide_action.called
    assert result["status"] in ("done", "stuck", "timeout")