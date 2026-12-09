#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长对话：孩子（童声系统音色）+ 爸爸（克隆音色）交替，逐句合成后拼成一个完整音频。

用法：
    python gen_dialogue.py                      # 男童版
    python gen_dialogue.py --kid lovely_girl --tag girl   # 女童版
"""

import os
import shutil
import subprocess
import sys

import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(os.path.dirname(ROOT), ".env")
BASE = os.environ.get("MINIMAX_BASE_URL", "https://api.minimaxi.com")
GAP = 0.45  # 句间停顿（秒）

DAD_VOICE = "baba_voice_v1"
DAD_SPEED = 0.95
KID_SPEED = 1.0
MODEL = "speech-2.8-hd"

# (角色, 台词)
DIALOGUE = [
    ("kid", "爸爸，你在吗？"),
    ("dad", "在呢，宝贝。爸爸一直在。"),
    ("kid", "我今天在幼儿园得了一朵小红花。"),
    ("dad", "真的吗？太厉害了。跟爸爸讲讲，是怎么得的？"),
    ("kid", "老师说我画画画得特别好看。"),
    ("dad", "画的什么呀？"),
    ("kid", "画的是我们一家人。里面有你。"),
    ("dad", "里面有爸爸呀。爸爸听了特别开心。"),
    ("kid", "妈妈说你在加班，今天不能回来。"),
    ("dad", "嗯，爸爸今天要晚一点。回来的时候，你可能已经睡着了。"),
    ("kid", "哦……那你累不累？"),
    ("dad", "有点累。不过跟你说了说话，就不累了。"),
    ("kid", "我今天想你的时候，就拍了一下这个小盒子。"),
    ("dad", "对。你想爸爸的时候，就拍一下它，爸爸就会在。"),
    ("kid", "那你也要记得想我。"),
    ("dad", "好，爸爸答应你。每天都想。"),
    ("kid", "我要去睡觉啦。晚安，爸爸。"),
    ("dad", "晚安，宝贝。做个好梦。爸爸明天再跟你说。"),
]


def load_env():
    if not os.path.exists(ENV_PATH):
        return
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def find_ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    guess = os.path.expandvars(r"%LOCALAPPDATA%\Programs\ffmpeg\bin\ffmpeg.exe")
    return guess if os.path.exists(guess) else None


def synthesize(text, voice_id, speed, key):
    import binascii
    resp = requests.post(
        f"{BASE}/v1/t2a_v2",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": MODEL,
            "text": text,
            "stream": False,
            "output_format": "hex",
            "voice_setting": {"voice_id": voice_id, "speed": speed, "vol": 1, "pitch": 0},
            "audio_setting": {"sample_rate": 32000, "bitrate": 128000, "format": "mp3", "channel": 1},
        },
        timeout=90,
    )
    data = resp.json()
    base = data.get("base_resp", {})
    if base.get("status_code") not in (0, None):
        raise RuntimeError(f"MiniMax {base.get('status_code')}: {base.get('status_msg')}")
    return binascii.unhexlify(data["data"]["audio"])


def find_ffprobe():
    found = shutil.which("ffprobe")
    if found:
        return found
    guess = os.path.expandvars(r"%LOCALAPPDATA%\Programs\ffmpeg\bin\ffprobe.exe")
    return guess if os.path.exists(guess) else None


def duration(path):
    probe = find_ffprobe()
    if not probe:
        return 0.0
    out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def main():
    load_env()
    args = sys.argv[1:]
    kid_voice, tag = "clever_boy", "boy"
    if args[:1] == ["--kid"]:
        kid_voice = args[1]
        args = args[2:]
    if args[:1] == ["--tag"]:
        tag = args[1]

    key = os.environ.get("MINIMAX_API_KEY", "")
    if not key:
        sys.exit("MINIMAX_API_KEY 没配（wozaine/.env）")

    out_dir = os.path.join(ROOT, "out", f"long_{tag}")
    os.makedirs(out_dir, exist_ok=True)

    print(f"爸爸：{DAD_VOICE}（语速 {DAD_SPEED}）    孩子：{kid_voice}（语速 {KID_SPEED}）\n")

    files, timeline, total = [], [], 0.0
    force = "--force" in sys.argv
    for i, (role, text) in enumerate(DIALOGUE, 1):
        voice = DAD_VOICE if role == "dad" else kid_voice
        speed = DAD_SPEED if role == "dad" else KID_SPEED
        path = os.path.join(out_dir, f"{i:02d}_{role}.mp3")
        # 已有的逐句音频直接复用，省额度；--force 才重新合成
        if force or not (os.path.exists(path) and os.path.getsize(path) > 0):
            with open(path, "wb") as f:
                f.write(synthesize(text, voice, speed, key))
        files.append(path)
        dur = duration(path)
        timeline.append((i, role, text, total, dur))
        total += dur + GAP
        who = "孩子" if role == "kid" else "爸爸"
        print(f"[{i:02d}] {who}（{total - dur - GAP:5.1f}s，{dur:.1f}s）：{text}")

    ffmpeg = find_ffmpeg()
    full = os.path.join(ROOT, "out", f"dialogue_{tag}.mp3")
    if not ffmpeg:
        print("\n没找到 ffmpeg，跳过拼接；逐句文件已在 " + out_dir)
        return

    inputs, filters = [], []
    for idx, path in enumerate(files):
        inputs += ["-i", path]
        filters.append(f"[{idx}:a]apad=pad_dur={GAP}[a{idx}]")
    chain = ";".join(filters) + ";" + "".join(f"[a{i}]" for i in range(len(files))) \
        + f"concat=n={len(files)}:v=0:a=1[out]"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", *inputs,
                    "-filter_complex", chain, "-map", "[out]",
                    "-ar", "32000", "-ac", "1", full], check=True)

    print(f"\n完整对话：{full}")
    print(f"总时长约 {duration(full):.1f} 秒")

    script = os.path.join(ROOT, "out", f"dialogue_{tag}.txt")
    with open(script, "w", encoding="utf-8") as f:
        f.write(f"爸爸音色：{DAD_VOICE}    孩子音色：{kid_voice}    模型：{MODEL}\n\n")
        for i, role, text, start, dur in timeline:
            who = "孩子" if role == "kid" else "爸爸"
            f.write(f"[{start:5.1f}s] {who}：{text}\n")
    print(f"文字稿：{script}")


if __name__ == "__main__":
    main()
