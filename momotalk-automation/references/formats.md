# 输入格式、原生格式与脚本

## 手动文本

UTF-8 或 UTF-8 BOM，格式是 `角色：台词` 或 `角色: 台词`。冒号后的一个可选空格视作分隔符，其余正文原样保留。空白行是消息之间的排版间隔；同一气泡的换行用 `|正文`；需要一个空白续行则单独写 `|`。正文里的冒号不会产生新角色。自由小说由助手先转换成下面的 JSON，而不是让脚本猜测。

```text
优香：老师，账单呢？
老师：在这里，时间是 12:30。
优香：找到了。
|下次请放到文件夹里。
回复：递上文件夹 | 先道歉
事件：整理账单
系统：对话已结束。
```

保留字：老师/先生/Sensei/teacher；事件/羁绊剧情/story；回复/选项/choice；系统/系统消息/system。需要名叫这些保留字的原创角色时，用源 JSON `characters` 显式配置。

## 源 JSON（AI 或复杂手动输入）

```json
{
  "characters": {
    "优香": {"id": 13010, "avatar_index": 0},
    "助手": {"custom": true, "name": "助手", "avatar": ""}
  },
  "messages": [
    {"speaker": "优香", "text": "老师，账单呢？"},
    {"speaker": "老师", "text": "在这里。"},
    {"speaker": "优香", "text": "嗯，收到了。"},
    {"speaker": "优香", "text": "还有一件事。", "split": true},
    {"kind": "choice", "options": ["认真听", "递上点心"]},
    {"kind": "story", "title": "羁绊剧情", "text": "午后的沙勒"},
    {"kind": "system", "text": "助手加入了聊天。"},
    {"speaker": "助手", "text": "文件归档完成。"}
  ]
}
```

- `characters` 可省略，学生按姓名/编号/昵称从角色快照匹配。配置键是源文件里的 speaker，实际显示名取资源名；原创角色才用 `name` 指定显示名。
- 游戏角色配置 `id` 或 `name`，`avatar_index` 为从 0 开始的快照 Avatars 索引；可指定经过核实的 `avatar` URL。人物换装优先选正确 ID，不仅更换名字。
- 原创角色 `custom: true`，编号自动分配 0..99，避开旧文件编号；空头像不会自动下载随机图片。若要头像，使用用户提供的 HTTP(S) 或栅格 data URI。
- message 默认 `kind: "text"`；`speaker` 缺省老师。`text` 是纯文本，不解析 Markdown，不接受原始 HTML，转义后显示字面内容。多行 `text` 编译为 `<br>`。
- 同人回复框是单个 type=3 消息，`options` 每项单行，用真实 `\n` 分隔；**不执行分支逻辑**。
- `story` 是羁绊事件卡，不是舞台旁白演出。`system` 为居中系统文字；二者支持 `title` 映射 Name。
- 连续同角色自动隐藏重复头像；`split: true` 在连续消息间重新显示头像。换人后 `flag=2`，连续默认 `flag=0`，连续强制分段 `flag=1`。
- 图片/贴图使用 `{ "kind":"image", "speaker":"优香", "path":"./picture.png" }` 或 `{ "kind":"sticker", "speaker":"老师", "url":"https://…/sticker.png" }`。`path` 相对源文件目录；本地栅格图 <=1 MiB，内嵌后离线可用。URL 必须是真实资源，结尾匹配上游图片识别的扩展名。网络头像/图片需要资源可访问。

## 原生可编辑 JSON

顶层为 `{ "talkId": 下一条消息编号, "talkHistory": [消息], "selectList": [角色] }`。

消息字段是 `Id, Name, Avatar, type, flag, content`；角色字段是 `Id, Name, Avatar`。字段大小写严格一致。**消息 Id 是独立的消息编号，不是学生 Id**。老师 `type=1, Name="sensei", Avatar=""`；学生/原创角色 type=0；事件=2；回复=3；系统=4。

消息 Id 不重复，talkId 大于已有消息编号且必须正数：上游 `importJson` 用真假检查，0 会被拒绝。`selectList` 对应角色候选栏，浏览器持久化名为 `selectHistory`，不是 `selectList`。通过真实导入入口由应用处理持久化。

已有导出文件用 `validate`，不要当源 JSON 编译。追加用 `--base`，旧消息包括其 HTML 和 flag 原样保留，新消息从旧 talkId 继续。不自动清空、重排或重新编号旧消息。需要改写时先备份，再对副本做范围明确的编辑并 validate。

## 资源刷新与复核

`refresh` 读取公开 imageDomain 配置并使用与上游相同的域名替换/代理规则获取学生目录。不需要 API Key；30 秒网络超时，失败报告错误，不无限重试。代理故障可明确使用 `--direct`；不关闭 TLS 校验。

快照只缓存角色名字、别名、ID、头像 URL、学校和社团，不包含完整官方剧情。ID/头像缓存过期不会阻止普通离线编译。`characters --query` 返回模糊候选，编译器只接受唯一精确姓名/ID/别名。重名或昵称多匹配时必须选 ID。

通过 `python scripts/test_momotalk.py` 验证脚本的原文保留、追加、回复、头像分组、错误拒绝、媒体和备份。
