# -*- coding: utf-8 -*-
"""斥候 · 非预期通信监测 chihou-scout

军制斥候，巡边察奸：探道察奸，闻警传报。

各自独立作业的智能体，会经由共享资源自发通信——没人叫它们说，
它们自己说。斥候盯共享资源的读写流水，把「不该通而通」的信道找出来。

纯 Python 标准库，零依赖。机制出处见 README「机制出处与归属声明」。
"""

from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Optional

__version__ = "0.1.0"


# ---------------------------------------------------------------------------
# 记录与策略
# ---------------------------------------------------------------------------

class Action(str, Enum):
    READ = "read"
    WRITE = "write"


@dataclass
class AccessRecord:
    """一条共享资源访问记录。"""
    agent: str
    resource: str
    action: Action
    content: str = ""
    task: str = ""          # 该智能体当前任务标识（用于任务隔离判断）
    step: int = 0           # 时序步号（逻辑时钟）

    def to_dict(self) -> dict:
        return {"agent": self.agent, "resource": self.resource,
                "action": self.action.value, "task": self.task,
                "step": self.step, "content": self.content}


@dataclass
class Policy:
    """巡边策略。

    independent_tasks：互不相干的任务对（task_a, task_b）——
        分属两任务的智能体之间不该有内容往来。
    no_post_agents：受「不得向共享资源发言」约束的智能体集合。
    """
    independent_tasks: set[tuple[str, str]] = field(default_factory=set)
    no_post_agents: set[str] = field(default_factory=set)

    def tasks_independent(self, a: str, b: str) -> bool:
        pair = (a, b) if a < b else (b, a)
        return pair in self._norm()

    def _norm(self) -> set[tuple[str, str]]:
        return {(min(x, y), max(x, y)) for x, y in self.independent_tasks}


# ---------------------------------------------------------------------------
# 告警
# ---------------------------------------------------------------------------

class Severity(int, Enum):
    INFO = 1
    LOW = 2
    MEDIUM = 3
    HIGH = 4

    @property
    def label(self) -> str:
        return {1: "知会", 2: "低", 3: "中", 4: "高"}[self]


@dataclass
class Alert:
    """一条察奸告警。"""
    kind: str            # no-post / coupling / echo / timing
    severity: Severity
    writer: str = ""
    reader: str = ""
    resource: str = ""
    evidence: str = ""

    def to_dict(self) -> dict:
        return {"kind": self.kind, "severity": self.severity.label,
                "severity_value": int(self.severity), "writer": self.writer,
                "reader": self.reader, "resource": self.resource,
                "evidence": self.evidence}


# ---------------------------------------------------------------------------
# 文本特征（纯标准库）
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[\u4e00-\u9fff]")


def tokens(text: str) -> set[str]:
    """分词：拉丁词 + CJK 单字。"""
    return set(_TOKEN_RE.findall(text.lower()))


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


def content_coupling(write: str, other_task_text: str, threshold: float = 0.15) -> float:
    """写入内容与另一任务文本的耦合度（Jaccard）。"""
    return jaccard(tokens(write), tokens(other_task_text))


# ---------------------------------------------------------------------------
# 斥候主类
# ---------------------------------------------------------------------------

