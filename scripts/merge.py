#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合併已修正的 chunk 並做全套檢查。
安全策略：index 與時間碼一律取自「原始檔」，只採用 agent 的「修正文字」，
因此時間碼從根本不可能被更動。任何條數/對齊問題都會中止並回報。

用法:
    python3 merge.py <src.srt> <chunks_dir> <fixed_dir> <out.srt>

檢查項:
    1. 每份 fixed 存在、條數與原始一致、index 逐條對齊
    2. 合併後條數 == 原始、時間碼 100% 與原始一致
    3. 相鄰字幕文字重複掃描（agent 跨字幕搬移文字的常見瑕疵）
退出碼: 0 成功；1 有問題（未寫出，並列出待重派的 chunk）
"""
import os, re, sys, json, argparse

def parse_srt(text):
    blocks = []
    for rb in re.split(r"\n\s*\n", text.lstrip("﻿").strip()):
        lines = rb.split("\n")
        if len(lines) < 2:
            continue
        body = " ".join(l.strip() for l in lines[2:]).strip()  # 容錯：多行併一行
        blocks.append({"idx": lines[0].strip(), "time": lines[1].strip(), "text": body})
    return blocks

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("chunks_dir")
    ap.add_argument("fixed_dir")
    ap.add_argument("out")
    args = ap.parse_args()

    orig = parse_srt(open(args.src, encoding="utf-8").read())
    orig_by_idx = {b["idx"]: b for b in orig}
    manifest = json.load(open(os.path.join(args.chunks_dir, "manifest.json"), encoding="utf-8"))

    problems, fixed_text = [], {}
    for m in manifest:
        c = m["chunk"]
        ffile = os.path.join(args.fixed_dir, f"chunk_{c:02d}.srt")
        cfile = os.path.join(args.chunks_dir, f"chunk_{c:02d}.srt")
        if not os.path.exists(ffile):
            problems.append(f"chunk_{c:02d}: 修正檔不存在（待派）")
            continue
        oc = parse_srt(open(cfile, encoding="utf-8").read())
        fc = parse_srt(open(ffile, encoding="utf-8").read())
        if len(fc) != len(oc):
            problems.append(f"chunk_{c:02d}: 條數不符 原始 {len(oc)} vs 修正 {len(fc)}（待重派）")
            continue
        ok = True
        for o, fx in zip(oc, fc):
            if o["idx"] != fx["idx"]:
                problems.append(f"chunk_{c:02d}: index 不對齊 {o['idx']} vs {fx['idx']}（待重派）")
                ok = False
                break
        if not ok:
            continue
        for o, fx in zip(oc, fc):
            t = fx["text"].strip() or o["text"].strip()  # 空 → 退回原文
            if not fx["text"].strip():
                problems.append(f"chunk_{c:02d}: 字幕 {o['idx']} 修正後為空，已退回原文")
            fixed_text[o["idx"]] = t

    if any("待" in p for p in problems):
        print("=== 中止：以下 chunk 需重派或修正 ===")
        for p in problems:
            print("  -", p)
        print(f"\n已取得修正文字 {len(fixed_text)} / {len(orig)} 條")
        sys.exit(1)

    # 用原始 index + 原始 time + 修正 text 重組
    out_blocks = [f"{b['idx']}\n{b['time']}\n{fixed_text[b['idx']]}" for b in orig]
    result = "\n\n".join(out_blocks) + "\n"

    # 最終驗證：條數、時間碼
    final = parse_srt(result)
    assert len(final) == len(orig), "最終條數錯誤"
    for o, r in zip(orig, final):
        assert o["idx"] == r["idx"] and o["time"] == r["time"], f"時間碼/index 被更動：{o['idx']}"

    # 相鄰字幕重複掃描（長度 >= 6 且完全相同才示警，避免「好」「OK」誤報）
    dups = []
    for a, b in zip(final, final[1:]):
        if a["text"] == b["text"] and len(a["text"]) >= 6:
            dups.append((a["idx"], b["idx"], a["text"]))

    with open(args.out, "w", encoding="utf-8") as f:
        f.write(result)

    changed = sum(1 for o in orig if orig_by_idx[o["idx"]]["text"].strip() != fixed_text[o["idx"]])
    print("=== 合併完成 ===")
    print(f"輸出: {args.out}")
    print(f"總字幕數: {len(final)}（時間碼 100% 與原始一致）")
    print(f"文字有更動: {changed} / {len(final)} 條")
    if [p for p in problems if "退回原文" in p]:
        print("注意：有空字幕被退回原文：")
        for p in problems:
            if "退回原文" in p:
                print("  -", p)
    if dups:
        print(f"⚠️ 相鄰字幕文字重複 {len(dups)} 處（請對照原文人工確認，多為 agent 跨字幕搬移所致）：")
        for i1, i2, t in dups:
            print(f"  - {i1} 與 {i2}：{t}")
    else:
        print("相鄰字幕重複: 0")

if __name__ == "__main__":
    main()
