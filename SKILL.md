---
name: xuhuohua-project-dev
description: 续火花项目开发入口，涵盖桌面控制台、定时任务与启动器适配验收。
---

## 2026-12-14 · 0.14.15 窗口适配

Windows 版首次显示、拖动调整和恢复时使用当前工作区限制窗口。小屏侧栏和表单重新排版。遵循共享目录 tools/软件开发/测试/桌面窗口缩放与发版验收.md。复测命令和验证范围见[回归记录](docs/window-layout-0.14.15.md)。


先读 `docs/agent.md`，遵循项目版本、隐私、低频与日志规范。项目版本源为根目录 `VERSION`。

接入或修改捞鱼软件中心时，读取 `E:\共享\tools\软件开发\启动器适配\laoyu-launcher-adapter\SKILL.md`；稳定产品 ID 为 `xuhuohua`，主程序为 `xuhuohua.exe`。使用根目录 `launcher-adapter.json` 运行严格自查，报告保存在本机 `verification/launcher-adapter-report.json`。实际解压与运行结果必须单独记录；旧启动器不会因目录更新自动获得新的便携包准备规则。
