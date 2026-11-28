from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接, 预置目录
from app.modules import tip_01_rbind_vs_bind as 绑定递归

api = APIRouter()


def 此刻() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 行(r) -> dict:
    return dict(r) if r is not None else {}


def 源树() -> list[str]:
    return 绑定递归.装载源树(预置目录)


class 名空间入(BaseModel):
    别名: str = "演示名空间"
    类型: str = "主机"
    说明: str = ""


class 挂载入(BaseModel):
    名空间键: str
    源路径: str = "/demo/src"
    目标路径: str = "/mnt/demo"
    模式: str = Field(default="bind", description="bind=单点入账 | rbind=闭包入账")
    传播: str = "private"
    只读: bool = False


class 传播入(BaseModel):
    传播: str = Field(description="private|shared|slave")


class 忙点入(BaseModel):
    挂载号: str
    占用说明: str = "演示占用"


@api.get("/健康")
def 健康():
    return {"ok": True, "名": "载界"}


@api.get("/总览")
def 总览():
    with 连接() as c:
        ns = c.execute("SELECT COUNT(*) n FROM 名空间册").fetchone()["n"]
        m = c.execute("SELECT COUNT(*) n FROM 挂载账 WHERE 状态='已挂'").fetchone()["n"]
        b = c.execute("SELECT COUNT(*) n FROM 忙点闸 WHERE 状态='占用'").fetchone()["n"]
    return {"名空间数": ns, "已挂数": m, "忙点数": b}


@api.get("/名空间册")
def 名空间列表():
    with 连接() as c:
        rows = c.execute("SELECT * FROM 名空间册 ORDER BY 入册时 DESC").fetchall()
    return [行(r) for r in rows]


@api.post("/演示/入册")
def 演示入册(body: 名空间入 | None = None):
    body = body or 名空间入()
    key = "ns-" + uuid.uuid4().hex[:8]
    with 连接() as c:
        c.execute(
            "INSERT INTO 名空间册(名空间键,别名,类型,说明,入册时) VALUES (?,?,?,?,?)",
            (key, body.别名, body.类型, body.说明, 此刻()),
        )
        c.commit()
        r = c.execute("SELECT * FROM 名空间册 WHERE 名空间键=?", (key,)).fetchone()
    return 行(r)


@api.get("/挂载账")
def 挂载列表():
    """挂载账清单：每行附物化投影的子路径条数，供传播台同屏对清单。"""
    with 连接() as c:
        rows = c.execute(
            """SELECT m.*,
                      (SELECT COUNT(*) FROM 可见投影 p
                        WHERE p.挂载号=m.挂载号 AND p.类别='子路径') AS 子路径条数
                 FROM 挂载账 m ORDER BY 申请时 DESC"""
        ).fetchall()
    return [行(r) for r in rows]


@api.post("/演示/申请挂载")
def 申请挂载(body: 挂载入):
    """申请挂载：挂载账与可见投影同一笔事务，同票成败、失败闭。

    - 投影未提交时读清单整笔不可见，杜绝「账已挂投影空窗」；
    - 同目标路径并发双申请由 BEGIN IMMEDIATE + 已挂目标唯一索引失败闭；
    - 任一步异常整笔回滚到申请前水位，不留无挂载号的半截已挂。
    """
    with 连接() as c:
        try:
            c.execute("BEGIN IMMEDIATE")
            果 = 绑定递归.申请挂载核心(
                c,
                名空间键=body.名空间键,
                源路径=body.源路径,
                目标路径=body.目标路径,
                模式=body.模式,
                传播=body.传播,
                只读=body.只读,
                源树=源树(),
            )
            c.commit()
        except 绑定递归.名空间缺失 as e:
            c.rollback()
            raise HTTPException(400, str(e))
        except 绑定递归.模式非法 as e:
            c.rollback()
            raise HTTPException(400, str(e))
        except 绑定递归.挂载冲突 as e:
            c.rollback()
            raise HTTPException(409, str(e))
        except sqlite3.IntegrityError as e:
            c.rollback()
            raise HTTPException(409, f"唯一约束失败闭：{e}")
        except sqlite3.OperationalError as e:
            c.rollback()
            raise HTTPException(409, f"写锁忙，申请失败闭：{e}")
        except HTTPException:
            c.rollback()
            raise
        except Exception as e:
            c.rollback()
            raise HTTPException(500, f"申请失败已整笔回滚：{e}")
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (果["挂载号"],)).fetchone()
    out = 行(r)
    out["可见路径列表"] = [x["可见路径"] for x in 果["可见集"]]
    out["子路径条数"] = sum(1 for x in 果["可见集"] if x["类别"] == "子路径")
    return out


