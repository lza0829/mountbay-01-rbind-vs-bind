# -*- coding: utf-8 -*-
"""申请中并发卸载：失败闭；半截投影整笔回到申请前水位，禁幽灵子路径。"""
import threading

from app.modules import tip_01_rbind_vs_bind as 绑定递归


def test_申请中并发卸载_失败闭并整笔回滚(服务, 名空间键, 直查):
    预存 = 服务.post(
        "/演示/申请挂载",
        json={"名空间键": 名空间键, "源路径": "/a", "目标路径": "/mnt/旧", "模式": "bind"},
    ).json()
    assert 预存["挂载号"].startswith("mt-")
    水位前 = 服务.get("/总览").json()["已挂数"]

    已进入 = threading.Event()
    放行 = threading.Event()
    捕获 = {}

    def 钩子(阶段, 上下文):
        if 阶段 == "入账后":
            捕获.update(上下文)
            已进入.set()
            assert 放行.wait(timeout=10)
            raise RuntimeError("演练故障：申请中交错后整笔失败")

    绑定递归.演练故障钩子 = 钩子

    结果 = {}

    def 申请():
        结果["r"] = 服务.post(
            "/演示/申请挂载",
            json={"名空间键": 名空间键, "源路径": "/a", "目标路径": "/mnt/新", "模式": "rbind"},
        )

    t = threading.Thread(target=申请)
    t.start()
    try:
        assert 已进入.wait(timeout=10), "申请未进入事务中段"
        mid = 捕获["挂载号"]
        assert mid.startswith("mt-")

        # 申请中改卸载：未提交的挂载对外不可见 → 失败闭 404
        r = 服务.post(f"/mnt/{mid}/umount")
        assert r.status_code == 404, r.text
        # 申请中读清单：同样不可见，不得出现「账已挂投影空窗」
        r = 服务.get(f"/mnt/{mid}/可见清单")
        assert r.status_code == 404, r.text
        # 申请中总览水位不变
        assert 服务.get("/总览").json()["已挂数"] == 水位前
    finally:
        放行.set()
        t.join(timeout=10)
    assert 结果["r"].status_code == 500, 结果["r"].text

    # 半截投影整笔回到申请前水位：账无此挂载、投影无幽灵、总览瞬时同源
    assert all(m["挂载号"] != mid for m in 服务.get("/挂载账").json())
    assert 直查("SELECT * FROM 可见投影 WHERE 挂载号=?", (mid,)) == []
    assert 服务.get("/总览").json()["已挂数"] == 水位前

    # 预存挂载不受影响，可正常卸载且投影同步清除
    assert 服务.post(f"/mnt/{预存['挂载号']}/umount").status_code == 200
    assert 直查("SELECT * FROM 可见投影 WHERE 挂载号=?", (预存["挂载号"],)) == []
    assert 服务.get("/总览").json()["已挂数"] == 水位前 - 1


def test_投影写入后提交前故障_整笔回滚(服务, 名空间键, 直查):
    """投影已写未提交时故障：整笔失败并回滚，账与投影都不留痕。"""
    水位前 = 服务.get("/总览").json()["已挂数"]

    def 钩子(阶段, 上下文):
        if 阶段 == "投影后":
            raise RuntimeError("演练故障：投影写入后提交前")

    绑定递归.演练故障钩子 = 钩子
    r = 服务.post(
        "/演示/申请挂载",
        json={"名空间键": 名空间键, "源路径": "/a", "目标路径": "/mnt/摔", "模式": "rbind"},
    )
    assert r.status_code == 500, r.text

    assert 服务.get("/挂载账").json() == [], "回滚后挂载账须无半截已挂"
    assert 直查("SELECT * FROM 可见投影") == [], "回滚后投影禁幽灵子路径"
    assert 服务.get("/总览").json()["已挂数"] == 水位前, "总览已挂数瞬时同源"
    验 = 服务.get("/载界验").json()
    assert not any("空窗" in i or "幽灵" in i for i in 验["issues"])
