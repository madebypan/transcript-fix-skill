#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 SRT 在「字幕邊界」切成多份（純 SRT 格式），供平行修稿。
此腳本只負責切分，不修改任何文字。

用法:
    python3 split.py <src.srt> <out_dir> [--per 150]

輸出:
    <out_dir>/chunk_01.srt ... chunk_NN.srt   保留絕對 index 與時間碼
    <out_dir>/manifest.json                    每份的範圍與條數
"""
import os, re, json, argparse

def parse_srt(text):
    """回傳 [{idx, time, text}]；text 原樣保留（可多行）。"""
    blocks = []
    for rb in re.split(r"\n\s*\n", text.lstrip("﻿").strip()):
        lines = rb.split("\n")
        if len(lines) < 2:
            continue
        blocks.append({"idx": lines[0].strip(),
                       "time": lines[1].strip(),
                       "text": "\n".join(lines[2:])})
    return blocks

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out_dir")
    ap.add_argument("--per", type=int, default=150, help="每份目標字幕條數（預設 150）")
    ap.add_argument("--max-chunks", type=int, default=14, help="份數上限（避免派太多 agent）")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    with open(args.src, encoding="utf-8") as f:
        blocks = parse_srt(f.read())
    total = len(blocks)
    if total == 0:
        raise SystemExit("錯誤：未解析到任何字幕，請確認是有效的 SRT。")

    # 結構檢查：index 必須連續遞增、時間碼須含 -->
    for i, b in enumerate(blocks, 1):
        if b["idx"] != str(i):
            print(f"⚠️ 警告：index 非連續（第 {i} 塊 idx={b['idx']}），仍依實際 index 切分。")
        if "-->" not in b["time"]:
            raise SystemExit(f"錯誤：第 {i} 塊時間碼異常：{b['time']!r}")

    # 依 per 計算份數，但不超過 max-chunks（超過則放大每份）
    per = args.per
    n = -(-total // per)
    if n > args.max_chunks:
        n = args.max_chunks
        per = -(-total // n)

    manifest = []
    for c in range(n):
        s, e = c * per, min((c + 1) * per, total)
        if s >= total:
            break
        part = blocks[s:e]
        fn = os.path.join(args.out_dir, f"chunk_{c+1:02d}.srt")
        with open(fn, "w", encoding="utf-8") as f:
            f.write("\n\n".join(f"{b['idx']}\n{b['time']}\n{b['text']}" for b in part) + "\n")
        manifest.append({"chunk": c + 1, "file": os.path.abspath(fn),
                         "first_idx": part[0]["idx"], "last_idx": part[-1]["idx"],
                         "count": len(part)})

    with open(os.path.join(args.out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"總字幕數: {total}")
    print(f"切成 {len(manifest)} 份（每份約 {per} 條）：")
    for m in manifest:
        print(f"  chunk_{m['chunk']:02d}: 字幕 {m['first_idx']}–{m['last_idx']}（{m['count']} 條）")

if __name__ == "__main__":
    main()
