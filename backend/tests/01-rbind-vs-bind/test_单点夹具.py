# -*- coding: utf-8 -*-
"""单点夹具：bind 申请成功后可见投影仅目标一行，子路径条数 =0，与闭包结局可分。"""
from conftest import 读夹具


def test_单点夹具_仅目标一行(服务, 名空间键):
    夹具 = 读夹具("单点夹具.json")
    期望 = 夹具["期望"]

    r = 服务.post("/演示/申请挂载", json={**夹具["申请"], "名空间键": 名空间键})
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["挂载号"].startswith(期望["挂载号前缀"])
    assert m["状态"] == "已挂"
    assert m["子路径条数"] == 期望["子路径条数"]
    assert m["可见路径列表"] == 期望["可见含"], "单点入账可见投影须仅目标一行"
    for p in 期望["可见不含"]:
        assert p not in m["可见路径列表"], f"单点入账禁见子路径 {p}"

    # 校验口：同源同树但结局=0，与闭包夹具严格可分
    v = 服务.get(f"/载界验/{m['挂载号']}").json()
    assert v["valid"] is True and v["issues"] == []
    assert v["子路径条数"] == 期望["载界验子路径条数"] == 0
    assert v["可见路径列表"] == 期望["可见含"]
    for p in 期望["可见不含"]:
        assert p not in v["可见路径列表"]

    # 挂载账/传播台/载界验三处条数同为 0
    账行 = next(x for x in 服务.get("/挂载账").json() if x["挂载号"] == m["挂载号"])
    assert 账行["子路径条数"] == 0
    验 = 服务.get("/载界验").json()
    明细 = next(x for x in 验["挂载明细"] if x["挂载号"] == m["挂载号"])
    assert 明细["子路径条数"] == 0
    assert 验["valid"] is True, 验["issues"]

    清单 = 服务.get(f"/mnt/{m['挂载号']}/可见清单").json()
    assert 清单["可见路径列表"] == 期望["可见含"]
    assert 清单["子路径条数"] == 0
