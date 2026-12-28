#!/usr/bin/env bash
# 设置里「服务器 → 部署」那个按钮要的一次性安装（在服务器上用 sudo 跑一次）：
#   cd <仓库目录> && sudo deploy/install-deploy-button.sh [跑 Dwell 的用户]
#
# 装一个 systemd 单元 dwell-deploy：用跑 Dwell 的那个用户、登录 shell（跟手动 sudo -u … bash -lc 一样），
# 在仓库目录里跑 ./deploy.sh，输出写进 data/deploy.log。它不在 Dwell 的进程里，部署重启 Dwell 时不会被一起停掉。
# 再加两条 sudo 规则：Dwell 只能「启动这个单元」这一件事；deploy.sh 里重启服务那一句也不用密码。
set -euo pipefail
cd "$(dirname "$0")/.."
dir=$(pwd)
user=${1:-$(stat -c %U "$dir")}
[ "$(id -u)" = 0 ] || { echo "要用 sudo 跑"; exit 1; }
id "$user" >/dev/null

mkdir -p "$dir/data"
chown "$user" "$dir/data"

cat > /etc/systemd/system/dwell-deploy.service <<UNIT
[Unit]
Description=Dwell 部署（设置里的部署按钮）

[Service]
Type=oneshot
User=$user
WorkingDirectory=$dir
ExecStart=/bin/bash -lc ./deploy.sh
StandardOutput=truncate:$dir/data/deploy.log
StandardError=inherit
TimeoutStartSec=20min
UNIT
systemctl daemon-reload

rules=/etc/sudoers.d/dwell-deploy
cat > "$rules.tmp" <<RULES
$user ALL=(root) NOPASSWD: /usr/bin/systemctl start --no-block dwell-deploy
$user ALL=(root) NOPASSWD: /usr/bin/systemctl restart dwell-bridge dwell
RULES
chmod 440 "$rules.tmp"
visudo -cf "$rules.tmp" >/dev/null
mv "$rules.tmp" "$rules"

echo "装好了：设置 → 服务器 → 部署"
