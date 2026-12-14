# 浏览器自动导入与导出

读取当前环境浏览器工具的文档再操作，只用它公开支持的 API。Antigravity 使用内置 `browser` 子代理；Codex 可用 `cua_repl`；Claude 使用其已连接的浏览器工具。不要安装工具专用依赖作为脚本的强制前提。没有工具时交付文件并明确导入需用户操作。

## 实际 UI 流程

1. 按用户指定浏览器/标签进入编辑器；未指定可新建默认编辑器页面，并点击 Chat 或直接使用 `/momotalk/chat`。首次加载可能先是空白，等待状态读取完成资源加载。不要刷新已含未保存输入的标签。
2. 检查聊天区是否有内容。非空时先在设置里导出普通 JSON 保存为备份；用户要求追加，用这个文件作为 `--base` 编译。用户要求新故事则在备份完成后导入新文件。下载失败且现有作品无法备份时保留新文件并解释阻碍，不直接覆盖。
3. 点击右上角齿轮。上游设置图标是 SVG，可能没有可访问名字；使用当前截图定位，或读取实际 DOM 确定元素，不能固定坐标。
4. 点击“导入&导出”页签。两个同名“选择文件”按钮分别属于“对话内容文件”和“分享文件（可播放对话）”。原生 JSON 选择**对话内容文件**下面的第一个按钮，按观察到的容器限定定位，不能误选分享文件。
5. 先注册 filechooser 事件，再点击“选择文件”，把已校验 JSON 的绝对路径交给文件选择器。点击后才动态创建 input，因此不能要求预先存在 DOM file input。
6. 关闭设置，检查聊天区首尾、数量、回复选项、文字字面值、头像。需要时滚动聊天区，不把左侧人物列表滚动当成聊天滚动。可导出时导出普通 JSON，比对 talkHistory、talkId、selectList；仅看“无报错”不算完成。
7. 保存能看到结果的截图作为操作凭据；给出截图与源文件/JSON 链接。持续使用的结果标签按工具文档保留为交付物。

### Antigravity（`browser` 子代理）已验证上传机制

1. 先将已校验的 `.momotalk.json` 复制到当前会话产物目录的上传暂存区：
   `<Artifact Directory Path>/browser_sandbox/uploads/<filename>`（单层文件名，不能放进工作区；跨域名跳转或子代理轮次结束后会自动清理）。
2. 调用 `invoke_subagent`（`TypeName: "browser"`）打开编辑器页面并执行上述 UI 流程：点击右上角设置齿轮 → 切到“导入&导出”页签 → 点击“对话内容文件”下方的第一个“选择文件”按钮 → 通过 `fileChooser.setFiles` / `setInputFiles` 传入纯文件名 `<filename>`。
3. 导入后让子代理检查聊天区首尾台词、消息数量、头像渲染，并保存截图与导出结果回传核对；如需在原标签续操作，通过 `send_message` 复用同一子代理会话。

### Codex 文件选择器机制（仅此环境，其他工具按其文档）

```javascript
// tab 已绑定；selector 由本次 DOM 观察确定。
const pending = tab.playwright.waitForEvent('filechooser', {timeoutMs: 10000});
await tab.playwright.getByRole('button', {name: '选择文件', exact: true}).nth(0).click();
const chooser = await pending;
await chooser.setFiles(['<可供浏览器读取的绝对路径>/story.momotalk.json']);
await tab.getAXState();
```

若当前浏览器无法读取本机 Windows 路径，使用工具文档提供的文件传递能力；没有能力就交付待导入文件，不尝试通过页面执行 JavaScript 写入存储、隐藏表单或绕过浏览器沙箱。浏览器导入是本编辑器读取文件的本地操作，但仍遵循当前工具的文件授权规则。

## 下载图片/分享文件

图片使用左下侧栏“Download”按钮，下载包含全段聊天的 PNG；窗口截图只作验证证据。网络头像失败可能阻碍导出或导致缺图，检查资源后再试一次，仍失败就报告具体问题并保留 JSON。只有用户要可播放分享文件时，使用“分享文件”的导出，或由其自定义包装逻辑处理；不要给普通 JSON 改扩展名伪装分享文件。

## 已验证源码依据

仓库 https://github.com/U1805/momotalk ，2026-10-11 首次核查、2026-12-14 复核仍为最新 commit `ac9a92b646e2b112c81d2dd43dbba323f6e55a2d`。

- `src/assets/storeUtils/file.ts`：JSON 导入导出顶层结构，导入替换对话与候选栏。
- `src/assets/requestUtils/interface.ts`：Talk/baseStudent 字段。
- `src/assets/chatUtils/send.ts`、`storeUtils/talkHistory.ts`：身份/编号/头像分组。
- `src/views/ChatView/ChatDraggable.vue`：回复按换行拆分、媒体判定和旗标显示。
- `src/assets/requestUtils/cache.ts`、`request.ts`：角色目录及动态资源域名。
- `src/views/DialogView/SettingWindow.vue`：导入&导出页签的两组按钮。

若实际页面版本改变，优先重新核实以上文件并调整本次操作，而不是机械重复旧定位。
