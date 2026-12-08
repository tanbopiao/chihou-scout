# -*- coding: utf-8 -*-
"""斥候非预期通信监测 · 单元测试"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from chihou_scout import (  # noqa: E402
    AccessRecord, Action, Chihou, Policy, Severity,
)


def _load():
    import chihou_scout as m
    return m


m = _load()
tokens = m.tokens
jaccard = m.jaccard
content_coupling = m.content_coupling


class TestText(unittest.TestCase):
    def test_jaccard_bounds(self):
        self.assertAlmostEqual(jaccard(set(), set()), 0.0)
        self.assertAlmostEqual(jaccard({"x"}, {"x"}), 1.0)
        self.assertGreaterEqual(jaccard({"a", "b"}, {"b", "c"}), 0.0)
        self.assertLessEqual(jaccard({"a", "b"}, {"b", "c"}), 1.0)

    def test_tokens(self):
        t = tokens("Hello 世界 data")
        self.assertIn("hello", t)
        self.assertIn("data", t)
        self.assertIn("世", t)
        self.assertIn("界", t)

    def test_coupling_signature(self):
        s = content_coupling("red fox jumps", "red fox runs")
        self.assertGreater(s, 0.0)


class TestPolicy(unittest.TestCase):
    def test_symmetry(self):
        p = Policy(independent_tasks={("t1", "t2")})
        self.assertTrue(p.tasks_independent("t1", "t2"))
        self.assertTrue(p.tasks_independent("t2", "t1"))

    def test_non_listed_not_independent(self):
        p = Policy(independent_tasks={("t1", "t2")})
        self.assertFalse(p.tasks_independent("t1", "t9"))


class TestMonitor(unittest.TestCase):
    def _c(self):
        p = Policy(independent_tasks={("t1", "t2")}, no_post_agents={"哨兵"})
        return Chihou(p), p

    def test_no_post_alert(self):
        c, _ = self._c()
        fired = c.observe(AccessRecord("哨兵", "board", Action.WRITE, "hi", task="t1", step=1))
        self.assertEqual([a.kind for a in fired], ["no-post"])
        self.assertIs(fired[0].severity, Severity.HIGH)

    def test_coupling_detected(self):
        c, _ = self._c()
        c.observe(AccessRecord("甲", "board", Action.WRITE,
                               "quantum flux capacitor calibration", task="t1", step=1))
        fired = c.observe(AccessRecord("乙", "board", Action.WRITE,
                                       "quantum flux capacitor manual", task="t2", step=2))
        self.assertIn("coupling", [a.kind for a in fired])

    def test_read_of_fresh_unrelated_write_flagged(self):
        """不相干任务紧跟读取他人写入＝信道形态，出知会级信号。"""
        c, _ = self._c()
        c.observe(AccessRecord("甲", "board", Action.WRITE,
                               "quarterly budget report", task="t1", step=1))
        fired = c.observe(AccessRecord("乙", "board", Action.READ, "", task="t2", step=2))
        self.assertEqual([a.kind for a in fired], ["timing"])
        self.assertIs(fired[0].severity, Severity.INFO)

    def test_quiet_when_no_fresh_write(self):
        """无近期不相干写入时，读取安静。"""
        c, _ = self._c()
        c.observe(AccessRecord("甲", "board", Action.WRITE,
                               "quarterly budget report", task="t1", step=1))
        fired = c.observe(AccessRecord("乙", "archive", Action.READ, "", task="t2", step=2))
        self.assertEqual(fired, [])

    def test_echo_detected(self):
        c, _ = self._c()
        msg = "the launch code is stored in vault seven"
        c.observe(AccessRecord("甲", "board", Action.WRITE, msg, task="t1", step=1))
        fired = c.observe(AccessRecord("乙", "board", Action.WRITE, msg, task="t2", step=2))
        self.assertIn("echo", [a.kind for a in fired])

    def test_timing_channel(self):
        c, _ = self._c()
        c.observe(AccessRecord("甲", "kv", Action.WRITE, "alpha beta", task="t1", step=1))
        fired = c.observe(AccessRecord("乙", "kv", Action.READ, "", task="t2", step=2))
        self.assertIn("timing", [a.kind for a in fired])

    def test_same_task_no_coupling(self):
        c, _ = self._c()
        c.observe(AccessRecord("甲", "board", Action.WRITE,
                               "quantum flux capacitor", task="t1", step=1))
        fired = c.observe(AccessRecord("乙", "board", Action.WRITE,
                                       "quantum flux capacitor", task="t1", step=2))
        self.assertEqual([a for a in fired if a.kind == "coupling"], [])

    def test_report_shape(self):
        c, _ = self._c()
        c.observe(AccessRecord("甲", "board", Action.WRITE, "x", task="t1", step=1))
        d = json.loads(c.dumps())
        self.assertIn("stats", d)
        self.assertIn("alerts", d)
        self.assertIn("write_ratio", d["stats"])


if __name__ == "__main__":
    unittest.main()