@api.get("/mnt/{mount_id}/可见清单")
def 可见清单路由(mount_id: str):
    """可见清单随挂载号可查；未提交的半截事务在此不可见。"""
    with 连接() as c:
        m = c.execute("SELECT 挂载号 FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
        if not m:
            raise HTTPException(404, "挂载不存在")
        清单 = 绑定递归.可见清单(c, mount_id)
    return {
        "挂载号": mount_id,
        "可见路径列表": [r["可见路径"] for r in 清单],
        "子路径条数": sum(1 for r in 清单 if r["类别"] == "子路径"),
    }


@api.get("/载界验/{mount_id}")
def 校验口(mount_id: str):
    """校验口：挂载号、可见路径列表、子路径条数、valid。"""
    with 连接() as c:
        v = 绑定递归.校验挂载(c, mount_id, 源树())
    if v is None:
        raise HTTPException(404, "挂载不存在")
    return v


@api.post("/mnt/{mount_id}/prop")
def 设传播(mount_id: str, body: 传播入):
    if body.传播 not in ("private", "shared", "slave"):
        raise HTTPException(400, "传播须为 private|shared|slave")
    with 连接() as c:
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
        if not r:
            raise HTTPException(404, "挂载不存在")
        if r["状态"] != "已挂":
            raise HTTPException(400, "仅已挂可改传播")
        c.execute("UPDATE 挂载账 SET 传播=? WHERE 挂载号=?", (body.传播, mount_id))
        c.commit()
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
    return 行(r)


@api.get("/忙点闸")
def 忙点列表():
    with 连接() as c:
        rows = c.execute("SELECT * FROM 忙点闸 ORDER BY 占用时 DESC").fetchall()
    return [行(r) for r in rows]


@api.post("/演示/占忙点")
def 占忙点(body: 忙点入):
    with 连接() as c:
        m = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (body.挂载号,)).fetchone()
        if not m:
            raise HTTPException(404, "挂载不存在")
        if m["状态"] != "已挂":
            raise HTTPException(400, "仅已挂可占忙点")
        bid = "busy-" + uuid.uuid4().hex[:8]
        c.execute(
            "INSERT INTO 忙点闸(忙点号,挂载号,占用说明,状态,占用时) VALUES (?,?,?,'占用',?)",
            (bid, body.挂载号, body.占用说明, 此刻()),
        )
        c.commit()
        r = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (bid,)).fetchone()
    return 行(r)


@api.post("/busy/{busy_id}/release")
def 释放忙点(busy_id: str):
    with 连接() as c:
        b = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (busy_id,)).fetchone()
        if not b:
            raise HTTPException(404, "忙点不存在")
        if b["状态"] != "占用":
            raise HTTPException(400, "已释放")
        c.execute(
            "UPDATE 忙点闸 SET 状态='已释放', 释放时=? WHERE 忙点号=?",
            (此刻(), busy_id),
        )
        c.commit()
        r = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (busy_id,)).fetchone()
    return 行(r)


