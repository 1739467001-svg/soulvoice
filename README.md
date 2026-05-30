# 声纹挚友 SoulVoice

> 一个有长期记忆、好感度会成长、**声音会随关系亲密度渐变**的语音陪伴体
> 商汤龙虾节 · SenseAudio & AudioClaw 多场景 Skills 创新赛 · 情感陪伴赛道

## 一句话

普通陪伴 AI 的声音是静态的——今天和一年后听起来一样。**声纹挚友把"关系的时间维度"做进了声音里**：相处越久、互动越暖，AI 的语气从初识的礼貌克制，沿成长曲线走到挚友的温柔亲昵。"我们越来越熟"第一次变得**听得见**。

## 为什么这样设计

把 SenseAudio 最不可替代的几样能力缝在一起：
- **TTS-1.5 情感表达**（10+ 情绪，speed/pitch 精细控制）——承载"此刻的关系温度"；
- **S2 对话 + 长期记忆**——让 AI 真的记得你；
- **音乐生成**——里程碑时刻生成专属纪念曲。

声音的"成长"不靠换音色，而靠 `emotion + speed + pitch + 用词风格` 组合曲线实现。音色固定（可用克隆的专属 voice_id），变的是"她怎么跟你说话"——比换音色更贴近真实关系。

## 可玩性亮点

- **三种人设**：温柔姐姐(越熟越黏)、元气少年(越熟越闹)、沉静学长(越熟话越多)，同一曲线呈现不同性格成长。
- **里程碑时刻**：好感度跨阶段触发专属纪念语；高阶段生成专属纪念曲。
- **主动关心**：记忆里有未了之事(比赛/考试/面试…)，下次见面主动追问。
- **关系卡片**：`--card` 输出可截图分享的关系进度卡。

## 架构

```
用户说话
   ├─ memory.py        读写本地档案（好感度 + 记忆 + 历史 + 人设）
   ├─ relationship.py  好感度 -> 阶段 -> 语音参数曲线(emotion/speed/pitch)
   ├─ personas.py      多人设：各自的音色、性格、分阶段说话风格
   ├─ milestones.py    里程碑事件 + 主动关心
   ├─ senseaudio_api.py 封装 S2 Chat / TTS-1.5 / 音乐生成
   └─ chat.py          主编排：串起一轮完整对话
```

## 安装与运行

```bash
export SENSEAUDIO_API_KEY="你在 senseaudio.cn 申请的 key"   # 必需
pip install requests

python3 scripts/chat.py --personas            # 看人设
python3 scripts/chat.py --persona sister      # 选人设
python3 scripts/chat.py --name 小杨           # 设名字
python3 scripts/chat.py --voice female_0033_b # (可选)专属克隆音色
python3 scripts/chat.py "今天好累啊"          # 对话
python3 scripts/chat.py --status              # 状态
python3 scripts/chat.py --card                # 关系卡片
```

未配置 API Key 时进入离线演示模式，流程仍可完整跑通。

## 五个关系阶段

| 阶段 | 好感度 | 情绪 | speed | pitch |
|---|---|---|---|---|
| 初识 | 0 | neutral | 1.05 | 0 |
| 渐熟 | 12 | neutral | 1.0 | 1 |
| 朋友 | 28 | happy | 0.95 | 2 |
| 亲近 | 48 | happy | 0.9 | 2 |
| 挚友 | 72 | tender | 0.85 | 3 |

## 3 分钟演示脚本（录视频用）

1. `--personas` 选人设，`--name` 设名字，`--card` 展示初始状态(好感度0/初识)。
2. 说第一句「你好」——播放语音，语气礼貌、语速偏快(1.05)。
3. 连续温暖互动，中途触发**主动关心**(主动追问你提过的比赛)。
4. 跨阶段时弹出**里程碑**纪念语；到亲近/挚友阶段生成**专属纪念曲**。
5. 全片高潮：到「挚友」阶段再说一句和开头**一模一样**的问候，并排对比两段语音——语速更慢、语气更软、情绪 neutral→tender。
6. 退出再进，`--card` 证明记忆与关系**跨会话留存**——它真的记得你。

## 文件说明

- `SKILL.md` — AudioClaw 导入入口
- `scripts/chat.py` — 主程序
- `scripts/relationship.py` — 关系阶段引擎（核心创新）
- `scripts/personas.py` — 多人设系统
- `scripts/milestones.py` — 里程碑事件 + 主动关心
- `scripts/memory.py` — 长期记忆持久化
- `scripts/senseaudio_api.py` — SenseAudio API 封装(S2/TTS/音乐)
- `data/profile.json` — 运行时生成的用户档案
