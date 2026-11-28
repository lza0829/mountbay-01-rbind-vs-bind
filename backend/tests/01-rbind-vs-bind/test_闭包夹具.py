# -*- coding: utf-8 -*-
"""闭包夹具：rbind 申请成功后源树一级子路径一并进入可见投影，子路径条数 ≥1。"""
from conftest import 读夹具


def test_闭包夹具_子路径一并入账(服务, 名空间键):
    夹具 = 读夹具("闭包夹具.json")
    期望 = 夹具["期望"]

    r = 服务.post("/演示/申请挂载", json={**夹具["申请"], "名空间键": 名空间键})
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["挂载号"].startswith(期望["挂载号前缀"])
    assert m["状态"] == "已挂"
    assert m["子路径条数"] >= 期望["子路径条数下限"]
    for p in 期望["可见含"]:
        assert p in m["可见路径列表"], f"申请回包缺可见路径 {p}"

    # 校验口：挂载号、可见路径列表、子路径条数、valid
    v = 服务.get(f"/载界验/{m['挂载号']}").json()
    assert v["挂载号"] == m["挂载号"]
    assert v["valid"] is True and v["issues"] == []
    assert v["子路径条数"] >= 期望["载界验子路径条数下限"]
    for p in 期望["可见含"]:
        assert p in v["可见路径列表"], f"校验口缺可见路径 {p}"

    # 挂载账与传播台同屏对清单：两处子路径条数一致且 >0
    账行 = next(x for x in 服务.get("/挂载账").json() if x["挂载号"] == m["挂载号"])
    assert 账行["子路径条数"] == v["子路径条数"]
    验 = 服务.get("/载界验").json()
    明细 = next(x for x in 验["挂载明细"] if x["挂载号"] == m["挂载号"])
    assert 明细["子路径条数"] == v["子路径条数"] > 0
    assert 验["valid"] is True, 验["issues"]

    # 可见清单独立可查
    清单 = 服务.get(f"/mnt/{m['挂载号']}/可见清单").json()
    assert 清单["可见路径列表"] == v["可见路径列表"]
    assert 清单["子路径条数"] == v["子路径条数"]