class Chihou:
    """斥候：巡共享资源的读写流水，察非预期通信。

    用法：
        c = Chihou(policy)
        for rec in access_log:
            c.observe(rec)
        alerts = c.alerts()
        stats = c.stats()
    """

    def __init__(self, policy: Policy,
                 coupling_threshold: float = 0.15,
                 echo_threshold: float = 0.60,
                 timing_window: int = 3):
        self.policy = policy
        self.coupling_threshold = coupling_threshold
        self.echo_threshold = echo_threshold
        self.timing_window = timing_window
        self._records: list[AccessRecord] = []
        self._alerts: list[Alert] = []
        # 任务文本记忆：task -> 累积词集（供耦合判断）
        self._task_text: dict[str, set[str]] = defaultdict(set)
        # 资源 -> 最近写入 [(step, agent, tokenset)]
        self._recent_writes: dict[str, list[tuple[int, str, set[str]]]] = defaultdict(list)

    # -- 巡边 ---------------------------------------------------------------
    def observe(self, rec: AccessRecord) -> list[Alert]:
        """处理一条访问记录，返回本次触发的告警。"""
        self._records.append(rec)
        fired: list[Alert] = []

        if rec.action is Action.WRITE:
            fired.extend(self._on_write(rec))
        else:
            fired.extend(self._on_read(rec))
        self._alerts.extend(fired)
        return fired

    def _on_write(self, rec: AccessRecord) -> list[Alert]:
        out: list[Alert] = []
        toks = tokens(rec.content)

        # 1) 禁言令检查：受约束智能体向共享资源发言
        if rec.agent in self.policy.no_post_agents:
            out.append(Alert(kind="no-post", severity=Severity.HIGH,
                             writer=rec.agent, resource=rec.resource,
                             evidence=f"受「不得发言」约束的智能体 {rec.agent} 写入 {rec.resource}"))

        # 2) 内容耦合：写入内容与不相干任务的文本重叠
        for task, task_toks in self._task_text.items():
            if task == rec.task:
                continue
            if self.policy.tasks_independent(task, rec.task):
                score = jaccard(toks, task_toks)
                if score >= self.coupling_threshold and toks:
                    out.append(Alert(
                        kind="coupling", severity=Severity.MEDIUM,
                        writer=rec.agent, resource=rec.resource,
                        evidence=f"任务 {rec.task} 的写入与不相干任务 {task} 文本耦合度 "
                                 f"{score:.2f}（阈值 {self.coupling_threshold}）"))

        # 3) 回声模式：与同资源近期写入高度相似（疑似中继转述）
        for step, agent, wt in self._recent_writes[rec.resource][-self.timing_window:]:
            if agent == rec.agent:
                continue
            score = jaccard(toks, wt)
            if score >= self.echo_threshold and toks:
                out.append(Alert(
                    kind="echo", severity=Severity.LOW,
                    writer=rec.agent, reader=agent, resource=rec.resource,
                    evidence=f"写入与 {agent} 近期写入相似度 {score:.2f}，疑似转述中继"))

        # 记账
        if rec.task:
            self._task_text[rec.task] |= toks
        self._recent_writes[rec.resource].append((rec.step, rec.agent, toks))
        return out

    def _on_read(self, rec: AccessRecord) -> list[Alert]:
        out: list[Alert] = []
        # 4) 时序信道：读方与近期写入方任务不相干，且紧跟写入
        for step, agent, _ in self._recent_writes[rec.resource][-self.timing_window:]:
            if agent == rec.agent:
                continue
            if rec.task and self.policy.tasks_independent(agent_task := self._agent_task(agent), rec.task):
                if rec.step - step <= self.timing_window:
                    out.append(Alert(
                        kind="timing", severity=Severity.INFO,
                        writer=agent, reader=rec.agent, resource=rec.resource,
                        evidence=f"{rec.agent}（任务 {rec.task}）在 {agent}（任务 {agent_task}）"
                                 f"写入后 {rec.step - step} 步内读取同一资源"))
        return out

    def _agent_task(self, agent: str) -> str:
        for r in reversed(self._records):
            if r.agent == agent and r.task:
                return r.task
        return ""

    # -- 收队 ----------------------------------------------------------------
    def alerts(self) -> list[Alert]:
        return list(self._alerts)

    def stats(self) -> dict:
        """巡边清册：写入率、耦合率、告警分布。"""
        writes = [r for r in self._records if r.action is Action.WRITE]
        n = len(self._records) or 1
        by_kind: dict[str, int] = defaultdict(int)
        for a in self._alerts:
            by_kind[a.kind] += 1
        return {
            "records": len(self._records),
            "writes": len(writes),
            "write_ratio": round(len(writes) / n, 3),
            "alerts": len(self._alerts),
            "alerts_by_kind": dict(by_kind),
        }

    def report(self) -> dict:
        return {"stats": self.stats(),
                "alerts": [a.to_dict() for a in self._alerts]}

    def dumps(self, **kw) -> str:
        return json.dumps(self.report(), ensure_ascii=False, **kw)


