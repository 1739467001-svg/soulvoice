#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
relationship.py — 关系阶段引擎 (SenseAudio-声纹挚友 / SoulVoice)

这是整个 Skill 最核心、也是区别于普通陪伴类作品的模块。
它把"好感度分数(affinity)"映射成一条【语音渐变曲线】：
随着用户和 AI 相处越久、互动越多，TTS 合成出来的声音会从
"礼貌疏远"逐步变成"亲密放松"——靠的不是换音色，而是
情绪(emotion) + 语速(speed) + 音调(pitch) + 用词风格 的组合变化。

设计依据（均来自 SenseAudio 官方文档 docs.senseaudio.cn）：
  - TTS-1.5 支持 10+ 情感：开心/悲伤/生气/撒娇 等（模型级能力）
  - speed 语速范围 [0.5, 2.0]，0.8≈抒情，1.5≈快速
  - pitch 音调范围 [-12, 12]，可用于情绪微调
所有阶段产出的参数都严格落在官方允许区间内，保证可跑。
"""

from dataclasses import dataclass, asdict
from typing import List


# ---------------------------------------------------------------------------
# 关系阶段定义
# ---------------------------------------------------------------------------
@dataclass
class Stage:
    key: str            # 阶段标识
    name: str           # 阶段中文名（展示用）
    min_affinity: int   # 进入该阶段所需的最低好感度
    emotion: str        # 传给 LLM 的情绪基调 / 也作为 TTS 文本风格提示
    speed: float        # TTS 语速 [0.5, 2.0]
    pitch: int          # TTS 音调 [-12, 12]
    vol: float          # TTS 音量 [0.01, 10.0]
    style_hint: str     # 给 LLM 的"说话风格"提示，控制用词与语气


# 五个阶段：声音随关系递进，从克制到亲昵
# speed 越往后越慢（放慢=亲昵、从容），pitch 略升（更明亮、放松）
STAGES: List[Stage] = [
    Stage(
        key="stranger", name="初识", min_affinity=0,
        emotion="neutral", speed=1.05, pitch=0, vol=1.0,
        style_hint="礼貌、得体、略带距离感。用『您』，句子完整，不主动开玩笑，不用语气词。",
    ),
    Stage(
        key="acquaintance", name="渐熟", min_affinity=12,
        emotion="neutral", speed=1.0, pitch=1, vol=1.0,
        style_hint="自然、友好。改用『你』，偶尔关心对方近况，语气放松一点。",
    ),
    Stage(
        key="friend", name="朋友", min_affinity=28,
        emotion="happy", speed=0.95, pitch=2, vol=1.05,
        style_hint="热情、有温度。会主动接话、轻松调侃，使用『呀』『啦』等语气词。",
    ),
    Stage(
        key="close", name="亲近", min_affinity=48,
        emotion="happy", speed=0.9, pitch=2, vol=1.05,
        style_hint="亲密、放松，像老朋友。会回忆你们之间的事，语速放缓，带点撒娇的暖意。",
    ),
    Stage(
        key="soulmate", name="挚友", min_affinity=72,
        emotion="tender", speed=0.85, pitch=3, vol=1.05,
        style_hint="温柔、依恋、毫无距离。主动提起共同记忆，语气绵软亲昵，像最懂你的人。",
    ),
]


def get_stage(affinity: int) -> Stage:
    """根据好感度返回当前所处阶段（取满足条件的最高阶段）。"""
    current = STAGES[0]
    for s in STAGES:
        if affinity >= s.min_affinity:
            current = s
    return current


def next_stage(affinity: int):
    """返回下一阶段以及还差多少好感度，用于演示时展示『成长进度』。"""
    cur = get_stage(affinity)
    idx = STAGES.index(cur)
    if idx + 1 < len(STAGES):
        nxt = STAGES[idx + 1]
        return nxt, max(0, nxt.min_affinity - affinity)
    return None, 0


def voice_params(affinity: int) -> dict:
    """
    输出可直接塞进 TTS voice_setting 的参数 + 给 LLM 的风格提示。
    这是引擎对外的主接口。
    """
    s = get_stage(affinity)
    return {
        "stage_key": s.key,
        "stage_name": s.name,
        "emotion": s.emotion,
        "style_hint": s.style_hint,
        "voice_setting": {
            "speed": s.speed,
            "pitch": s.pitch,
            "vol": s.vol,
        },
    }


# ---------------------------------------------------------------------------
# 好感度变化规则
# ---------------------------------------------------------------------------
# 每轮对话由 LLM 给出一个情感信号(sentiment)，据此微调好感度。
# 也允许"久未联系"造成轻微回落，让关系更真实。
SENTIMENT_DELTA = {
    "warm": 4,        # 用户表达善意 / 分享心事 / 互动愉快
    "neutral": 2,     # 普通对话，自然增长
    "cold": -1,       # 用户冷淡 / 敷衍
    "negative": -3,   # 用户表达不满 / 争执
}


def apply_delta(affinity: int, sentiment: str) -> int:
    delta = SENTIMENT_DELTA.get(sentiment, 2)
    return max(0, affinity + delta)


if __name__ == "__main__":
    # 自测：打印整条成长曲线，方便录演示视频时讲解
    print("好感度 -> 阶段 / 情绪 / 语速 / 音调")
    for a in (0, 25, 55, 85, 120, 200):
        p = voice_params(a)
        vs = p["voice_setting"]
        print(f"  {a:>3}  ->  {p['stage_name']}({p['stage_key']})  "
              f"emotion={p['emotion']}  speed={vs['speed']}  pitch={vs['pitch']}")
