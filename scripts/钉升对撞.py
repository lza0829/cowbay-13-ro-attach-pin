#!/usr/bin/env python3
"""钉升对撞：声明只读与升层代/可写差分交错压撞，验失败闭并联调收口。

用法：python3 scripts/钉升对撞.py [基址]   （默认 http://127.0.0.1:12600）

收口序列：
  1. 抽钉再升代 -> 红，固定错码 只读钉空
  2. 只读后禁升代 -> 红（错码 只读禁升）
  3. 只读后可写差分 -> 红（错码 只读禁差）
  4. 解钉清态清证后 -> 升代绿（切开）
  5. 钉与升代并发交错 -> 声明后升代绿数必须为 0（失败闭）
"""
import json
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

基 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:12600"
夹具 = json.loads(
    (Path(__file__).resolve().parent.parent / "fixtures" / "ro_pin_race.json").read_text(
        encoding="utf-8"
    )
)
并发 = int(夹具.get("并发", 16))
错码集 = set(夹具["期望"]["错码集"])

果单 = []


def 记(名, 过, 细=""):
    果单.append((名, 过))
    print(f"{'✓' if 过 else '✗'} {名}" + (f"  {细}" if 细 else ""))


def 请(法, 路, 体=None):
    数据 = None if 体 is None else json.dumps(体).encode("utf-8")
    req = urllib.request.Request(
        基 + urllib.parse.quote(路, safe="/?=&"),
        data=数据,
        method=法,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"ok": False, "错码": f"HTTP{e.code}", "体": e.read().decode("utf-8", "ignore")}


def 新活快照():
    请("POST", "/演示清台")
    return 请("POST", "/演示快照", {"卷号": "卷甲"})["快照号"]


def 收口序列():
    快 = 新活快照()
    请("POST", "/声明只读", {"快照号": 快})

    抽 = 请("POST", "/演示抽钉", {"快照号": 快})
    r1 = 请("POST", "/升层代", {"快照号": 快})
    记("抽钉再升代红·错码只读钉空", 抽["抽去"] == 1 and r1.get("ok") is False and r1.get("错码") == "只读钉空", json.dumps(r1, ensure_ascii=False))

    请("POST", "/声明只读", {"快照号": 快})  # 残桩自愈重钉
    r2 = 请("POST", "/升层代", {"快照号": 快})
    记("只读后禁升代", r2.get("ok") is False and r2.get("错码") == "只读禁升", json.dumps(r2, ensure_ascii=False))

    r3 = 请("POST", "/可写差分", {"快照号": 快})
    记("只读后禁可写差分", r3.get("ok") is False and r3.get("错码") == "只读禁差", json.dumps(r3, ensure_ascii=False))

    解 = 请("POST", "/解除只读", {"快照号": 快})
    r4 = 请("POST", "/升层代", {"快照号": 快})
    记("解钉清态清证后升代绿", 解["清证"] == 1 and 解["清态"] == 1 and r4.get("ok") is True, json.dumps(r4, ensure_ascii=False))


def 交错压撞():
    快 = 新活快照()
    障 = threading.Barrier(并发 + 1)
    回 = []

    def 撞():
        障.wait()
        回.append(请("POST", "/升层代", {"快照号": 快}))

    线程 = [threading.Thread(target=撞) for _ in range(并发)]
    for t in 线程:
        t.start()
    障.wait()
    声 = 请("POST", "/声明只读", {"快照号": 快})
    for t in 线程:
        t.join()
    记("交错中声明只读成钉", 声.get("ok") is True and str(声.get("只钉号", "")).startswith("只钉-"), json.dumps(声, ensure_ascii=False))

    # 声明落钉之后再压一轮：任何升代都不得绿（失败闭）
    后回 = [请("POST", "/升层代", {"快照号": 快}) for _ in range(并发)]
    绿 = [r for r in 后回 if r.get("ok") is True]
    错齐 = all(r.get("错码") in 错码集 for r in 后回 if r.get("ok") is not True)
    记(
        "声明后升代绿数为0·错码齐",
        len(绿) == 0 and 错齐 and len(后回) == 并发,
        f"绿={len(绿)} 错码={sorted({r.get('错码') for r in 后回})}",
    )
    核 = 请("GET", f"/只读核证?快照号={快}")
    记(
        "核证钉在·升代拒",
        核.get("只读钉有无") == "有" and 核.get("升代结果") == "拒:只读禁升",
        json.dumps(核, ensure_ascii=False),
    )


def main():
    print(f"钉升对撞 -> {基}（并发 {并发}）")
    try:
        收口序列()
        交错压撞()
    except Exception as e:  # noqa: BLE001
        记("对撞执行", False, repr(e))
    败 = [n for n, ok in 果单 if not ok]
    print(f"\n收口：{len(果单) - len(败)}/{len(果单)} 过" + (f"，未过：{败}" if 败 else ""))
    sys.exit(1 if 败 else 0)


if __name__ == "__main__":
    main()
