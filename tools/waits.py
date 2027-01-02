#!/usr/bin/env python3
"""「待ち」の台帳。何を、なぜ、いつまで待ち、過ぎたらどうするかを書き、溜まった物を見つける。

進行役が条件を付けて止めた物や、進行役への頼まれ物は、書いておかないと忘れて滞る
（playbooks/orchestration.md 8.2、学びの台帳 L-023）。

  python3 tools/waits.py add --what 版Bを入れる --by 利用者 --why "版Bから数え方が変わる" \\
      --holds 版B --due 17:00 --then "前の数を控えて進める"
  python3 tools/waits.py list          # 期限を過ぎた物が先。1つでもあれば終了コード 1
  python3 tools/waits.py renew w3 --why "いま進めると何が困るか" --due +2h   # 延ばすときは訳を書き直す
  python3 tools/waits.py done w3 --result 確定された

書き足すだけの JSONL（既定は .local/records/waits.jsonl。git に載らない）。認証情報は書かない。
"""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / ".local" / "records" / "waits.jsonl"
FMT = "%Y-%m-%d %H:%M"
MANY_RENEWALS = 3  # これだけ延ばしたら、待ちそのものを疑う


def parse_due(text: str, now: dt.datetime) -> dt.datetime:
    """「17:00」（過ぎていれば明日）、「+30m」「+2h」、「2027-01-06 10:00」を読む。"""
    t = text.strip()
    if t.startswith("+") and t[-1:] in ("m", "h") and t[1:-1].isdigit():
        n = int(t[1:-1])
        return now + (dt.timedelta(minutes=n) if t[-1] == "m" else dt.timedelta(hours=n))
    try:
        return dt.datetime.strptime(t, FMT)
    except ValueError:
        pass
    try:
        clock = dt.datetime.strptime(t, "%H:%M")
    except ValueError:
        raise SystemExit(f"期限を読めません：{text}（例 17:00、+30m、2027-01-06 10:00）")
    due = now.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)
    return due if due > now else due + dt.timedelta(days=1)


def load(path: Path) -> dict[str, dict]:
    """待ちの今の姿。壊れた行は、行番号を出して止まる（黙って落とすと待ちを見落とす）。"""
    waits: dict[str, dict] = {}
    if not path.exists():
        return waits
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
            if ev["event"] == "add":
                waits[ev["id"]] = ev
            elif ev["event"] == "renew":
                w = waits[ev["id"]]
                w["old_whys"] = [*w.get("old_whys", []), w["why"]]
                w.update({k: ev[k] for k in ("why", "due", "then", "holds") if k in ev})
            elif ev["event"] == "done":
                waits[ev["id"]]["closed"] = ev
            else:
                raise ValueError(ev["event"])  # 知らない種類を「閉じた」と読まない
        except (ValueError, KeyError, TypeError):
            raise SystemExit(f"{path} の {i} 行目を読めません")
    return waits


