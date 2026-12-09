#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MiniMax 声音复刻：上传录音 → 快速复刻 → 打印 voice_id。

用法：
    python clone_voice.py <音频路径> [voice_id]

密钥从 wozaine/.env 读 MINIMAX_API_KEY。
"""

import os
import sys

import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(os.path.dirname(ROOT), ".env")
BASE = os.environ.get("MINIMAX_BASE_URL", "https://api.minimaxi.com")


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


def check(resp, step):
    """统一错误处理，打印平台原文，方便判断是 key、认证还是参数问题"""
    try:
        data = resp.json()
    except Exception:
        raise RuntimeError(f"{step} 返回非 JSON（HTTP {resp.status_code}）：{resp.text[:300]}")
    base = data.get("base_resp", {})
    code = base.get("status_code")
    if resp.status_code != 200 or code not in (0, None):
        hint = ""
        if resp.status_code in (401, 403):
            hint = "\n  → key 无效或无此接口权限。Coding Plan（sk-cp-）订阅 key 主要给编码工具用，" \
                   "语音合成/复刻通常需要「按量付费 API Key」（在 API Keys 页面创建）。"
        elif code == 2038:
            hint = "\n  → 账号未完成实名认证，声音复刻必须先认证。"
        elif code == 1002:
            hint = "\n  → 账号余额不足。"
        raise RuntimeError(
            f"{step} 失败（HTTP {resp.status_code}，status_code={code}）：{base.get('status_msg')}{hint}"
        )
    return data


def upload(path, headers):
    with open(path, "rb") as f:
        resp = requests.post(
            f"{BASE}/v1/files/upload",
            headers=headers,
            data={"purpose": "voice_clone"},
            files={"file": (os.path.basename(path), f)},
            timeout=180,
        )
    data = check(resp, "上传录音")
    file_id = data["file"]["file_id"]
    print(f"上传成功  file_id={file_id}")
    return file_id


def clone(file_id, voice_id, headers):
    resp = requests.post(
        f"{BASE}/v1/voice_clone",
        headers=headers,
        json={
            "file_id": file_id,
            "voice_id": voice_id,
            "text": "在呢，宝贝。爸爸一直在。今天在幼儿园开心吗？",
            "model": "speech-2.8-hd",
        },
        timeout=300,
    )
    data = check(resp, "音色复刻")
    extra = data.get("extra_info", {})
    print(f"复刻成功  voice_id={voice_id}")
    if extra:
        print(f"  试听音频 {extra.get('audio_length', 0) / 1000:.1f}s，"
              f"{extra.get('audio_size', 0) // 1024} KB")
    demo = data.get("demo_audio")
    if demo:
        try:
            import binascii
            out = os.path.join(ROOT, "out", f"{voice_id}_demo.mp3")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as f:
                f.write(binascii.unhexlify(demo))
            print(f"  试听文件 {out}")
        except Exception:
            print("  试听音频解析失败（平台返回的 hex 串长度为奇数），不影响复刻结果。")
            print(f"  想试听就用：python gen_speech.py --voice {voice_id} \"在呢，宝贝。\"")
    return voice_id


def main():
    load_env()
    key = os.environ.get("MINIMAX_API_KEY", "")
    if not key:
        sys.exit("MINIMAX_API_KEY 没配（wozaine/.env）")
    if len(sys.argv) < 2:
        sys.exit("用法：python clone_voice.py <音频路径> [voice_id]")

    path = sys.argv[1]
    voice_id = sys.argv[2] if len(sys.argv) > 2 else "baba_voice_v1"
    if not os.path.exists(path):
        sys.exit(f"找不到文件：{path}")

    headers = {"Authorization": f"Bearer {key}"}
    print(f"接口站点：{BASE}")
    file_id = upload(path, headers)
    clone(file_id, voice_id, headers)
    print(f"\n把这个填进 wozaine/.env：\nMINIMAX_VOICE_ID={voice_id}\nMINIMAX_VOICE_IDS={voice_id}")


if __name__ == "__main__":
    main()
