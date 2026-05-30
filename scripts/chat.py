#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chat.py — 声纹挚友主程序 (SenseAudio-声纹挚友 / SoulVoice)

一轮完整对话的编排（AudioClaw 触发本 Skill 时执行的核心逻辑）：

  用户说一句话
      ├─ 1. 读档：好感度 affinity、人设、长期记忆、最近历史
      ├─ 2. 关系引擎：affinity -> 阶段 + 语音参数(emotion/speed/pitch)
      │       并叠加【所选人设】在该阶段的专属说话风格
      ├─ 3. 主动关心：若记忆里有未了之事，先准备一句主动追问
      ├─ 4. 调 S2：人设+记忆+风格 -> reply / sentiment / memory
      ├─ 5. 更新好感度与记忆；检测是否跨阶段(里程碑)
      ├─ 6. TTS-1.5 合成语音（按当前阶段语音参数 + 人设音色）
      ├─ 7. 里程碑触发：主动说纪念语 + 高阶段生成专属纪念曲(音乐生成)
      └─ 8. 存档，返回结构化结果

命令：
  python3 scripts/chat.py "今天好累啊"           # 一轮对话
  python3 scripts/chat.py --persona boy           # 选择人设(sister/boy/senior)
  python3 scripts/chat.py --name 小杨             # 设置用户名
  python3 scripts/chat.py --voice female_0033_b   # 设置专属克隆音色
  python3 scripts/chat.py --status                # 关系状态
  python3 scripts/chat.py --card                  # 关系卡片(可截图分享)
  python3 scripts/chat.py --personas              # 列出可选人设
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import memory as mem
import relationship as rel
import personas as pset
import milestones as ms
import senseaudio_api as api

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "audio")

JSON_INSTRUCTION = (
    "请只输出一个 JSON 对象，包含三个字段：\n"
    '  "reply": 你这一轮要说出口的话（口语化、适合朗读，30字以内最佳）；\n'
    '  "sentiment": 用户这轮的情感信号，取值 warm/neutral/cold/negative 之一；\n'
    '  "memory": 若用户透露了值得长期记住的事，用一句话概括；没有就留空字符串。\n'
    "不要输出 JSON 以外的任何内容。"
)


def build_system_prompt(profile, stage, persona, followup):
    name = profile.get("user_name") or "这位用户"
    digest = mem.memory_digest(profile)
    style = pset.persona_style(persona.key, stage.key, stage.style_hint)
    extra = ""
    if followup:
        extra = (f"\n【主动关心】你记得用户有件事还没下文，请在这轮自然地主动问一句："
                 f"「{followup}」（用你自己的语气说，不要照搬）。")
    return (
        f"{persona.base_persona}\n\n"
        f"当前你和【{name}】的关系阶段是『{stage.name}』。\n"
        f"说话风格要求：{style}\n\n"
        f"{digest}{extra}\n\n"
        f"{JSON_INSTRUCTION}"
    )


def do_turn(user_text):
    profile = mem.load_profile()
    affinity = profile.get("affinity", 0)
    persona = pset.get_persona(profile.get("persona"))
    voice_id = profile.get("voice_id") or persona.voice_id

    vp = rel.voice_params(affinity)
    stage = rel.get_stage(affinity)
    stage_before_key = stage.key

    followup = ms.proactive_followup(profile)

    sys_prompt = build_system_prompt(profile, stage, persona, followup)
    result = api.chat_turn(sys_prompt, profile.get("history", []), user_text)
    reply = result["reply"]

    new_aff = rel.apply_delta(affinity, result.get("sentiment", "neutral"))
    profile["affinity"] = new_aff
    if result.get("memory"):
        weight = 3 if result["sentiment"] in ("warm", "negative") else 1
        mem.add_memory(profile, result["memory"], weight=weight)
    mem.push_turn(profile, "user", user_text)
    mem.push_turn(profile, "assistant", reply)

    stage_after = rel.get_stage(new_aff)
    milestone = ms.check_milestone(stage_before_key, stage_after.key)
    milestone_out = None
    if milestone:
        line = milestone["line_template"].format(
            name=profile.get("user_name") or "你")
        mem.push_turn(profile, "assistant", line)
        milestone_out = {"stage": stage_after.name, "line": line, "music": None}
        if milestone["make_music"]:
            prompt = ms.keepsake_lyrics_prompt(
                profile.get("user_name") or "你", stage_after.name, persona.name)
            music = api.generate_music(prompt, persona.bgm_style,
                                       instrumental=True,
                                       title="给" + (profile.get("user_name") or "你") + "的纪念曲")
            milestone_out["music"] = music

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, "reply.mp3")
    voice_set = dict(vp["voice_setting"])
    audio_file = api.synthesize(reply, voice_id, voice_set, out_path)

    mem.save_profile(profile)

    nxt, gap = rel.next_stage(new_aff)
    return {
        "persona": persona.name,
        "reply": reply,
        "audio": audio_file,
        "stage": stage.name,
        "emotion": vp["emotion"],
        "voice_setting": voice_set,
        "affinity": new_aff,
        "affinity_before": affinity,
        "next_stage": (nxt.name if nxt else "已达最高阶段"),
        "to_next": gap,
        "milestone": milestone_out,
        "followup_used": followup,
    }