def append(path: Path, make) -> dict:
    """鍵を取ってから番号を決めて1行足す（同時に足しても番号が重ならない）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        ev = make(load(path))
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    return ev


def open_wait(waits: dict[str, dict], wid: str) -> dict:
    if wid not in waits:
        raise SystemExit(f"{wid} はありません")
    if "closed" in waits[wid]:
        raise SystemExit(f"{wid} はもう閉じています")
    return waits[wid]


def span(delta: dt.timedelta) -> str:
    m = int(abs(delta).total_seconds() // 60)
    return f"{m}分" if m < 60 else f"{m // 60}時間{m % 60:02d}分"


def main(argv: list[str] | None = None, now: dt.datetime | None = None) -> int:
    now = now or dt.datetime.now()
    p = argparse.ArgumentParser(description="待ちの台帳")
    p.add_argument("--file", type=Path, default=DEFAULT)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="待ちを1つ書く")
    a.add_argument("--what", required=True, help="何を待つか")
    a.add_argument("--by", required=True, help="だれが動けば解けるか（自分なら 進行役）")
    a.add_argument("--why", required=True, help="待たずに進めると、具体的に何が困るか")
    a.add_argument("--holds", required=True, action="append", help="止まる物（1つずつ。繰り返す）")
    a.add_argument("--due", required=True, help="見直す時刻（17:00、+30m、日付と時刻）")
    a.add_argument("--then", required=True, help="期限が来たらどうするか")
    r = sub.add_parser("renew", help="期限を延ばす（訳を書き直す）")
    r.add_argument("id")
    r.add_argument("--why", required=True, help="いまの状態で、待たずに進めると具体的に何が困るか")
    r.add_argument("--due", required=True, help="次に見直す時刻")
    r.add_argument("--then", help="期限が来たらどうするか（変わるときだけ）")
    r.add_argument("--holds", action="append", help="まだ止める物（減らすときだけ。残す物を全部書く）")
    d = sub.add_parser("done", help="待ちを閉じる")
    d.add_argument("id")
    d.add_argument("--result", required=True)
    sub.add_parser("list", help="開いている待ち（期限を過ぎた物が先）")
    o = p.parse_args(argv)

    if o.cmd == "add":
        for name in ("what", "by", "why", "then"):
            if not getattr(o, name).strip():
                raise SystemExit(f"--{name} が空です")
        due = parse_due(o.due, now)
        if due <= now:
            raise SystemExit("期限が過ぎています。先の時刻を書いてください")
        ev = append(o.file, lambda w: {
            "event": "add", "id": f"w{len(w) + 1}", "at": now.strftime(FMT), "what": o.what, "by": o.by,
            "why": o.why, "holds": o.holds, "due": due.strftime(FMT), "then": o.then})
        print(f"{ev['id']} を書きました（{ev['due']} に見直す）")
        return 0

    if o.cmd == "renew":
        due = parse_due(o.due, now)
        if due <= now:
            raise SystemExit("期限が過ぎています。先の時刻を書いてください")

        def extend(waits: dict[str, dict]) -> dict:
            w = open_wait(waits, o.id)
            if not o.why.strip() or o.why.strip() in {x.strip() for x in (w["why"], *w.get("old_whys", []))}:
                raise SystemExit("前と同じ訳では延ばせません。いまの状態を見て書き直すか、待ちをやめてください")
            ev = {"event": "renew", "id": o.id, "at": now.strftime(FMT), "why": o.why, "due": due.strftime(FMT)}
            return ev | {k: v for k, v in (("then", o.then), ("holds", o.holds)) if v}
        append(o.file, extend)
        print(f"{o.id} を延ばしました（{due.strftime(FMT)} に見直す）")
        return 0

    if o.cmd == "done":
        def close(waits: dict[str, dict]) -> dict:
            open_wait(waits, o.id)
            return {"event": "done", "id": o.id, "at": now.strftime(FMT), "result": o.result}
        append(o.file, close)
        print(f"{o.id} を閉じました")
        return 0

    rows = [w for w in load(o.file).values() if "closed" not in w]
    rows.sort(key=lambda w: w["due"])
    late = 0
    for w in rows:
        left = dt.datetime.strptime(w["due"], FMT) - now
        over = left <= dt.timedelta(0)
        late += over
        age = span(now - dt.datetime.strptime(w["at"], FMT))
        mark = f"★期限切れ {span(left)}" if over else f"あと{span(left)}"
        print(f"{w['id']} {mark}｜{w['what']}（{w['by']} 待ち、{age}前から）")
        print(f"   止まる物：{'、'.join(w['holds'])}｜訳：{w['why']}")
        print(f"   期限が来たら：{w['then']}")
        if times := len(w.get("old_whys", [])):
            ask = "。待ちをやめて進められないか、止まる物を1つずつ見る" if times >= MANY_RENEWALS else ""
            print(f"   延ばした回数：{times}{ask}")
    print(f"開いている待ち {len(rows)}、期限切れ {late}")
    return 1 if late else 0


if __name__ == "__main__":
    sys.exit(main())
