---
title: AI 外呼通话巡检工作台
colorFrom: orange
colorTo: gray
sdk: streamlit
sdk_version: "1.38.0"
app_file: app.py
---

# AI 外呼通话巡检工作台（云端部署版）

把本地 `~/.call_inspector` 的通话巡检工作台打包成可部署到
**Streamlit Community Cloud** 的项目，别人通过公网链接即可随时使用。

## 这个目录里有什么

```
app.py           页面与交互（Streamlit 入口）
core.py          核心逻辑：配置、话术、批次、LLM 调用
theme.py         主题样式
scripts/         话术模板（.txt），首次运行会自动播种到运行目录
config.json      巡检模板与列映射（api_key 已清空，安全）
requirements.txt 依赖
.streamlit/secrets.toml.example   Secrets 模板（仅示意，勿提交真实 key）
```

## 部署步骤

### 1. 推送到 GitHub

本目录已 `git init` 并提交了初始版本。你只需：

```bash
cd call_inspector_cloud
git remote add origin https://github.com/你的用户名/你的仓库名.git
git branch -M main
git push -u origin main
```

（没有 GitHub 仓库就先去 github.com 新建一个**空仓库**，不要用 README 初始化，
然后执行上面三行。）

### 2. 在 Streamlit Cloud 创建应用

1. 打开 https://share.streamlit.io （用 GitHub 账号登录，免费）。
2. 点 **Create app / New app**。
3. Repository 选刚才推送的仓库，Branch 填 `main`，Main file path 填 `app.py`。
4. 点 **Deploy**。

几十秒后会给一个公网地址，例如 `https://xxxx.streamlit.app`，发给别人即可。

### 3. 配置 API Key（关键，不进仓库）

在 Streamlit Cloud 左侧 **App settings → Secrets** 里粘贴：

```toml
api_key = "sk-你的DashScope或OpenAI兼容接口Key"
```

`core.py` 的 `get_api_key()` 会在配置里没有 key 时自动读取这里的 Secrets。
**不要把真实 key 写进仓库里的任何文件。**

## 方案 B：部署到 Hugging Face Spaces（免 GitHub，推荐）

如果你不想用 GitHub，HF Spaces 原生支持 Streamlit，且**不需要单独的 GitHub 仓库**——
代码直接推到 HF 的 Space 仓库即可，得到的 `*.hf.space` 也是永久网址。

### 1. 准备 HF 账号与 Token

1. 注册 https://huggingface.co （免费）。
2. Settings → Access Tokens → New token，权限选 **write**，复制 `hf_xxx`。

### 2. 在你自己的机器终端推送

```bash
cd call_inspector_cloud
pip install -U huggingface_hub
huggingface-cli login          # 粘贴上面的 hf_xxx token
huggingface-cli repo create call-inspector --type space --sdk streamlit
git push https://你的用户名:hf_你的token@huggingface.co/spaces/你的用户名/call-inspector main
```

（HF 账号和 token 在 https://huggingface.co/settings/tokens 获取。）

### 3. 配置 API Key

在 Space 页面 **Settings → Repository secrets** 里添加：

```
API_KEY = sk-你的DashScope或OpenAI兼容接口Key
```

HF 会把 Secrets 作为环境变量注入进程，`core.py` 的 `get_api_key()` 已支持读取。

### 4. 拿到永久网址

稍等部署完成，即可得到 `https://你的用户名-call-inspector.hf.space`，永久可访问，
不依赖你本机开机。

## 重要提醒（部署前须知）

- **数据在容器里是临时的**：批次结果、话术存在云端容器的 home 目录，
  实例重启/重新部署后可能清空，且多人共用会混在一起。适合演示与轻量协作；
  若要长期稳定保存，需要接外部存储（S3 / 数据库），可后续再加。
- **无访问鉴权**：拿到链接的人都能用，且共用同一个 LLM key 额度。
  若要限制，可后续在页面加访问口令。
- **本地改动如何同步到云端**：以后你在本地 `~/.call_inspector` 改了代码，
  把对应文件复制回本目录、重新 `git add && git commit && git push`，
  Streamlit Cloud 会自动重新部署。

## 本地自测

```bash
python3 -m streamlit run app.py --server.port 8530
```
