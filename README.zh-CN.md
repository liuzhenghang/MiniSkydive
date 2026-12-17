# MiniSkydive · 文字与屏幕控制

[English](README.md) · 基于 [MiG-NJU/MiniSkydive](https://github.com/MiG-NJU/MiniSkydive)

通过悬浮栏输入任务，或向本机服务的 `POST /v1/input/text` 提交文字指令。保留截图、屏幕变化监听、任务规划、历史记忆和文字回复。应用无需麦克风权限。

## 从源码启动

使用兼容 OpenAI Chat Completions 且支持图片输入的模型。请在应用中填写 API 地址、模型名和密钥，或编辑 `.env.local`。使用远程模型时，截图会发送给配置的服务。


**环境要求：** macOS 14+（推荐 Apple Silicon）、Xcode Command Line Tools（`xcode-select --install`）、Python 3.11+（或 `uv`），以及任意**支持视觉输入**的 OpenAI 兼容大模型 API。

```bash
git clone https://github.com/liuzhenghang/MiniSkydive.git
cd MiniSkydive

# 1. 一键安装依赖并编译原生 macOS 应用
./install.sh

# 2. 配置 API Base URL、Model 与 Token（也可启动后直接在 App 界面填写）
cp .env.example .env.local

# 3. 启动 MiniSkydive
./start_app.sh
```

> 首次启动请在 **系统设置 → 隐私与安全性** 中授予 `MiniSkydive` 的 **辅助功能** 和 **屏幕录制** 权限。（如通过 `.dmg` 首次打开遇到系统未签名提示，右键点击 App 选择 **打开** 即可。）

<br />

## 快捷键与常用命令

| 快捷键 | 功能 | 命令 | 说明 |
| :--- | :--- | :--- | :--- |
| `Esc` | 清除屏幕标注并退出绘画模式，或中止当前任务 | `./start_app.sh` | 启动桌面助手与本地服务 |
| `Esc × 2` | 暂停 7×24 监听 | `./start_app.sh doctor` | 检查接口连通性与系统权限 |
| `⌃Space` | 切换屏幕监听 | `./start_app.sh stop` | 停止应用与本地服务 |
| `⌥Space` | 显示 / 隐藏控制面板 | `.venv/bin/pytest -v` | 运行测试套件 |
| `⌥D` | 开启 / 退出屏幕绘画模式 | `./app/scripts/bundle.sh` | 重新构建 macOS 应用 |

点击悬浮栏上的画笔图标（或按 `⌥D`），即可开启 Metal 屏幕绘画、切换画笔与荧光笔、更改颜色、清除墨迹，或按需开启将回复同步到底部字幕条。显式 `caption` 指令始终通过底部字幕条呈现（macOS 26 使用液态玻璃效果，macOS 14–15 使用模糊背景），默认保留原有悬浮栏回复卡片交互。

试试输入「在屏幕上圈出这个按钮」来标注屏幕，或者输入「在 Freeform 里画一个圆」来操作画板。说「清除画笔」即可清除屏幕标注。

<br />

## 插件与 Skill 一键安装

```bash
# 安装为 Antigravity 插件 / Codex、Claude Code 等通用 MCP Skill
./plugin/install_plugin.sh --antigravity
./plugin/install_plugin.sh --codex
./plugin/install_plugin.sh --all
```

通用 MCP JSON / TOML 配置见 [`plugin/skydive-computer-use/README.md`](plugin/skydive-computer-use/README.md)。

<br />

## 致谢

衷心感谢 **SkyDive** 在 macOS 桌面操控、原生悬浮交互设计与桌面智能体架构方面提供的优秀工作与启发。

## 开源协议

本项目基于 [Apache-2.0 License](LICENSE) 开源。