def show_status():
    profile = mem.load_profile()
    aff = profile.get("affinity", 0)
    stage = rel.get_stage(aff)
    persona = pset.get_persona(profile.get("persona"))
    nxt, gap = rel.next_stage(aff)
    print("陪伴人设：" + persona.name + "（" + persona.tagline + "）")
    print("用户：" + (profile.get("user_name") or "(未设置)"))
    print("专属音色 voice_id：" + (profile.get("voice_id") or persona.voice_id + " (人设默认)"))
    print("好感度：" + str(aff) + "   当前阶段：" + stage.name)
    print("距下一阶段『" + (nxt.name if nxt else "—") + "』还差：" + str(gap))
    print("长期记忆条数：" + str(len(profile.get("memories", []))))


def show_card():
    profile = mem.load_profile()
    aff = profile.get("affinity", 0)
    stage = rel.get_stage(aff)
    persona = pset.get_persona(profile.get("persona"))
    name = profile.get("user_name") or "你"
    nxt, gap = rel.next_stage(aff)
    stages = rel.STAGES
    idx = stages.index(stage)
    track = ""
    for i, s in enumerate(stages):
        track += "●" if i <= idx else "○"
        if i < len(stages) - 1:
            track += "──"
    mems = sorted(profile.get("memories", []),
                  key=lambda m: m["weight"], reverse=True)[:3]
    print("+--------------------------------------+")
    print("|  声纹挚友 · 关系卡片")
    print("+--------------------------------------+")
    print("|  " + persona.name + " <3 " + name)
    print("|  当前阶段：" + stage.name + "    好感度：" + str(aff))
    print("|  " + track)
    print("|  初识 渐熟 朋友 亲近 挚友")
    if nxt:
        print("|  距『" + nxt.name + "』还差 " + str(gap) + " 点")
    else:
        print("|  已是最高阶段 · 挚友 ★")
    print("|")
    print("|  TA 记得关于你的事：")
    if mems:
        for m in mems:
            print("|   · " + m["summary"])
    else:
        print("|   （你们才刚认识）")
    print("+--------------------------------------+")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?", help="用户这轮说的话")
    ap.add_argument("--name", help="设置用户名")
    ap.add_argument("--voice", help="设置专属克隆音色 voice_id")
    ap.add_argument("--persona", help="选择陪伴人设 sister/boy/senior")
    ap.add_argument("--status", action="store_true", help="查看关系状态")
    ap.add_argument("--card", action="store_true", help="关系卡片(可截图)")
    ap.add_argument("--personas", action="store_true", help="列出可选人设")
    args = ap.parse_args()

    if args.personas:
        print(pset.list_personas())
        return
    if args.name or args.voice or args.persona:
        p = mem.load_profile()
        if args.name:
            p["user_name"] = args.name
        if args.voice:
            p["voice_id"] = args.voice
        if args.persona:
            if args.persona not in pset.PERSONAS:
                print("未知人设 '" + args.persona + "'。可选：" + ", ".join(pset.PERSONAS))
                return
            p["persona"] = args.persona
        mem.save_profile(p)
        print("已更新档案。")
        return
    if args.status:
        show_status()
        return
    if args.card:
        show_card()
        return
    if not args.text:
        ap.print_help()
        return

    r = do_turn(args.text)
    print("【" + r["persona"] + "·" + r["stage"] + "·" + r["emotion"] + "】 " + r["reply"])
    print("  语音 speed=" + str(r["voice_setting"]["speed"]) +
          " pitch=" + str(r["voice_setting"]["pitch"]) + "  -> " + r["audio"])
    print("  好感度 " + str(r["affinity_before"]) + " -> " + str(r["affinity"]) +
          "  (距『" + r["next_stage"] + "』还差 " + str(r["to_next"]) + ")")
    if r["milestone"]:
        print("  ★ 里程碑！进入『" + r["milestone"]["stage"] + "』")
        print("    " + r["milestone"]["line"])
        if r["milestone"]["music"]:
            m = r["milestone"]["music"]
            print("    🎵 专属纪念曲：" + m["title"] + " [" + m["status"] + "] " + str(m["audio_url"]))


if __name__ == "__main__":
    main()
