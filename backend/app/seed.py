from app.db import 连接, 预置目录

STUBS = [
    "绑定递归",
    "传播切换撕裂",
    "忙点半截卸载",
    "跨名空间窥视",
    "只读叠写",
    "卸载序闸",
    "循环挂载检出",
    "延迟卸载",
    "挂载命名冲突",
    "根转移可见性",
    "叠挂覆盖裁决",
    "传播涟漪拒卸",
    "名空间冻结写闸",
    "挂载快照钉",
    "忙点继承",
    "卸载回声账",
    "只读升格窗",
    "窥视审计链",
]

建表 = """
CREATE TABLE IF NOT EXISTS 名空间册 (
  名空间键 TEXT PRIMARY KEY,
  别名 TEXT NOT NULL,
  类型 TEXT NOT NULL DEFAULT '主机',
  说明 TEXT NOT NULL DEFAULT '',
  入册时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 挂载账 (
  挂载号 TEXT PRIMARY KEY,
  名空间键 TEXT NOT NULL,
  源路径 TEXT NOT NULL,
  目标路径 TEXT NOT NULL,
  模式 TEXT NOT NULL DEFAULT 'bind',
  传播 TEXT NOT NULL DEFAULT 'private',
  状态 TEXT NOT NULL DEFAULT '已挂',
  只读 INTEGER NOT NULL DEFAULT 0,
  申请时 TEXT NOT NULL,
  卸载时 TEXT NOT NULL DEFAULT '',
  说明 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 忙点闸 (
  忙点号 TEXT PRIMARY KEY,
  挂载号 TEXT NOT NULL,
  占用说明 TEXT NOT NULL DEFAULT '',
  状态 TEXT NOT NULL DEFAULT '占用',
  占用时 TEXT NOT NULL,
  释放时 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 可见投影 (
  挂载号 TEXT NOT NULL,
  名空间键 TEXT NOT NULL,
  可见路径 TEXT NOT NULL,
  类别 TEXT NOT NULL DEFAULT '目标',
  入影时 TEXT NOT NULL,
  PRIMARY KEY (挂载号, 可见路径)
);
CREATE UNIQUE INDEX IF NOT EXISTS 已挂目标唯一
  ON 挂载账(名空间键, 目标路径) WHERE 状态='已挂';
CREATE TABLE IF NOT EXISTS 空桩 (
  名 TEXT PRIMARY KEY,
  状态 TEXT NOT NULL DEFAULT '空桩'
);
"""


def 回填可见投影(c) -> None:
    """历史已挂行补物化投影：与申请同一条计算路径，保证账影同票。"""
    from app.modules import tip_01_rbind_vs_bind as 绑定递归

    树 = 绑定递归.装载源树(预置目录)
    rows = c.execute("SELECT * FROM 挂载账 WHERE 状态='已挂'").fetchall()
    for m in rows:
        n = c.execute(
            "SELECT COUNT(*) n FROM 可见投影 WHERE 挂载号=?", (m["挂载号"],)
        ).fetchone()["n"]
        if n:
            continue
        try:
            集 = 绑定递归.计算可见集(m["源路径"], m["目标路径"], m["模式"], 树)
        except 绑定递归.模式非法:
            集 = [{"可见路径": m["目标路径"], "类别": "目标"}]
        for 行 in 集:
            c.execute(
                "INSERT OR IGNORE INTO 可见投影(挂载号,名空间键,可见路径,类别,入影时)"
                " VALUES (?,?,?,?,?)",
                (m["挂载号"], m["名空间键"], 行["可见路径"], 行["类别"], m["申请时"]),
            )


def 初始化库() -> None:
    with 连接() as c:
        c.executescript(建表)
        for n in STUBS:
            c.execute("INSERT OR IGNORE INTO 空桩(名) VALUES (?)", (n,))
        回填可见投影(c)
        c.commit()
