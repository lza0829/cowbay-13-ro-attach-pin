"""只读挂载钉：快照声明只读卷后落只读钉证，升层代与可写差分闸钉。

权威架构：钉证只跟只读卷声明侧（本模块的 只读钉证 表），快照侧不存证，双写即错。
声明服务、钉证表、升代闸三者贯通：声明只读 -> 同事务落只读卷态与钉证；
升层代/可写差分 -> 先过闸，缺钉失败闭（错码 只读钉空）。
"""
from __future__ import annotations

from app.modules import 影卷栈

影卷异常 = 影卷栈.影卷异常
现在 = 影卷栈.现在
新号 = 影卷栈.新号

钉前缀 = "只钉-"
错码缺钉 = "只读钉空"
错码禁升 = "只读禁升"
错码禁差 = "只读禁差"


def 初始化(c) -> None:
    # 钉证字段仅：只钉号 / 快照号 / 只读卷号 / 钉时。禁路径挂载类字段入库。
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 只读钉证 (
  只钉号 TEXT PRIMARY KEY,
  快照号 TEXT NOT NULL UNIQUE,
  只读卷号 TEXT NOT NULL,
  钉时 TEXT NOT NULL
);
"""
    )


def 清台清钉(c) -> None:
    c.execute("DELETE FROM 只读钉证")
    c.commit()


def 备种(c) -> dict | None:
    """seed：保证册上有一行可声明只读的活快照。"""
    if c.execute("SELECT COUNT(*) FROM 快照簿 WHERE 态='活'").fetchone()[0] > 0:
        return None
    卷 = c.execute(
        "SELECT 卷号 FROM 卷册 WHERE 态 IN ('源','克隆') ORDER BY 入册时, 卷号 LIMIT 1"
    ).fetchone()
    if not 卷:
        return None
    return 影卷栈.演示快照(c, 卷["卷号"])


def _取钉(c, 快照号: str):
    return c.execute("SELECT * FROM 只读钉证 WHERE 快照号=?", (快照号,)).fetchone()


def _取只读卷(c, 快照号: str):
    return c.execute(
        "SELECT * FROM 卷册 WHERE 父快照=? AND 态='只读'", (快照号,)
    ).fetchone()


def 钉有效(c, 快照号: str):
    """钉证齐全且与卷册只读态互指才认钉；邻快照钉证贴本快照在此切开。"""
    钉 = _取钉(c, 快照号)
    if not 钉:
        return None
    if not (
        str(钉["只钉号"]).startswith(钉前缀) and 钉["只读卷号"] and 钉["钉时"]
    ):
        return None
    卷 = c.execute(
        "SELECT * FROM 卷册 WHERE 卷号=? AND 态='只读' AND 父快照=?",
        (钉["只读卷号"], 快照号),
    ).fetchone()
    return 钉 if 卷 else None


def 闸(c, 快照号: str, 动作: str = "升代") -> tuple[bool, str, object]:
    """升代/可写差分共用闸。有钉拒；有残（钉空/态残）失败闭；干净放行。"""
    钉 = 钉有效(c, 快照号)
    if 钉:
        return False, (错码禁升 if 动作 == "升代" else 错码禁差), 钉
    if _取钉(c, 快照号) or _取只读卷(c, 快照号):
        return False, 错码缺钉, None
    return True, "", None


def 声明只读(c, 快照号: str) -> dict:
    """声明入口。只钉号系统生成，禁运营手填；态与证同事务同向落。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        快 = c.execute("SELECT * FROM 快照簿 WHERE 快照号=?", (快照号,)).fetchone()
        if not 快:
            raise 影卷异常("快照不存在")
        if 快["态"] != "活":
            raise 影卷异常("快照态不可声明只读")
        钉 = 钉有效(c, 快照号)
        if 钉:
            c.commit()
            return {
                "ok": True,
                "复钉": True,
                "快照号": 快照号,
                "只钉号": 钉["只钉号"],
                "只读卷号": 钉["只读卷号"],
                "钉时": 钉["钉时"],
            }
        # 半截残桩同事务自愈清掉，再落新钉
        c.execute("DELETE FROM 只读钉证 WHERE 快照号=?", (快照号,))
        c.execute("DELETE FROM 卷册 WHERE 父快照=? AND 态='只读'", (快照号,))
        ts = 现在()
        只钉号 = 新号("只钉")
        只读卷号 = 新号("只卷")
        c.execute(
            "INSERT INTO 卷册(卷号,名,态,父快照,入册时) VALUES(?,?,?,?,?)",
            (只读卷号, f"只读{快照号[-6:]}", "只读", 快照号, ts),
        )
        c.execute(
            "INSERT INTO 只读钉证(只钉号,快照号,只读卷号,钉时) VALUES(?,?,?,?)",
            (只钉号, 快照号, 只读卷号, ts),
        )
        c.commit()
        return {
            "ok": True,
            "复钉": False,
            "快照号": 快照号,
            "只钉号": 只钉号,
            "只读卷号": 只读卷号,
            "钉时": ts,
        }
    except Exception:
        c.rollback()
        raise


