---
name: momotalk-automation
description: 为 U1805/momotalk 蔚蓝档案聊天编辑器自动创建、导入、续写或修改剧情。支持 AI 一键生成、用户手动输入台词、混合续写，以及角色头像匹配、回复框、羁绊事件、图片和系统消息。用于 MomoTalk 剧情自动化；AzureArchive 的 .aap2 演出工程使用对应技能。
metadata:
  version: "1.2.0"
---

# MomoTalk 剧情自动化

将剧情保存为可修改的源文件，通过本技能脚本转换成 [U1805/momotalk](https://github.com/U1805/momotalk) 原生 JSON；有浏览器工具时完成导入与可视验证。默认编辑器为 https://u1805.github.io/momotalk/chat ，尊重用户指定的本地部署或浏览器。

## 选择输入方式

- **AI 一键生成**：用户说“AI 生成”“一键”“帮我写”，使用当前助手直接创作，不要求额外 API Key。从请求提取角色、主题、语气、长度。未指定时默认优香与老师、沙勒日常、轻松温暖、约 24 个消息气泡，说明一次默认值并继续，不逐项追问。先按 [人物证据流程](references/character-writing.md) 读取出场学生的档案、确认关系与阶段，再按 [创作指南](references/writing.md) 生成并复核，之后直接编译和导入；要求先预览时停在预览。
- **自己输入剧情**：用户提供台词、文本文件或已有 JSON，保留原文、顺序、标点、换行和角色；不要自动润色、补写或删掉剧情。格式支持 `角色：台词`，见 [输入格式](references/formats.md) 和 [手动模板](assets/manual-example.txt)。普通小说段落由助手映射为消息/事件；说话人不明且影响内容时只询问必要的歧义。结构转换不需要再确认。
- **混合/续写**：锁定用户提供的段落，仅为明确授权的空白、后续或指定范围创作；AI 新增部分同样执行 [人物证据流程](references/character-writing.md)，不以防 OOC 为由改动已锁定的原文。已有导出文件用 `--base` 追加；修改指定台词时先复制到新版本文件再操作。
- 仅说“做一段剧情”且没有文本或模式线索时，询问“AI 自动生成”还是“自己输入剧情”，期间可以检查编辑器和资源。

## 生成可导入文件

脚本只需 Python 3.10+ 标准库；从技能位置解析路径，输出放到用户工作目录，勿把用户作品保存进技能目录。

```powershell
python "<技能目录>/scripts/momotalk.py" characters --query "优香"
python "<技能目录>/scripts/momotalk.py" compile --input "<工作目录>/story.txt" --output "<工作目录>/story.momotalk.json"
python "<技能目录>/scripts/momotalk.py" validate "<工作目录>/story.momotalk.json"
```

AI 和复杂手动输入使用 `story.source.json`（`characters` 与 `messages`），普通台词用 UTF-8 `.txt`。脚本转义文本里的 HTML 字符、生成连续消息编号、匹配头像、处理连续角色的头像显示。原生导出 JSON 不当成源格式再次编译。

离线角色快照用 `characters --query` 查找；编号、差分和头像不凭记忆编造。昵称有多个匹配时指定角色 ID 或询问角色版本。明确的原创角色可以配置 `custom: true`；找不到游戏角色先刷新，再说明缺失，不能默默变成原创角色。刷新到工作目录并传 `--catalog`，避免修改安装技能：

```powershell
python "<技能目录>/scripts/momotalk.py" refresh --output "<工作目录>/characters-current.json"
# 仅当前代理失效时加 --direct，仍使用正常 HTTPS 验证。
python "<技能目录>/scripts/momotalk.py" compile --input "<工作目录>/story.source.json" --catalog "<工作目录>/characters-current.json" --output "<工作目录>/story.momotalk.json"
```

追加使用 `compile ... --base "<已导出的文件>"`，不重写已有消息内容。输出存在时自动保留带时间戳的备份。源格式、原生格式和媒体约束见 [references/formats.md](references/formats.md)。

## 人物一致性：先查证据卡，必要时查原文

沿用 AA 剧情创作技能的证据方法，本技能内置相同快照的 72 名学生初版档案与资料查询工具，只加载本次出场学生。按 MomoTalk 学生 ID 读取 `scripts/character_tool.py profile <ID>`，不要因两套资料中文译名不同而猜匹配；衣装 ID 会提示基础卡的适用边界。档案入口见 [学生索引](references/characters/INDEX.md)。

读卡后区分明确设定、场景事实、写作归纳及未知信息，确认此时的称呼、关系和认知。缺卡、复杂关系、重大决定、阶段变化、证据矛盾或用户质疑 OOC 时才按需查询有上下文的原文，见 [人物证据流程](references/character-writing.md)。允许有情境铺垫的反差与成长，不将二创标签、玩家回复选项或后期秘密当作学生的原作性格。

360 个编辑器角色条目是头像资源缓存；人物证据索引的 135 个语料角色、244 个版本 ID 也不等于全部已分析，只有 72 名有初版档案。JSON 校验、导入与出处哈希检查均不能自动判定“无 OOC”。纯手动输入保留原文；用户另要人物检查时单列疑点与建议，不静默改稿。

## 导入和验证

用户要求生成/编辑 MomoTalk 剧情时，默认完成生成、编译和浏览器导入；“只生成文件”“先看文本”按其范围停止。有浏览器自动化工具时按 [浏览器流程](references/browser.md) 操作真实 UI 的 **设置 → 导入&导出 → 对话内容文件 → 选择文件**。先导出备份当前非空对话，追加则使用该备份编译。不要写 localStorage、调用 Vue 内部对象或通过页面 evaluate 注入文件来代替导入。

检查首尾台词、消息数量、老师/学生方向、头像和特殊事件；有导出能力时导出导入后的 JSON 并与生成文件对比。头像加载失败单独报告。用户要图片时使用编辑器下载按钮，检查完整长图；窗口截图不当作整段长图。普通 JSON 是可编辑文件，“分享文件”是播放器包装，不互换。

工具不可用或不支持文件选择时，仍交付已校验 JSON 与源文件，明确尚未导入，并给出上述手动入口；不声称已自动编辑或已导出图片。不要因浏览器受限丢掉文件工作。

## 交付与使用示例

交付源文件、原生 JSON、实际完成的预览/图片，简述输入模式、角色、消息数和导入状态。AI 剧情属于同人创作，避免暗示是官方剧情。

涉及 AI 创作时简述所用人物档案、阶段假设及仍缺的依据；具体重大行为说明证据与情境铺垫，避免承诺“绝对不 OOC”。版本变更记录见 [CHANGELOG.md](CHANGELOG.md)。

- `/momotalk-automation AI 一键生成优香和老师整理报销单的搞笑剧情，30 条消息，并导入。`
- `/momotalk-automation 手动模式，按以下剧情原文导入：优香：老师，账单呢？\n老师：在这里。`
- `/momotalk-automation 读取 story.txt，保留全部台词，生成文件即可。`
- `/momotalk-automation 在现有对话后续写 10 条，保留前文。`
（Codex 客户端可使用 `$momotalk-automation` 触发。）
