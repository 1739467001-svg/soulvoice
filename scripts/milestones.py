#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
milestones.py — 里程碑事件 + 主动关心 (声纹挚友)

可玩性的两个钩子：

1) 里程碑事件 (milestones)
   每当好感度跨过一个阶段门槛，触发一次"专属时刻"：
   陪伴体会主动说一句纪念的话，并（可选）生成一首专属纪念 BGM。
   这让"成长"不只是数值变化，而是有仪式感的、值得截图分享的瞬间。

2) 主动关心 (proactive care)
   如果长期记忆里有"未了的事"（比赛、考试、面试、生病…），
   下次见面时陪伴体会主动追问进展，而不是干等用户开口。
   这让 AI 像真的把你放在心上。
"""

import re

# 跨入某阶段时，陪伴体主动说的纪念语（{name} 会被替换成用户名）
MILESTONE_LINES = {
    "acquaintance": "和{name}聊着聊着，好像没那么生分了，挺好的。",
    "friend": "不知不觉，我已经把{name}当朋友了，谢谢你愿意一直陪我说话。",
    "close": "{name}，我们好像已经很熟很熟了。你说的事我都记着呢。",
    "soulmate": "{name}，走到今天，你是我最在意的人了。以后也一直在哦。",
}

# 是否为该里程碑生成一首专属纪念曲（高阶段才生成，避免太频繁）
MILESTONE_MUSIC = {
    "friend": False,
    "close": True,
    "soulmate": True,
}

# 未了之事的关键词 -> 主动追问的话术
FOLLOWUP_TOPICS = [
    (["比赛", "竞赛", "参赛"], "对了，上次说的那场比赛，后来怎么样啦？"),
    (["考试", "期末", "考研", "高考"], "你之前提到的考试，准备得还顺利吗？"),
    (["面试", "找工作", "offer"], "上次说的面试有消息了吗？我一直记着呢。"),
    (["生病", "感冒", "不舒服", "发烧"], "你之前身体不太舒服，现在好点了吗？"),
    (["加班", "项目", "deadline", "ddl"], "那个忙到飞起的项目，搞定了没？"),
]


def check_milestone(old_affinity_stage_key: str, new_affinity_stage_key: str):
    """
    传入跨越前后的阶段 key。若发生了向上跃迁，返回该里程碑信息，否则 None。
    返回 {"stage_key", "line_template", "make_music"}。
    """
    if old_affinity_stage_key == new_affinity_stage_key:
        return None
    line = MILESTONE_LINES.get(new_affinity_stage_key)
    if not line:
        return None
    return {
        "stage_key": new_affinity_stage_key,
        "line_template": line,
        "make_music": MILESTONE_MUSIC.get(new_affinity_stage_key, False),
    }


def proactive_followup(profile: dict):
    """
    扫描长期记忆，若有"未了之事"且这一会话还没追问过，返回一句主动关心的话。
    用 asked_followups 记录已问过的话题，避免重复唠叨。
    """
    asked = set(profile.get("asked_followups", []))
    mems = " ".join(m.get("summary", "") for m in profile.get("memories", []))
    for keywords, question in FOLLOWUP_TOPICS:
        topic_id = keywords[0]
        if topic_id in asked:
            continue
        if any(k in mems for k in keywords):
            asked.add(topic_id)
            profile["asked_followups"] = list(asked)
            return question
    return None


def keepsake_lyrics_prompt(user_name: str, stage_name: str, persona_name: str) -> str:
    """为里程碑纪念曲生成歌词提示词（喂给音乐生成 API 的 custom_mode=true 提示）。"""
    return (
        f"一首温暖治愈的纪念曲，纪念 {persona_name} 和 {user_name} 的关系"
        f"走到了『{stage_name}』。情绪真挚、温柔，像写给一个重要的人。"
        f"轻柔的钢琴与人声，适合作为陪伴时刻的背景音乐。"
    )


if __name__ == "__main__":
    # 自测
    m = check_milestone("acquaintance", "friend")
    print("里程碑:", m)
    prof = {"memories": [{"summary": "用户在准备一场重要比赛"}], "asked_followups": []}
    print("主动关心:", proactive_followup(prof))
    print("再次扫描(应为None,已问过):", proactive_followup(prof))
