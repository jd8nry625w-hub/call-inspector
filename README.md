---
title: AI 外呼通话巡检工作台
colorFrom: orange
colorTo: gray
sdk: streamlit
sdk_version: "1.38.0"
app_file: app.py
---

# AI 外呼通话巡检工作台（本地 Docker 部署版）

本项目是一个基于 Streamlit 的 AI 外呼通话巡检工具，**仅供本地电脑使用**，不开放公网访问。

> 老师/管理要求：原 Streamlit Community Cloud / Hugging Face Spaces 等公网部署方式已下线，改为本地 Docker 部署，避免无账户权限控制的公网暴露。

## 目录结构

```
app.py              页面与交互（Streamlit 入口）
core.py             核心逻辑：配置、话术、批次、LLM 调用
theme.py            主题样式
scripts/            默认话术模板（首次运行会自动播种到数据目录）
config.json         巡检模板与列映射（api_key 已清空，安全）
requirements.txt    依赖
Dockerfile          本地构建镜像
docker-compose.yml  本地一键启动（仅监听 127.0.0.1）
.env.example        环境变量模板
.streamlit/config.toml   Streamlit 运行配置
```

## 前置要求

- 安装 [Docker Desktop](https://www.docker.com/products/docker-desktop)（Windows/macOS）或 Docker Engine（Linux）
- 准备一个 OpenAI 兼容接口的 API Key（如 DashScope / 通义千问）

## 本地部署步骤

### 1. 配置 API Key

```bash
cd call_inspector_cloud
cp .env.example .env
```

编辑 `.env`，把 `API_KEY` 换成你的真实 Key：

```env
API_KEY=sk-你的DashScope或OpenAI兼容接口Key
```

> `.env` 已加入 `.gitignore`，不会提交到仓库。

### 2. 启动服务

```bash
docker compose up -d
```

首次构建约 1-3 分钟。构建完成后打开浏览器访问：

```
http://127.0.0.1:8501
```

> 注意：端口只绑定到 `127.0.0.1`，**同一局域网内的其他电脑或公网无法直接访问**。

### 3. 停止服务

```bash
docker compose down
```

## 数据持久化

所有运行数据（配置、话术、批次结果、回收站）默认保存在项目目录的 `./data` 文件夹中：

```
data/
├── config.json
├── scripts/
├── batches/
└── trash/
```

删除容器后数据不会丢失；备份时直接复制 `./data` 即可。

## 本地开发调试（不依赖 Docker）

```bash
cd call_inspector_cloud
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py --server.port 8530
```

## 如何下线原公网部署

如果你之前部署到了 Streamlit Community Cloud：

1. 打开 https://share.streamlit.io 并登录。
2. 进入你的应用仪表盘。
3. 点击右上角 **⋮ → Settings → Advanced**。
4. 点击 **Delete app** 永久删除公网应用。

如果你之前部署到了 Hugging Face Spaces：

1. 打开 https://huggingface.co/spaces/你的用户名/call-inspector。
2. 进入 **Settings → Danger Zone → Delete this Space**。

## 安全提醒

- 不要把真实 API Key 写进 `config.json` 或任何会提交到仓库的文件。
- 不要把 `.env` 文件上传/分享到公开位置。
- 本地 Docker 默认仅监听 `127.0.0.1`，如需在局域网内共享，请自行增加 Nginx 基本认证或 VPN，不要直接绑定 `0.0.0.0:8501` 到公网。

## 常见问题

**Q: 启动后页面提示没有 API Key？**  
A: 检查 `.env` 中是否填写了 `API_KEY`，然后执行 `docker compose down && docker compose up -d` 重新加载环境变量。

**Q: 如何更新代码后重新部署？**  
A: 修改代码后执行 `docker compose up -d --build` 重新构建镜像即可。

**Q: 想换用其他模型？**  
A: 在应用「设置」页修改模型服务商、Base URL 和模型名称，点击保存即可。
