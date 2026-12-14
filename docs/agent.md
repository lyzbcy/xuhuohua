# agent.md — AI 开发索引（渐进式披露入口）

## 2026-12-14 · 0.14.15 窗口适配

Windows 版首次显示、拖动调整和恢复时使用当前工作区限制窗口。小屏侧栏和表单重新排版。遵循共享目录 tools/软件开发/测试/桌面窗口缩放与发版验收.md。复测命令和验证范围见[回归记录](window-layout-0.14.15.md)。


> 任何 Agent 接管本项目开发时，**先读这个文件**，再按需深入 reference/，避免浪费上下文。

## 项目一句话

全自动 QQ/抖音续火花：每天定时从本地话术库随机抽一条消息发给指定好友，**0 token**（不调用任何 LLM）。

## 目录地图（按需读取，不要一次全读）

| 想做什么 | 去读哪里 |
|---------|---------|
| 了解技术选型与架构 | `docs/技术方案.md` |
| 部署 / 配置 / 排障 | `docs/部署指南.md` |
| 改软件界面/交互 | `software/ui/`（index.html + app.js，七页面单页应用） |
| 改软件后端逻辑 | `software/backend/` → 先读 `docs/reference/软件层.md` |
| 改抖音侧行为 | `docs/reference/抖音侧.md` → 上游源码 `douyin-auto-fire/app/` |
| 改 QQ 侧行为 | `docs/reference/QQ侧.md` → 上游源码 `napcat-plugin-auto-tasks/src/` |
| 了解三个上游项目的边界 | `docs/reference/上游项目.md` |
| 了解开发规范如何落实 | `docs/reference/开发规范落实.md` |
| 看待办 / 开发历史 | `docs/TODO.md`、`docs/开发日志.md` |

## 硬性规则（违反 = 事故）

1. **版本号**：每次开发完成，更新根目录 `VERSION`（语义化），并在 `CHANGELOG.md` 追加条目。
2. **凭证安全**：`storage-state.json`、`.env*`、`config.json`、`config/accounts.json`、`storage_state/`、`artifacts/` 一律不得提交到公开仓库或外传。
3. **0 token 原则**：话术只能来自本地话术库/表情包，禁止引入任何 LLM API 调用。
4. **上游更新**：改上游仓库的代码前先想清楚——我们的定制尽量放在软件层（software/）和配置层，少改上游源码，否则 `git pull` 会冲突。`scripts/` 是退役的开发者工具，不是主流程。
5. **日志**：所有编排层脚本用 `scripts/common.ps1` 的 `Write-Step/Write-Ok/Write-Fail` 输出（用户看得懂 + 落盘可查）。

## 当前状态速览

- 0.14.12 已发布 Windows x64 和 Linux 云端包。本机与正式云端已升级，QQ 与抖音均完成真实图片送达验证。参见 [开发日志](开发日志.md)。

- 0.14.11 在主导航提供「云端 Skill」「原理讲解」，桌面可导出文字、签名、精选表情原图与勾选状态。现有云端部署在导入前沿用原素材。参见 [部署指南](部署指南.md)。

- 桌面开发版 v0.14.7 增加应用内企微反馈和脱敏诊断，接收方式及配置见 [软件层](reference/软件层.md)。

- 桌面开发版 v0.14.4「捞鱼火花管家」：QQ 与抖音共用可开关、可自定义的发送签名，新增 GitHub Issues 反馈入口。软件中心权威工程已同步开发目录里的品牌资源。0.14.5 已按用户通过的设计还原总览和功能树，结果读取 Windows 计划任务。参见 [11 月 23 日开发与验收记录](design/2026-11-23-桌面改版与云端核对.md)。

- 云端开发版 v0.14.3：QQ 自检消除失败误报、检查实际在线、正常退出主进程并核验容器退出码；快登凭证失效不重复重试，需扫码及独立冷启动验收。抖音沿用 v0.14.2 会话维护。维护入口见 `docs/reference/QQ侧.md` 与 `docs/reference/抖音侧.md`。公开正式版仍为 v0.14.2，本次未发版；桌面本体未修改。

- 软件本体 v0.14.0：首页可查询、选择删除及恢复实际 Windows 定时任务，删除意图保存于私有 config/schedule.json，自检遵守手动停用；便携包主程序位于 ZIP 根目录以适配启动器。QQ/抖音统一“来自捞鱼自动续火花”签名，企微 webhook 每日合并发送真实明细；正式桌面分发仅支持 Windows x64。

## 启动器适配

按 `E:\共享\tools\软件开发\启动器适配\laoyu-launcher-adapter\SKILL.md` 验收。稳定产品 ID 为 `xuhuohua`，主程序 `xuhuohua.exe`，版本源为根目录 `VERSION`；根目录 `launcher-adapter.json` 描述最终包，私有验证报告在 `verification/launcher-adapter-report.json`。启动器须包含续火花 portable 映射；旧客户端仅更新目录不能获得此功能。
- 抖音侧：已登录（用户已扫码）；待填真实好友昵称
- QQ 侧：NapCat 已通过桌面实测，好友火花目标已配置，立即发送成功；每日自动启动任务已注册
- 定时：计划任务 `续火花-抖音`（每天 08:30，入口 software/backend/daily_douyin.ps1）
