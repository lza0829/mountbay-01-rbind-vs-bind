# -*- coding: utf-8 -*-
"""申请瞬间读清单：申请成功与立刻读可见清单并发，失败闭，禁「账已挂投影空窗」。"""
import threading


def test_申请瞬间并发读清单_不见空窗(服务, 名空间键):
    错误 = []
    停下 = threading.Event()
    轮数 = 12

    def 读者():
        while not 停下.is_set():
            try:
                前 = 服务.get("/总览").json()["已挂数"]
                账 = 服务.get("/挂载账").json()
                后 = 服务.get("/总览").json()["已挂数"]
                已挂 = [m for m in 账 if m["状态"] == "已挂"]
                # 总览与挂载账瞬时同源：并发写下账读数必被前后两次总览夹住，
                # 不得出现总览多记（幻影）或账多总览少（半截）
                if not (前 <= len(已挂) <= 后):
                    错误.append(f"总览[{前},{后}] 夹不住挂载账{len(已挂)}")
                for m in 已挂:
                    清单 = 服务.get(f"/mnt/{m['挂载号']}/可见清单").json()
                    列 = 清单["可见路径列表"]
                    if not 列:
                        错误.append(f"{m['挂载号']} 账已挂投影空窗")
                        continue
                    if 列[0] != m["目标路径"]:
                        错误.append(f"{m['挂载号']} 清单首行非目标行: {列}")
                    期望子 = 1 if m["模式"] == "rbind" else 0
                    if 清单["子路径条数"] != 期望子:
                        错误.append(f"{m['挂载号']} 模式{m['模式']}子路径{清单['子路径条数']} != {期望子}")
                    if 清单["子路径条数"] != m["子路径条数"]:
                        错误.append(f"{m['挂载号']} 账影条数对不齐")
            except Exception as e:
                错误.append(f"读者异常 {e!r}")

    读者们 = [threading.Thread(target=读者) for _ in range(2)]
    for t in 读者们:
        t.start()
    try:
        for i in range(轮数):
            模式 = "rbind" if i % 2 == 0 else "bind"
            r = 服务.post(
                "/演示/申请挂载",
                json={"名空间键": 名空间键, "源路径": "/a", "目标路径": f"/mnt/瞬{i}", "模式": 模式},
            )
            assert r.status_code == 200, r.text
            m = r.json()
            # 申请成功立刻读清单：投影必须与账同票可见
            清单 = 服务.get(f"/mnt/{m['挂载号']}/可见清单").json()
            assert 清单["可见路径列表"], "申请成功立刻读见投影空窗"
            assert 清单["子路径条数"] == (1 if 模式 == "rbind" else 0)
            # 校验口立刻对拍
            v = 服务.get(f"/载界验/{m['挂载号']}").json()
            assert v["valid"] is True, v["issues"]
    finally:
        停下.set()
        for t in 读者们:
            t.join(timeout=10)
    assert not 错误, 错误[:5]
    # 写停后静态水位：总览与挂载账严格同源
    账 = 服务.get("/挂载账").json()
    assert 服务.get("/总览").json()["已挂数"] == sum(1 for m in 账 if m["状态"] == "已挂") == 轮数