def 解除只读(c, 快照号: str) -> dict:
    """解除声明：同事务清只读态与钉证，之后才许升代。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        清证 = c.execute("DELETE FROM 只读钉证 WHERE 快照号=?", (快照号,)).rowcount
        清态 = c.execute(
            "DELETE FROM 卷册 WHERE 父快照=? AND 态='只读'", (快照号,)
        ).rowcount
        c.commit()
        return {"ok": True, "快照号": 快照号, "清证": 清证, "清态": 清态}
    except Exception:
        c.rollback()
        raise


def 演示抽钉(c, 快照号: str) -> dict:
    """演示钩：只抽钉证留只读态，验升代闸缺钉失败闭。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        抽去 = c.execute("DELETE FROM 只读钉证 WHERE 快照号=?", (快照号,)).rowcount
        c.commit()
    except Exception:
        c.rollback()
        raise
    return {
        "ok": True,
        "快照号": 快照号,
        "抽去": 抽去,
        "余只读态": "只读" if _取只读卷(c, 快照号) else "无",
    }


def _快照行(c, 快照号: str):
    快 = c.execute("SELECT * FROM 快照簿 WHERE 快照号=?", (快照号,)).fetchone()
    if not 快:
        raise 影卷异常("快照不存在")
    return 快


def 升层代(c, 快照号: str) -> dict:
    """升代入口（与声明入口分键）。缺钉回包带固定错码 只读钉空。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        快 = _快照行(c, 快照号)
        if 快["态"] != "活":
            raise 影卷异常("快照态不可升代")
        放行, 错码, 钉 = 闸(c, 快照号, "升代")
        if not 放行:
            c.commit()
            return {
                "ok": False,
                "错码": 错码,
                "快照号": 快照号,
                "只钉号": 钉["只钉号"] if 钉 else "",
                "层代": 快["层代"],
            }
        新代 = 快["层代"] + 1
        c.execute("UPDATE 快照簿 SET 层代=? WHERE 快照号=?", (新代, 快照号))
        c.commit()
        return {"ok": True, "错码": "", "快照号": 快照号, "层代": 新代}
    except Exception:
        c.rollback()
        raise


def 可写差分(c, 快照号: str) -> dict:
    """可写差分入口（与声明入口分键）。只读后必须红。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        快 = _快照行(c, 快照号)
        if 快["态"] != "活":
            raise 影卷异常("快照态不可打可写差分")
        放行, 错码, 钉 = 闸(c, 快照号, "差分")
        if not 放行:
            c.commit()
            return {
                "ok": False,
                "错码": 错码,
                "快照号": 快照号,
                "只钉号": 钉["只钉号"] if 钉 else "",
            }
        ts = 现在()
        层号 = 新号("层")
        上行 = c.execute(
            "SELECT 层号 FROM cow层叠 WHERE 快照号=? ORDER BY 序 DESC LIMIT 1",
            (快照号,),
        ).fetchone()
        序 = c.execute("SELECT COALESCE(MAX(序),0)+1 FROM cow层叠").fetchone()[0]
        c.execute(
            "INSERT INTO cow层叠(层号,快照号,父层,序,摘要,落时) VALUES(?,?,?,?,?,?)",
            (层号, 快照号, 上行["层号"] if 上行 else "", 序, f"可写差分:{快照号[-6:]}:{ts[-8:]}", ts),
        )
        c.commit()
        return {"ok": True, "错码": "", "快照号": 快照号, "层号": 层号}
    except Exception:
        c.rollback()
        raise


