# AA
Utilities and AI Agent skills for Blue Archive fan-created storylines (**Azure Archive** `.aap2`/`.aas` & **MomoTalk** chat editor).

## 1. AzureArchive Scenario Skill (`azurearchive-scenario` v4.1)

Create, edit, dub, and natively compile AzureArchive `.aap2` story projects with evidence-backed character writing (72 initial student cards + 135-character index).

- [Installation and features (中文)](<AA Auto skill/skill_README.md>)
- [Complete skill folder](<AA Auto skill/azurearchive-scenario/>)
- [Download `.skill` package](<AA Auto skill/azurearchive-scenario.skill>)
- [English](<AA Auto skill/README_en_AA_KIT.md>) · [日本語](<AA Auto skill/README_ja_AA_KIT.md>) · [한국어](<AA Auto skill/README_ko_AA_KIT.md>)

**Highlights**:
- **v3.2**: Required scenario preview/entry titles (`--require-title`) and Auto choice markers (`--require-auto`).
- **v4.0**: Local IndexTTS-2.5 AI dubbing in Chinese/Japanese (`dub_tool.py prepare/render/apply`, three candidates per line, audio QC, LineId binding, project-local `VoiceOverrides`, `compile --require-voices`). Models and original voice libraries stay outside this repository; human listening review remains necessary. See [AI dubbing](<AA Auto skill/azurearchive-scenario/references/ai-dubbing.md>).
- **v4.1**: Fixed TTS text sanitization for `[RRGGBB]`/`[-]` color tags, `[/ruby]`, and `#` extra stage commands; verified compatibility with AzureArchive `1.0.1`; updated Antigravity / cross-platform player notes and sanitized machine-specific paths.

## 2. MomoTalk Automation Skill (`momotalk-automation` v1.2.0)

Author, compile, append, and automatically browser-import stories for [U1805/momotalk](https://github.com/U1805/momotalk) with AI generation, literal manual text mode, hybrid continuation, and the shared 72-student evidence archive.

- [Complete skill folder](momotalk-automation/)
- [Download `.skill` package](momotalk-automation.skill)
- [Skill instructions (SKILL.md)](momotalk-automation/SKILL.md) · [Browser import guide](momotalk-automation/references/browser.md) · [Changelog](momotalk-automation/CHANGELOG.md)

**Highlights (v1.2.0)**:
- Refreshed offline student avatar catalog to **360** entries with clean nickname filtering.
- Added Antigravity `/momotalk-automation` & `browser` subagent upload instructions alongside Codex and Claude workflows.
