#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 MiniMax 语音合成把一段「爸爸陪孩子」的对话稿合成成 mp3。

用法：
    python gen_speech.py                 # 合成内置对话稿，逐句输出到 out/
    python gen_speech.py "爸爸在呢"      # 只合成一句
    python gen_speech.py --voice xxx "文本"

密钥从 wozaine/.env 或环境变量里读：MINIMAX_API_KEY、MINIMAX_GROUP_ID、MINIMAX_API_URL
"""

import binascii
import os
import sys

import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(os.path.dirname(ROOT), ".env")
OUT_DIR = os.path.join(ROOT, "out")

# 默认音色：MiniMax Hub 里创建的那个（hub_ 前缀）
DEFAULT_VOICE = "hub_55f98a93-37e7-473c-916e-7dea7ad7b0c5"
DEFAULT_MODEL = "speech-2.8-hd"
DEFAULT_SPEED = 0.95  # 给孩子听，放慢一点

# (孩子说的话, 爸爸回的话)——只合成爸爸的部分，孩子的话只打印成稿子
DIALOGUE = [
    ("爸爸，你在吗？", "在呢，宝贝。爸爸一直在。"),
    ("我今天在幼儿园得了一朵小红花。", "真的吗？这么厉害。跟爸爸讲讲，是怎么得的？"),
    ("我帮老师收拾了积木。", "嗯，你做得特别好。爸爸听着呢。"),
    ("你今天什么时候回来呀？", "爸爸今天还要加班，可能回来得很晚。"),
    ("哦……那你累不累？", "有点累。不过跟你说了说话，就不累了。"),
    ("爸爸，你明天还跟我聊吗？", "聊呀。你想聊的时候，就拍一下这个小盒子，爸爸就在。"),
    ("好。那我去睡觉啦。", "去吧。晚安，宝贝。爸爸明天再跟你说。"),
]


def load_env():
    """把 wozaine/.env 里的键值读进 os.environ（不覆盖已有环境变量）"""
    if not os.path.exists(ENV_PATH):
        return
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def synthesize(text, voice_id, model=DEFAULT_MODEL, speed=DEFAULT_SPEED):
    api_key = os.environ.get("MINIMAX_API_KEY", "")
    if not api_key:
        raise RuntimeError("MINIMAX_API_KEY 没配。先在 wozaine/.env 里填上，或设环境变量。")
    api_url = os.environ.get("MINIMAX_API_URL", "https://api.minimaxi.com/v1/t2a_v2")
    group_id = os.environ.get("MINIMAX_GROUP_ID", "")
    params = {"GroupId": group_id} if group_id else {}
    resp = requests.post(
        api_url,
        params=params,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "text": text,
            "stream": False,
            "output_format": "hex",
            "voice_setting": {"voice_id": voice_id, "speed": speed, "vol": 1, "pitch": 0},
            "audio_setting": {"sample_rate": 32000, "bitrate": 128000, "format": "mp3", "channel": 1},
        },
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    base = data.get("base_resp", {})
    if base.get("status_code") not in (0, None):
        msg = f"MiniMax 报错 {base.get('status_code')}: {base.get('status_msg')}"
        if base.get("status_code") in (2054, 2013) or "voice" in str(base.get("status_msg", "")).lower():
            msg += "\n  → 音色不存在或不可用。hub_ 开头的音色是 MiniMax Hub 平台内创建的，" \
                   "多半不能拿到开放平台 API 上用，需要在 Hub 里生成，或在开放平台重新复刻一个。"
        raise RuntimeError(msg)
    return binascii.unhexlify(data["data"]["audio"])


def main():
    load_env()
    args = sys.argv[1:]
    voice = os.environ.get("MINIMAX_VOICE_ID") or DEFAULT_VOICE
    if args[:1] == ["--voice"]:
        voice = args[1]
        args = args[2:]

    os.makedirs(OUT_DIR, exist_ok=True)

    if args:
        text = " ".join(args)
        path = os.path.join(OUT_DIR, "single.mp3")
        with open(path, "wb") as f:
            f.write(synthesize(text, voice))
        print(f"OK  {path}  ← {text}")
        return

    print(f"音色: {voice}    模型: {DEFAULT_MODEL}    语速: {DEFAULT_SPEED}\n")
    for i, (kid, dad) in enumerate(DIALOGUE, 1):
        path = os.path.join(OUT_DIR, f"{i:02d}.mp3")
        try:
            audio = synthesize(dad, voice)
        except RuntimeError as exc:
            print(f"[{i:02d}] 失败：{exc}")
            sys.exit(1)
        with open(path, "wb") as f:
            f.write(audio)
        print(f"孩子：{kid}")
        print(f"爸爸：{dad}")
        print(f"      → {path}  ({len(audio) // 1024} KB)\n")


if __name__ == "__main__":
    main()