def 拉起修齐(c) -> list:
    """拉起修齐：半截钉/失卷钉/失快照钉连同只读态一起清，回未声明态。"""
    坏 = set()
    for r in c.execute("SELECT * FROM 只读钉证").fetchall():
        卷 = None
        if r["只读卷号"]:
            卷 = c.execute(
                "SELECT * FROM 卷册 WHERE 卷号=? AND 态='只读' AND 父快照=?",
                (r["只读卷号"], r["快照号"]),
            ).fetchone()
        快 = c.execute(
            "SELECT 1 FROM 快照簿 WHERE 快照号=?", (r["快照号"],)
        ).fetchone()
        if (
            not str(r["只钉号"]).startswith(钉前缀)
            or not r["只读卷号"]
            or not r["钉时"]
            or not 卷
            or not 快
        ):
            坏.add(r["快照号"])
    for r in c.execute("SELECT * FROM 卷册 WHERE 态='只读'").fetchall():
        钉 = c.execute(
            "SELECT 1 FROM 只读钉证 WHERE 快照号=? AND 只读卷号=?",
            (r["父快照"], r["卷号"]),
        ).fetchone()
        if not 钉:
            坏.add(r["父快照"])
    for s in 坏:
        c.execute("DELETE FROM 只读钉证 WHERE 快照号=?", (s,))
        c.execute("DELETE FROM 卷册 WHERE 父快照=? AND 态='只读'", (s,))
    c.commit()
    return sorted(坏)


def 只读栏(c) -> list:
    """样张按快照号倒序回翻；只读徽与升代按钮在页上分列。"""
    rows = []
    for 快 in c.execute(
        "SELECT * FROM 快照簿 WHERE 态!='作废' ORDER BY 快照号 DESC"
    ).fetchall():
        钉 = 钉有效(c, 快["快照号"])
        rows.append(
            {
                "快照号": 快["快照号"],
                "源卷": 快["源卷"],
                "层代": 快["层代"],
                "态": 快["态"],
                "只读徽": "亮" if 钉 else "灭",
                "只钉号": 钉["只钉号"] if 钉 else "",
                "只读卷号": 钉["只读卷号"] if 钉 else "",
                "钉时": 钉["钉时"] if 钉 else "",
            }
        )
    return rows


def 核证(c, 快照号: str) -> dict:
    """核证：快照号、只读钉有无、升代结果、核对点同屏；卷册只读态/快照簿/COW层叠/影卷核同动。"""
    快 = _快照行(c, 快照号)
    钉 = 钉有效(c, 快照号)
    残卷 = _取只读卷(c, 快照号)
    放行, 错码, _ = 闸(c, 快照号, "升代")
    层数 = c.execute(
        "SELECT COUNT(*) FROM cow层叠 WHERE 快照号=?", (快照号,)
    ).fetchone()[0]
    return {
        "快照号": 快照号,
        "只钉号": 钉["只钉号"] if 钉 else "",
        "只读钉有无": "有" if 钉 else "无",
        "升代结果": "放行" if 放行 else f"拒:{错码}",
        "错码": "" if 放行 else 错码,
        "只读卷号": 钉["只读卷号"] if 钉 else "",
        "钉时": 钉["钉时"] if 钉 else "",
        "核对点": {
            "钉证齐": "是" if 钉 else "否",
            "卷册只读态": "只读" if (钉 and 残卷) else ("半桩" if 残卷 else "未声明"),
            "快照簿态": 快["态"],
            "COW层叠层数": 层数,
            "影卷核": 影卷栈.影卷核(c)["核对位"],
        },
    }
