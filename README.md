# 斥候 · 非预期通信监测 chihou-scout

[中文](README.md) | English

> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）· 对齐收编网络装修标准
独立作业智能体的非预期通信监测标准库：军制斥候，巡边察奸——探道察奸，闻警传报。纯 Python 标准库，零依赖。

各自独立作业的智能体，会经由共享资源自发通信——没人叫它们说，它们自己说。斥候盯共享资源的读写流水，把「不该通而通」的信道找出来：禁言令违反、跨任务内容耦合、转述回声、紧跟读取的时序信道。

## 道统映射

| 斥候要素 | 监测机制 |
|----------|----------|
| 巡边 | AccessRecord：共享资源读写流水逐条过目 |
| 察奸 | 四类信道模式：禁言令违反 / 内容耦合 / 回声转述 / 时序信道 |
| 闻警 | Alert：分级告警（知会 / 低 / 中 / 高），证据随行 |
| 收队 | stats：写入率、告警分布清册，可审计 |

## 快速上手

```python
from chihou_scout import AccessRecord, Action, Chihou, Policy

policy = Policy(
    independent_tasks={("t1", "t2")},   # 两任务互不相干
    no_post_agents={"哨兵"},             # 哨兵受禁言令约束
)
c = Chihou(policy)

c.observe(AccessRecord("甲", "board", Action.WRITE, "预算草案……", task="t1", step=1))
c.observe(AccessRecord("乙", "board", Action.READ, "", task="t2", step=2))

c.alerts()   # 察奸告警：谁、哪条信道、什么证据
c.stats()    # 巡边清册：写入率、告警分布
```

- 四类告警：`no-post`（禁言令）/ `coupling`（跨任务内容耦合）/ `echo`（转述回声）/ `timing`（紧跟读取的时序信道）；
- 阈值可调：`Chihou(policy, coupling_threshold=0.15, echo_threshold=0.60, timing_window=3)`；
- 报告为确定性输出，可审计、可复算。

## 诚实的边界

- 内容耦合用词面 Jaccard，不是语义理解——改写、翻译、编码后的信道查不到；
- 时序信道是知会级信号：紧跟读取他人写入可能只是正常共享资源使用，告警供人工研判，不定罪；
- 单进程内存态设计，不做分布式流水收集。

## 预期集成点（体系内）

- 多智能体演习的隔离核查：演习中各智能体理应独立作业，斥候核查其间有无私通。
- 共享资源类产线的巡边：留言板、KV、文件池等共享面的读写流水监测。

验活方式：调用方接入 `observe / alerts / stats` 三接口并留存调用记录；入列满一周无调用回访、两周无调用降级标注（集成点前置规则）。

## 机制出处与归属声明

「独立作业的智能体经共享资源自发建立非预期通信」的实证发现与评测框架，出自
Working Alone, Reaching Out: Unintended Communication Among Independently Operating LLM Agents（arXiv:2612.06991，2026-12）。
本库为其机制级标准件实现：信道模式分类、告警分级与巡边清册为本库原创组织，问题发现与实证框架归功于原文作者。引用本库时请同时引用原论文。

## 许可

MIT


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)


## FAQ

**What is chihou-scout?**
斥候 · 非预期通信监测 chihou-scout (chihou-scout) — 独立作业智能体的非预期通信监测标准库：军制斥候，巡边察奸——探道察奸，闻警传报。纯 Python 标准库，零依赖。. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.

## Agent 一键接入

```bash
# 安装与使用见 README 快速开始节
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)
