# 版头画室：在服务器上装一次

睡前故事写完，他会照构思时写下的那句「版头画什么」，用厚油彩的画法（`studio/impasto`，来自 akira-atelier）写一段画画的程序，跑出一张版头。程序是模型写的，所以关在沙盒里跑。

故事里穿插的小物件（铜铃、茶杯这种）也在这间画室里画：他先挑几样实物，再一件一件用刻线淡彩（`studio/specimen`，也来自 akira-atelier）写成 Node 的画稿，在同一个沙盒里跑（`studio/spot.mjs` 出图，用的是下面装好的 Node 和 sharp，不开 Chrome）。不用另外装东西。

这一页的事只做一次。装完以后 `./deploy.sh` 会顺手更新画室的依赖；不装也没关系，故事照常写，只是没有版头和小物件。

## 沙盒管什么

用的是 bubblewrap（Flatpak 用的那个沙盒）：

- **断网**：里面没有网卡，连不出去，也查不了域名。
- **看不见你的东西**：里面只有系统的 `/usr`、画画引擎和 specimen（只读）、画室的 Python、Node、Chrome，和这一张画自己的临时文件夹。Dwell 的数据库、密钥、`.env`、仓库别的地方、`/etc/passwd` 都不在里面，环境变量也清空了。
- **限时、限内存**：外形 2 分钟、试看稿 5 分钟、成稿 7 分钟、小物件一次 1 分钟，到点整组进程杀掉；内存（虚拟）上限 2560 MB，写出的文件不超过 256 MB；优先级调低，画画的时候聊天照样快。
- 画出来的图也在沙盒里拆，主程序只收回三个查过文件头的图片。

原先说的「单独的低权限用户」没有用：那要给 Dwell 一条 sudo 规则，让它能用另一个用户跑命令，反而多了一样权限。bubblewrap 不用 sudo 就能做到上面这些。

## 1. 系统包（要 sudo）

Ubuntu / Debian：

```bash
sudo apt-get update
sudo apt-get install -y bubblewrap gcc python3-venv
# 无头 Chrome 要的库（Ubuntu 24.04 的名字；22.04 和 Debian 去掉 t64 后缀）
sudo apt-get install -y libnss3 libnspr4 libatk1.0-0t64 libatk-bridge2.0-0t64 libatspi2.0-0t64 \
  libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libxkbcommon0 libgbm1 libdrm2 libasound2t64 libdbus-1-3
```

OpenCloudOS / CentOS 系（dnf）：

```bash
sudo dnf install -y bubblewrap gcc python3 nss atk at-spi2-atk libXcomposite libXdamage libXrandr libxkbcommon mesa-libgbm alsa-lib
```

## 2. 画室自己的东西（在仓库目录里，用平时跑 `./deploy.sh` 的那个用户）

平时用 `sudo -u ubuntu bash -lc 'cd … && ./deploy.sh'` 部署的话，下面每条也这样套着跑，不然装出来的文件归 root。

```bash
cd ~/dwell-backend            # 换成你仓库的实际位置，也就是平时跑 ./deploy.sh 的文件夹
python3 -m venv studio/.venv
studio/.venv/bin/pip install -r studio/requirements.txt
(cd studio/impasto/pen && npm install)
npx @puppeteer/browsers install chrome-headless-shell@131.0.6778.85 --path "$PWD/studio/chrome"
```

国内下得慢或下不动的话：

- pip 加 `-i https://mirrors.cloud.tencent.com/pypi/simple`
- npm 加 `--registry=https://registry.npmmirror.com`
- Chrome 那行加 `--base-url https://cdn.npmmirror.com/binaries/chrome-for-testing`

Chrome 装在 `studio/chrome/` 里（不进仓库），Dwell 会自己找到。想用别处装好的，设环境变量 `DWELL_STUDIO_CHROME` 指到 Chrome 的可执行文件本身（不要指 snap 装的 chromium，snap 在沙盒里跑不起来）。

## 3. 部署、看一眼

```bash
./deploy.sh
```

这一次它会编好 C 滤镜（`kuw.so`，画得快一些）并重启。然后在网页里打开 睡前故事 → 右上角设置 → 最下面「版头画室」：

- 写着「装好了」就成了。下一篇故事写完会自己画小物件和版头（先画小物件，几分钟；再画版头）；以前的故事点开右上角，有「画一张版头」和「画小物件」。
- 后面跟着「没有 specimen」是仓库里缺 `studio/specimen`，版头照画，小物件不画。
- 写着「还没装好」会列出缺什么，照着补。

## 可能遇到的

**沙盒起不来：`loopback: Failed RTM_NEWADDR: Operation not permitted`、`setting up uid map: Permission denied` 或 `No permissions to create a new namespace`**

Ubuntu 24.04 默认不让普通程序开用户命名空间。给 bwrap 一份 AppArmor 配置：

```bash
sudo tee /etc/apparmor.d/bwrap >/dev/null <<'EOF'
abi <abi/4.0>,
include <tunables/global>

profile bwrap /usr/bin/bwrap flags=(unconfined) {
  userns,
  include if exists <local/bwrap>
}
EOF
sudo apparmor_parser -r /etc/apparmor.d/bwrap
```

试一下（用跑 Dwell 的那个用户）：`bwrap --unshare-all --ro-bind / / true && echo sandbox ok`。

**沙盒里缺 chrome**：多半是少了上面第 1 步的某个库。看缺哪个：

```bash
ldd $(find studio/chrome -name chrome-headless-shell -type f | head -1) | grep "not found"
```

**内存**：画一张的时候要一个半 G 左右。`free -h` 看一眼；机器只有 2 G 的话，画的时候会挤到别的服务，可以加一点 swap，或者把 `DWELL_STUDIO_MEMORY_MB` 设小一点（太小会画到一半报内存不够）。

## 用到的环境变量（都可以不设）

| 变量 | 默认 | 是什么 |
|---|---|---|
| `DWELL_STUDIO_CHROME` | 自动找 `studio/chrome` 里的 | 无头 Chrome 的位置 |
| `DWELL_STUDIO_PYTHON` | `studio/.venv/bin/python` | 画室的 Python |
| `DWELL_STUDIO_NODE` | `PATH` 里的 `node` | Node |
| `DWELL_STUDIO_MEMORY_MB` | 2560 | 每个进程的内存上限（虚拟），0 是不限 |
| `DWELL_SPECIMEN_DIR` | `studio/specimen` | 小物件用的 specimen |
| `DWELL_STORY_ART_DIR` | `./data/story-art` | 画好的版头和小物件存在哪 |
| `DWELL_STUDIO_WORK` | `./data/studio-work` | 画的时候的临时文件夹 |
