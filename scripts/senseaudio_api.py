#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
senseaudio_api.py — SenseAudio 开放平台 API 封装 (声纹挚友)

封装两个核心调用，全部对照官方文档 docs.senseaudio.cn 实现：
  1) chat_turn()  -> POST /v1/chat/completions   (模型 senseaudio-s2)
       用 response_format={"type":"json_object"} 让模型一次性输出：
         reply      : 要说出口的回复文本
         sentiment  : 本轮用户情感信号(warm/neutral/cold/negative)，用于好感度
         memory     : 若本轮出现值得长期记住的事，给一句摘要，否则为空
  2) synthesize() -> POST /v1/t2a_v2             (模型 senseaudio-tts-1.5-260319)
       传入 voice_id + speed/pitch/vol，把回复文本合成为 mp3。

==================== 重要：API KEY ====================
本 Skill 依赖环境变量 SENSEAUDIO_API_KEY。
请在 AudioClaw 中配置该环境变量（值为你在 senseaudio.cn 申请的 API Key）。
未配置时，脚本会进入【离线演示模式】，用规则模拟返回，便于无网络时走通流程。
=====================================================
"""

import json
import os
import sys

API_KEY = os.environ.get("SENSEAUDIO_API_KEY", "").strip()
BASE = "https://api.senseaudio.cn"
CHAT_MODEL = "senseaudio-s2"
TTS_MODEL = "senseaudio-tts-1.5-260319"

OFFLINE = not API_KEY  # 没有 key 时走离线演示模式

try:
    import requests
except ImportError:
    requests = None


def _headers():
    return {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }


# ---------------------------------------------------------------------------
# 1) 对话：S2 模型，强制 JSON 输出
# ---------------------------------------------------------------------------
def chat_turn(system_prompt: str, history: list, user_text: str) -> dict:
    """
    返回 {"reply": str, "sentiment": str, "memory": str}
    history 为 [{"role","content"}...] 最近若干轮。
    """
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_text})

    if OFFLINE or requests is None:
        return _offline_chat(user_text)

    payload = {
        "model": CHAT_MODEL,
        "messages": messages,
        "temperature": 0.8,
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    resp = requests.post(f"{BASE}/v1/chat/completions",
                         headers=_headers(), data=json.dumps(payload), timeout=30)
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        # 模型偶尔会带杂质，兜底
        data = {"reply": content, "sentiment": "neutral", "memory": ""}
    data.setdefault("reply", "")
    data.setdefault("sentiment", "neutral")
    data.setdefault("memory", "")
    return data


def _offline_chat(user_text: str) -> dict:
    """无 API KEY 时的本地模拟，仅用于把流程走通 / 离线录屏。"""
    warm_kw = ["谢谢", "喜欢", "开心", "想你", "陪", "辛苦", "累"]
    neg_kw = ["烦", "讨厌", "生气", "无聊", "别"]
    s = "neutral"
    if any(k in user_text for k in warm_kw):
        s = "warm"
    elif any(k in user_text for k in neg_kw):
        s = "negative"
    reply = f"我听到你说『{user_text}』啦，我在的，慢慢跟我说。"
    mem = ""
    if "比赛" in user_text or "工作" in user_text:
        mem = "用户提到最近在忙比赛/工作的事"
    return {"reply": reply, "sentiment": s, "memory": mem}


# ---------------------------------------------------------------------------
# 2) 合成：TTS-1.5，按关系阶段的语音参数
# ---------------------------------------------------------------------------
def synthesize(text: str, voice_id: str, voice_setting: dict,
               out_path: str) -> str:
    """
    把 text 合成为 mp3 写到 out_path。voice_setting 含 speed/pitch/vol。
    返回写入的文件路径。离线模式下生成一个占位说明文件。
    """
    if OFFLINE or requests is None:
        with open(out_path + ".offline.txt", "w", encoding="utf-8") as f:
            f.write(f"[离线模拟 TTS]\nvoice_id={voice_id}\n"
                    f"setting={voice_setting}\ntext={text}\n")
        return out_path + ".offline.txt"

    payload = {
        "model": TTS_MODEL,
        "text": text,
        "stream": False,
        "voice_setting": {
            "voice_id": voice_id,
            "speed": voice_setting.get("speed", 1.0),
            "vol": voice_setting.get("vol", 1.0),
            "pitch": voice_setting.get("pitch", 0),
        },
        "audio_setting": {
            "format": "mp3", "sample_rate": 32000,
            "bitrate": 128000, "channel": 2,
        },
        "output_format": "hex",
    }
    resp = requests.post(f"{BASE}/v1/t2a_v2",
                         headers=_headers(), data=json.dumps(payload), timeout=60)
    resp.raise_for_status()
    audio_hex = resp.json()["data"]["audio"]
    with open(out_path, "wb") as f:
        f.write(bytes.fromhex(audio_hex))
    return out_path


# ---------------------------------------------------------------------------
# 3) 音乐生成：纪念曲 / 心情 BGM（异步：create -> 轮询 pending）
# ---------------------------------------------------------------------------
MUSIC_MODEL = "senseaudio-music-1.0-260319"


def generate_music(prompt: str, style: str, instrumental: bool = True,
                   title: str = "纪念曲", poll_timeout: int = 90) -> dict:
    """
    用提示词生成一首曲子（custom_mode=true 走提示词）。
    返回 {"status","audio_url","title","duration"}；离线模式返回模拟结果。
    """
    if OFFLINE or requests is None:
        return {"status": "OFFLINE", "audio_url": "(离线模拟，未真实生成)",
                "title": title, "duration": 0, "prompt": prompt, "style": style}

    import time
    payload = {
        "model": MUSIC_MODEL,
        "custom_mode": True,          # 用提示词而非结构化歌词
        "instrumental": instrumental,
        "lyrics": prompt,             # custom_mode 下此字段为提示词
        "style": style,
        "title": title,
    }
    r = requests.post(f"{BASE}/v1/music/song/create",
                      headers=_headers(), data=json.dumps(payload), timeout=30)
    r.raise_for_status()
    task_id = r.json().get("task_id")
    if not task_id:
        return {"status": "FAILED", "audio_url": "", "title": title, "duration": 0}

    # 轮询
    deadline = time.time() + poll_timeout
    while time.time() < deadline:
        time.sleep(5)
        q = requests.get(f"{BASE}/v1/music/song/pending/{task_id}",
                         headers=_headers(), timeout=30)
        q.raise_for_status()
        body = q.json()
        status = body.get("status")
        if status == "SUCCESS":
            data = body.get("response", {}).get("data", [])
            if data:
                first = data[0]
                return {"status": "SUCCESS",
                        "audio_url": first.get("audio_url", ""),
                        "title": first.get("title", title),
                        "duration": first.get("duration", 0)}
            return {"status": "SUCCESS", "audio_url": "", "title": title, "duration": 0}
        if status == "FAILED":
            return {"status": "FAILED", "audio_url": "", "title": title, "duration": 0}
    return {"status": "TIMEOUT", "audio_url": "", "title": title, "duration": 0}


if __name__ == "__main__":
    print("OFFLINE mode:", OFFLINE)
    d = chat_turn("你是一个温柔的陪伴助手。", [], "今天比赛准备得好累啊")
    print("chat_turn ->", d)
    print("music ->", generate_music("一首温暖的纪念曲", "warm piano"))
