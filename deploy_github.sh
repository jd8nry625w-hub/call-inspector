#!/usr/bin/env bash
# 部署到 Streamlit Community Cloud（免费，原生支持 Streamlit）
# 前置：在 GitHub 网页建一个【空】仓库；然后本机跑下面命令
# 用法:
#   export GITHUB_TOKEN=ghp_你的token   # GitHub Personal Access Token，需 repo 权限
#   bash deploy_github.sh <GitHub用户名> <仓库名> [代理地址]
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "用法: bash deploy_github.sh <GitHub用户名> <仓库名> [代理地址]"
  echo "先设置: export GITHUB_TOKEN=ghp_xxxxxxxx   (需 repo 权限的 Personal Access Token)"
  exit 1
fi

GH_USER="$1"
GH_REPO="$2"
TOKEN="${GITHUB_TOKEN:-}"

if [ -z "$TOKEN" ]; then
  echo "❌ 请先设置环境变量 GITHUB_TOKEN（GitHub Personal Access Token，需 repo 权限）"
  echo "   export GITHUB_TOKEN=ghp_xxxxxxxx"
  exit 1
fi

cd "$(dirname "$0")"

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

# 兜底2：读取 macOS 系统代理（Clash 开「系统代理」时写入）
if [ -z "$PROXY" ]; then
  for iface in "Wi-Fi" "Ethernet" "Thunderbolt Bridge" "USB 10/100/1000 LAN" "AX88179A"; do
    wp=$(networksetup -getwebproxy "$iface" 2>/dev/null)
    if echo "$wp" | grep -q "Enabled: Yes"; then
      srv=$(echo "$wp" | awk -F': ' '/Server:/{print $2}')
      prt=$(echo "$wp" | awk -F': ' '/Port:/{print $2}')
      if [ -n "$srv" ] && [ -n "$prt" ]; then
        PROXY="http://$srv:$prt"
        echo "==> 从 macOS 系统代理读到: $PROXY"
        break
      fi
    fi
  done
fi

# 兜底3：仍没有就让用户手动输入
if [ -z "$PROXY" ]; then
  echo "未自动检测到代理。请打开你的代理软件（Clash 等）查看 HTTP 代理端口，"
  echo "然后输入代理地址，例如: http://127.0.0.1:7897"
  printf "代理地址> "
  read -r PROXY
fi
if [ -n "$PROXY" ]; then
  export HTTPS_PROXY="$PROXY"
  export HTTP_PROXY="$PROXY"
  git config http.proxy "$PROXY" || true
  git config https.proxy "$PROXY" || true
  # 代理对 HTTP/2 支持差，强制 HTTP/1.1 避免 "HTTP2 framing layer" 错误
  git config http.version HTTP/1.1 || true
  echo "==> 将使用代理: $PROXY (HTTP/1.1)"
fi

echo "==> 尝试用 GitHub API 创建仓库（绕过网页，无需打开 github.com）..."
curl -sS -x "${PROXY:-}" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"$GH_REPO\",\"private\":false,\"auto_init\":false}" \
  https://api.github.com/user/repos >/dev/null 2>&1 || true
echo "    (若仓库已存在会自动忽略)"

echo "==> 配置 git remote 并推送 ..."
git remote remove origin 2>/dev/null || true
git remote add origin "https://$GH_USER:$TOKEN@github.com/$GH_USER/$GH_REPO"
git branch -M main
git push -u origin main

echo ""
echo "✅ 代码已推送到 GitHub: https://github.com/$GH_USER/$GH_REPO"
echo ""
echo "接下来（在浏览器完成，约 2 分钟）："
echo "  1. 打开 https://share.streamlit.io"
echo "  2. 用 GitHub 登录 → New app → 选上面的仓库、分支 main、主文件 app.py → Deploy"
echo "  3. 部署页 Advanced settings → Secrets 加: api_key = \"sk-你的key\""
echo "     （可选；不放则每个访问者用自己的 key）"
echo "  4. 拿到永久网址: https://xxx.streamlit.app"
echo ""
echo "⚠️ 用完后建议: unset GITHUB_TOKEN，并到 GitHub 撤销该 token"