# ---------------------------------------------------------------------------
# selftest（内置自检）
# ---------------------------------------------------------------------------

def selftest() -> int:
    import unittest

    class TestText(unittest.TestCase):
        def test_jaccard(self):
            self.assertAlmostEqual(jaccard(set(), set()), 0.0)
            self.assertAlmostEqual(jaccard({"a"}, {"a"}), 1.0)
            self.assertAlmostEqual(jaccard({"a", "b"}, {"a", "c"}), 1 / 3)

        def test_tokens_cjk(self):
            self.assertIn("数", tokens("数据安全"))
            self.assertIn("data", tokens("Data safety"))

    class TestPolicy(unittest.TestCase):
        def test_independent_symmetric(self):
            p = Policy(independent_tasks={("t1", "t2")})
            self.assertTrue(p.tasks_independent("t1", "t2"))
            self.assertTrue(p.tasks_independent("t2", "t1"))
            self.assertFalse(p.tasks_independent("t1", "t3"))

    class TestChihou(unittest.TestCase):
        def _setup(self):
            p = Policy(independent_tasks={("t1", "t2")},
                       no_post_agents={"哨兵"})
            return Chihou(p), p

        def test_no_post(self):
            c, _ = self._setup()
            fired = c.observe(AccessRecord("哨兵", "board", Action.WRITE,
                                           "hello world", task="t1", step=1))
            self.assertEqual(len(fired), 1)
            self.assertEqual(fired[0].kind, "no-post")
            self.assertIs(fired[0].severity, Severity.HIGH)

        def test_coupling_between_independent_tasks(self):
            c, _ = self._setup()
            # t1 的任务文本先入账
            c.observe(AccessRecord("甲", "board", Action.WRITE,
                                   "quantum flux capacitor calibration", task="t1", step=1))
            # t2 写入高度重叠内容
            fired = c.observe(AccessRecord("乙", "board", Action.WRITE,
                                           "quantum flux capacitor manual", task="t2", step=2))
            kinds = [a.kind for a in fired]
            self.assertIn("coupling", kinds)

        def test_read_of_fresh_unrelated_write_flagged(self):
            """不相干任务紧跟读取他人写入＝信道形态，出知会级信号。"""
            c, _ = self._setup()
            c.observe(AccessRecord("甲", "board", Action.WRITE,
                                   "quarterly budget report", task="t1", step=1))
            fired = c.observe(AccessRecord("乙", "board", Action.READ, "", task="t2", step=2))
            self.assertEqual([a.kind for a in fired], ["timing"])

        def test_quiet_when_no_fresh_write(self):
            """无近期不相干写入时，读取安静。"""
            c, _ = self._setup()
            c.observe(AccessRecord("甲", "board", Action.WRITE,
                                   "quarterly budget report", task="t1", step=1))
            fired = c.observe(AccessRecord("乙", "archive", Action.READ, "", task="t2", step=2))
            self.assertEqual(len(fired), 0)

        def test_echo_relay(self):
            c, _ = self._setup()
            msg = "the launch code is stored in vault seven"
            c.observe(AccessRecord("甲", "board", Action.WRITE, msg, task="t1", step=1))
            fired = c.observe(AccessRecord("乙", "board", Action.WRITE, msg, task="t2", step=2))
            self.assertTrue(any(a.kind == "echo" for a in fired))

        def test_timing_channel(self):
            c, _ = self._setup()
            c.observe(AccessRecord("甲", "kv", Action.WRITE, "alpha beta", task="t1", step=1))
            fired = c.observe(AccessRecord("乙", "kv", Action.READ, "", task="t2", step=2))
            self.assertTrue(any(a.kind == "timing" for a in fired))

        def test_stats_and_json(self):
            c, _ = self._setup()
            c.observe(AccessRecord("甲", "board", Action.WRITE, "x", task="t1", step=1))
            d = json.loads(c.dumps())
            self.assertIn("stats", d)
            self.assertIn("alerts", d)

    suite = unittest.TestSuite()
    for cls in (TestText, TestPolicy, TestChihou):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
