#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""探测账号在语音接口上的权限边界（不产生费用）。"""

import os
import sys

import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(os.path.dirname(ROOT), ".env")
BASE = os.environ.get("MINIMAX_BASE_URL", "https://api.minimaxi.com")


def load_env():
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def probe(name, method, path, headers, json_body=None):
    try:
        if method == "GET":
            r = requests.get(f"{BASE}{path}", headers=headers, timeout=60)
        else:
            r = requests.post(f"{BASE}{path}", headers=headers, json=json_body, timeout=60)
        data = r.json()
        base = data.get("base_resp", {})
        code = base.get("status_code")
        ok = r.status_code == 200 and code in (0, None)
        print(f"[{'OK ' if ok else 'FAIL'}] {name}: HTTP {r.status_code} "
              f"status_code={code} msg={base.get('status_msg')}")
        return data, ok
    except Exception as exc:
        print(f"[ERR ] {name}: {exc}")
        return None, False


def main():
    load_env()
    key = os.environ.get("MINIMAX_API_KEY", "")
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    data, ok = probe("查询可用音色 get_voice", "POST", "/v1/get_voice", headers,
                     {"voice_type": "all"})
    if ok and data:
        for kind in ("system", "voice_cloning", "voice_generation"):
            items = data.get(kind) or []
            print(f"       {kind}: {len(items)} 个")
            for it in items[:20]:
                vid = it.get("voice_id") if isinstance(it, dict) else it
                print(f"         - {vid}")


if __name__ == "__main__":
    main()