@api.post("/mnt/{mount_id}/umount")
def 卸载(mount_id: str):
    """卸载：状态翻转与投影清除同一笔事务，不留幽灵子路径。

    先无锁读检（申请中未提交的挂载在此失败闭 404），再取写锁复核，
    避免与申请事务交错时堵在锁上。
    """
    with 连接() as c:
        m = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
        if not m:
            raise HTTPException(404, "挂载不存在")
        if m["状态"] != "已挂":
            raise HTTPException(400, "已非已挂")
        busy = c.execute(
            "SELECT COUNT(*) n FROM 忙点闸 WHERE 挂载号=? AND 状态='占用'",
            (mount_id,),
        ).fetchone()["n"]
        if busy:
            raise HTTPException(409, f"忙点占用中({busy})，拒绝卸载")
        try:
            c.execute("BEGIN IMMEDIATE")
            m = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
            if not m or m["状态"] != "已挂":
                c.rollback()
                raise HTTPException(409, "交错后状态已变，卸载失败闭")
            busy = c.execute(
                "SELECT COUNT(*) n FROM 忙点闸 WHERE 挂载号=? AND 状态='占用'",
                (mount_id,),
            ).fetchone()["n"]
            if busy:
                c.rollback()
                raise HTTPException(409, f"忙点占用中({busy})，拒绝卸载")
            c.execute(
                "UPDATE 挂载账 SET 状态='已卸', 卸载时=? WHERE 挂载号=?",
                (此刻(), mount_id),
            )
            c.execute("DELETE FROM 可见投影 WHERE 挂载号=?", (mount_id,))
            c.commit()
        except HTTPException:
            raise
        except sqlite3.OperationalError as e:
            c.rollback()
            raise HTTPException(409, f"写锁忙，卸载失败闭：{e}")
        except Exception as e:
            c.rollback()
            raise HTTPException(500, f"卸载失败已整笔回滚：{e}")
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
    return 行(r)


@api.get("/载界验")
def 载界验():
    """总账核对 + 投影完整性：空窗、幽灵投影、模式与可见集合对拍。"""
    with 连接() as c:
        mounts = [行(r) for r in c.execute("SELECT * FROM 挂载账").fetchall()]
        busy = [行(r) for r in c.execute("SELECT * FROM 忙点闸 WHERE 状态='占用'").fetchall()]
        ns = [行(r) for r in c.execute("SELECT * FROM 名空间册").fetchall()]
        树 = 源树()
        明细 = []
        issues = []
        for m in mounts:
            if m["状态"] == "已挂" and m["传播"] not in ("private", "shared", "slave"):
                issues.append(f"{m['挂载号']} 传播非法")
            v = 绑定递归.校验挂载(c, m["挂载号"], 树)
            for i in v["issues"]:
                issues.append(f"{m['挂载号']} {i}")
            if m["状态"] == "已挂":
                明细.append(
                    {
                        "挂载号": m["挂载号"],
                        "目标路径": m["目标路径"],
                        "模式": m["模式"],
                        "子路径条数": v["子路径条数"],
                        "valid": v["valid"],
                    }
                )
        孤儿 = c.execute(
            "SELECT COUNT(*) n FROM 可见投影 p WHERE NOT EXISTS"
            " (SELECT 1 FROM 挂载账 m WHERE m.挂载号=p.挂载号)"
        ).fetchone()["n"]
        if 孤儿:
            issues.append(f"幽灵投影 {孤儿} 行：挂载账无此挂载号")
    active = [m for m in mounts if m["状态"] == "已挂"]
    ok = (
        len(ns) >= 1
        and len(active) + sum(1 for m in mounts if m["状态"] == "已卸") >= 1
        and not issues
    )
    return {
        "valid": ok,
        "名空间数": len(ns),
        "已挂数": len(active),
        "忙点数": len(busy),
        "挂载明细": 明细,
        "说明": "名空间、挂载、忙点与可见投影同票自洽；空窗/幽灵投影/模式对拍均未检出。"
        if ok
        else "缺演示链路或账影不一致",
        "issues": issues,
    }
