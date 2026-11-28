# -*- coding: utf-8 -*-
"""双申请交错：同目标路径并发双申请失败闭，恰一成一败，不留无挂载号的半截已挂。"""
import threading


def test_同目标双申请交错_恰一成一败(服务, 名空间键, 直查):
    轮数 = 10
    for 轮 in range(轮数):
        目标 = f"/mnt/撞{轮}"
        栅栏 = threading.Barrier(2)
        结果 = {}

        def 申请(i):
            栅栏.wait()
            结果[i] = 服务.post(
                "/演示/申请挂载",
                json={"名空间键": 名空间键, "源路径": "/a", "目标路径": 目标, "模式": "rbind"},
            )

        线程 = [threading.Thread(target=申请, args=(i,)) for i in range(2)]
        for t in 线程:
            t.start()
        for t in 线程:
            t.join(timeout=10)

        码 = sorted(结果[i].status_code for i in (0, 1))
        assert 码 == [200, 409], f"第{轮}轮双申请须恰一成一败，实得 {码}"

        行 = [m for m in 服务.get("/挂载账").json() if m["目标路径"] == 目标]
        assert len(行) == 1, f"第{轮}轮目标 {目标} 已挂行数须为 1"
        m = 行[0]
        assert m["状态"] == "已挂"
        assert m["挂载号"].startswith("mt-")
        # 胜者投影完整物化：闭包入账子路径 ≥1，无半截
        assert m["子路径条数"] >= 1
        清单 = 服务.get(f"/mnt/{m['挂载号']}/可见清单").json()
        assert 清单["可见路径列表"][0] == 目标
        assert 清单["子路径条数"] == m["子路径条数"]
        # 账中不得存在无挂载号的半截已挂
        assert all(x["挂载号"] for x in 直查("SELECT * FROM 挂载账"))
        幽灵 = 直查("SELECT * FROM 可见投影 WHERE 挂载号 NOT IN (SELECT 挂载号 FROM 挂载账)")
        assert 幽灵 == [], "败者不得留下幽灵投影"

    assert 服务.get("/总览").json()["已挂数"] == 轮数
