# -*- coding: utf-8 -*-
"""刀口01 绑定递归：rbind(闭包入账) vs bind(单点入账) 的可见投影实现。

可见性结局二选一，由申请时的「模式」决定并物化进可见投影表：
  - 闭包入账（模式 rbind）：申请成功后源树一级子路径一并进入可见投影，
    载界验子路径条数 > 0；
  - 单点入账（模式 bind）：申请成功后可见投影仅目标一行，子路径条数 = 0。

硬约束：
  - 挂载账与可见投影同一笔事务提交，同票成败；投影未提交时读清单不得
    出现「账已挂投影空窗」，任一步失败整笔回滚到申请前水位；
  - 同目标路径并发双申请失败闭，不留无挂载号的半截已挂；
  - 模式不是文案：校验口按源树+模式重算期望可见集，与物化投影对拍，
    只改文案不改可见集合会被判 invalid。
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

夹具目录名 = "01-rbind-vs-bind"
源树文件名 = "源树.json"
挂载号前缀 = "mt-"

# 压测/演练专用钩子：callable(阶段: str, 上下文: dict) -> None。
# 在事务内「入账后」「投影后」两个阶段的提交前被调用；抛异常即整笔回滚。
# 生产路径不得设置；仅测试进程内使用。
演练故障钩子 = None


class 名空间缺失(Exception):
    pass


class 挂载冲突(Exception):
    pass


class 模式非法(Exception):
    pass


def 此刻() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 装载源树(预置目录) -> list[str]:
    """读取 fixtures/01-rbind-vs-bind/源树.json；缺文件时视为空树。"""
    p = Path(预置目录) / 夹具目录名 / 源树文件名
    if not p.exists():
        return []
    数据 = json.loads(p.read_text(encoding="utf-8"))
    return sorted(数据.get("路径", []))


def 一级子路径(源树: list[str], 源路径: str) -> list[str]:
    """源路径的直接下级（一级）路径，按字典序稳定返回。"""
    前缀 = 源路径.rstrip("/") + "/"
    子 = []
    for p in 源树:
        if p == 源路径 or not p.startswith(前缀):
            continue
        余 = p[len(前缀):]
        if 余 and "/" not in 余:
            子.append(p)
    return sorted(子)


def 计算可见集(源路径: str, 目标路径: str, 模式: str, 源树: list[str]) -> list[dict]:
    """按模式物化可见集：返回 [{可见路径, 类别}]，首行必为目标行。

    rbind → 闭包入账：目标行 + 源树一级子路径映射到目标下；
    bind  → 单点入账：仅目标行。
    """
    if 模式 not in ("bind", "rbind"):
        raise 模式非法(f"模式须为 bind|rbind，收到 {模式!r}")
    目标 = 目标路径.rstrip("/") or "/"
    行 = [{"可见路径": 目标, "类别": "目标"}]
    if 模式 == "rbind":
        前缀 = 源路径.rstrip("/") + "/"
        for 子 in 一级子路径(源树, 源路径):
            余 = 子[len(前缀):]
            行.append({"可见路径": (目标.rstrip("/") + "/" + 余) if 目标 != "/" else "/" + 余, "类别": "子路径"})
    return 行


def 申请挂载核心(
    c,
    *,
    名空间键: str,
    源路径: str,
    目标路径: str,
    模式: str,
    传播: str,
    只读: bool,
    源树: list[str],
) -> dict:
    """同事务写挂载账 + 可见投影；任一步失败整笔回滚（失败闭）。

    调用方须已持有写事务（BEGIN IMMEDIATE）。本函数不提交也不回滚，
    由路由层统一 commit/rollback，保证「账已挂投影空窗」不可见。
    """
    if 模式 not in ("bind", "rbind"):
        raise 模式非法(f"模式须为 bind|rbind，收到 {模式!r}")
    ns = c.execute("SELECT 1 FROM 名空间册 WHERE 名空间键=?", (名空间键,)).fetchone()
    if not ns:
        raise 名空间缺失("名空间不存在")
    撞 = c.execute(
        "SELECT 挂载号 FROM 挂载账 WHERE 名空间键=? AND 目标路径=? AND 状态='已挂'",
        (名空间键, 目标路径),
    ).fetchone()
    if 撞:
        raise 挂载冲突(f"目标路径已被 {撞['挂载号']} 占用，双申请失败闭")

    mid = 挂载号前缀 + uuid.uuid4().hex[:8]
    c.execute(
        """INSERT INTO 挂载账(挂载号,名空间键,源路径,目标路径,模式,传播,状态,只读,申请时)
           VALUES (?,?,?,?,?,?, '已挂', ?, ?)""",
        (mid, 名空间键, 源路径, 目标路径, 模式, 传播, 1 if 只读 else 0, 此刻()),
    )
    if 演练故障钩子 is not None:
        演练故障钩子("入账后", {"挂载号": mid, "目标路径": 目标路径})

    可见集 = 计算可见集(源路径, 目标路径, 模式, 源树)
    for 行 in 可见集:
        c.execute(
            "INSERT INTO 可见投影(挂载号,名空间键,可见路径,类别,入影时) VALUES (?,?,?,?,?)",
            (mid, 名空间键, 行["可见路径"], 行["类别"], 此刻()),
        )
    if 演练故障钩子 is not None:
        演练故障钩子("投影后", {"挂载号": mid, "目标路径": 目标路径, "可见集": 可见集})

    return {"挂载号": mid, "可见集": 可见集}


def 可见清单(c, 挂载号: str) -> list[dict]:
    rows = c.execute(
        "SELECT 可见路径,类别 FROM 可见投影 WHERE 挂载号=? ORDER BY 类别 DESC, 可见路径",
        (挂载号,),
    ).fetchall()
    return [dict(r) for r in rows]


def 子路径条数(c, 挂载号: str) -> int:
    return c.execute(
        "SELECT COUNT(*) n FROM 可见投影 WHERE 挂载号=? AND 类别='子路径'",
        (挂载号,),
    ).fetchone()["n"]


def 校验挂载(c, 挂载号: str, 源树: list[str]) -> dict | None:
    """校验口：返回 挂载号/可见路径列表/子路径条数/valid。

    valid 规则（失败闭）：
      - 已挂 ⇒ 投影至少含目标行（否则即「账已挂投影空窗」）；
      - 已挂 ⇒ 物化投影与按源树+模式重算的期望可见集一致
        （只改模式文案不改可见集合在此现形）；
      - 已卸 ⇒ 投影必须为空（禁幽灵子路径）。
    """
    m = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (挂载号,)).fetchone()
    if not m:
        return None
    清单 = 可见清单(c, 挂载号)
    路径列 = [r["可见路径"] for r in 清单]
    子数 = sum(1 for r in 清单 if r["类别"] == "子路径")
    issues: list[str] = []
    if m["状态"] == "已挂":
        if not 路径列:
            issues.append("账已挂投影空窗")
        try:
            期望 = 计算可见集(m["源路径"], m["目标路径"], m["模式"], 源树)
        except 模式非法 as e:
            issues.append(str(e))
        else:
            if [r["可见路径"] for r in 期望] != 路径列:
                issues.append("投影与模式不符：可见集合未随模式物化")
    if m["状态"] == "已卸" and 路径列:
        issues.append("已卸残留幽灵投影")
    return {
        "挂载号": 挂载号,
        "名空间键": m["名空间键"],
        "状态": m["状态"],
        "模式": m["模式"],
        "可见路径列表": 路径列,
        "子路径条数": 子数,
        "valid": not issues,
        "issues": issues,
    }
