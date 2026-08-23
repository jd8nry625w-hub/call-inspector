#!/usr/bin/env bash
# 一键部署到 Hugging Face Spaces（永久网址，免 GitHub）
# 用法: bash deploy.sh <HF用户名> <HF_write_token> [代理地址]
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "用法: bash deploy.sh <HF用户名> <HF_write_token> [代理地址]"
  echo "示例: bash deploy.sh lynn hf_AbC123XXXX"
  echo "       bash deploy.sh lynn hf_AbC123XXXX http://127.0.0.1:7897"
  exit 1
fi

HF_USER="$1"
HF_TOKEN="$2"
REPO="call-inspector"
export HF_TOKEN

# 切到脚本所在目录（即部署文件夹）
cd "$(dirname "$0")"

# 把 pip user site 的 bin 加进 PATH（macOS 默认不在 PATH）
PY_BIN=$(python3 -c "import site,sys;print(site.USER_BASE+'/bin')" 2>/dev/null || true)
if [ -n "$PY_BIN" ] && [ -d "$PY_BIN" ]; then
  export PATH="$PY_BIN:$PATH"
fi

# 自动检测本机代理并让 git 也走代理
PROXY="${3:-}"
if [ -z "$PROXY" ]; then
  for cand in "${HTTPS_PROXY:-}" "${https_proxy:-}" "${HTTP_PROXY:-}" "${http_proxy:-}"; do
    if [ -n "$cand" ]; then
      PROXY="$cand"
      break
    fi
  done
fi

# 兜底：探测常见本机代理端口（Clash/V2Ray 等）
if [ -z "$PROXY" ]; then
  for cand in "http://127.0.0.1:7897" "http://127.0.0.1:7890" "socks5://127.0.0.1:7890" "socks5://127.0.0.1:1080"; do
    host=$(echo "$cand" | sed -E 's#.*://([^:/]+).*#\1#')
    port=$(echo "$cand" | sed -E 's#.*://[^:/]+:?([0-9]+).*#\1#')
    if timeout 2 bash -c "exec 3<>/dev/tcp/$host/$port" 2>/dev/null; then
      PROXY="$cand"
      echo "==> 检测到本机代理端口: $PROXY"
      break
    fi
  done
fi

if [ -n "$PROXY" ]; then
  export HTTPS_PROXY="$PROXY"
  export HTTP_PROXY="$PROXY"
  git config http.proxy "$PROXY" || true
  git config https.proxy "$PROXY" || true
  echo "==> 将使用代理: $PROXY"
fi

echo "==> [1/3] 安装/更新 huggingface_hub ..."
python3 -m pip install -U "huggingface_hub[cli]"

echo "==> [2/3] 创建 Space 仓库 spaces/$HF_USER/$REPO ..."
python3 - "$HF_USER" "$HF_TOKEN" "$REPO" <<'PY'
import sys
from huggingface_hub import HfApi
user, token, repo = sys.argv[1], sys.argv[2], sys.argv[3]
api = HfApi(token=token)
api.create_repo(repo_id=repo, repo_type="space", space_sdk="gradio", exist_ok=True)
print("==> Space 仓库就绪: https://huggingface.co/spaces/%s/%s" % (user, repo))
PY

echo "==> [3/3] 推送代码（首次构建约 1-2 分钟）..."
git remote remove origin 2>/dev/null || true
git remote add origin "https://$HF_USER:$HF_TOKEN@huggingface.co/spaces/$HF_USER/$REPO"
git pull origin main --allow-unrelated-histories --no-edit 2>/dev/null || true
git push -u origin main

echo ""
echo "✅ 部署完成！稍等 1-2 分钟自动构建，访问："
echo "   https://$HF_USER-$REPO.hf.space"
