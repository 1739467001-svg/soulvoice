#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
memory.py — 长期记忆与好感度持久化 (SenseAudio-声纹挚友)

陪伴体的"灵魂"在于：它记得你。
本模块把好感度(affinity)、关系阶段、以及关键记忆条目存到本地 JSON，
让 AI 跨会话仍然认得你、记得你们聊过什么。

存储结构 (data/profile.json)：
{
  "user_name": "小杨",
  "affinity": 62,
  "voice_id": "female_0033_b",      # 用户预先在平台克隆好的专属音色
  "memories": [
     {"ts": "...", "summary": "用户最近在准备一场比赛，压力很大", "weight": 3},
     ...
  ],
  "history": [ {"role": "...", "content": "..."} ]   # 最近若干轮原文，喂回 LLM
}
"""

import json
import os
from datetime import datetime, timezone

PROFILE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "profile.json")
MAX_HISTORY = 12        # 喂回 LLM 的最近对话轮数
MAX_MEMORIES = 40       # 长期记忆条目上限，超出按权重淘汰


def _now():
    return datetime.now(timezone.utc).isoformat()


def load_profile() -> dict:
    if not os.path.exists(PROFILE_PATH):
        return {
            "user_name": None,
            "affinity": 0,
            "voice_id": None,
            "memories": [],
            "history": [],
        }
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_profile(profile: dict) -> None:
    os.makedirs(os.path.dirname(PROFILE_PATH), exist_ok=True)
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2)


def add_memory(profile: dict, summary: str, weight: int = 1) -> None:
    """记一条长期记忆。weight 越高越不容易被淘汰（如重要的人生事件）。"""
    if not summary:
        return
    profile.setdefault("memories", []).append(
        {"ts": _now(), "summary": summary.strip(), "weight": int(weight)}
    )
    # 超出上限时，优先淘汰权重低、时间早的
    mems = profile["memories"]
    if len(mems) > MAX_MEMORIES:
        mems.sort(key=lambda m: (m["weight"], m["ts"]))
        profile["memories"] = mems[-MAX_MEMORIES:]


def push_turn(profile: dict, role: str, content: str) -> None:
    """把一轮对话原文压入短期历史，超出窗口自动滚动。"""
    h = profile.setdefault("history", [])
    h.append({"role": role, "content": content})
    if len(h) > MAX_HISTORY:
        profile["history"] = h[-MAX_HISTORY:]


def memory_digest(profile: dict, limit: int = 8) -> str:
    """把长期记忆拼成一段文字，注入 LLM system prompt。按权重取最重要的几条。"""
    mems = sorted(
        profile.get("memories", []),
        key=lambda m: (m["weight"], m["ts"]),
        reverse=True,
    )[:limit]
    if not mems:
        return "（目前还没有关于这位用户的记忆，你们才刚认识。）"
    lines = [f"- {m['summary']}" for m in mems]
    return "你记得关于这位用户的事：\n" + "\n".join(lines)


if __name__ == "__main__":
    # 自测
    p = load_profile()
    p["user_name"] = "小杨"
    add_memory(p, "用户最近在准备一场重要比赛，想冲一等奖", weight=3)
    add_memory(p, "用户喜欢在深夜工作", weight=1)
    push_turn(p, "user", "今天好累啊")
    push_turn(p, "assistant", "辛苦啦，要不要歇会儿？")
    save_profile(p)
    print("profile saved. digest:\n", memory_digest(p))
