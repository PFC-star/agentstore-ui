# Agent Store 部署

## 线上地址

| 内容 | 地址 | 运行方式 |
| --- | --- | --- |
| DevKit 产品手册 | <https://amstroy.com.co/> | Cloudflare Workers 静态资源 |
| 终端原型演示 | <https://devkit.amstroy.com.co/> | Cloudflare Named Tunnel → 本机 `ttyd:3000` |
| 兼容入口 | <https://demo.amstroy.com.co/> | 同一隧道；旧浏览器可能缓存旧口令 |

终端演示需要 HTTP Basic 口令。口令保存在 `deploy/state/credentials.env`（不会提交到 Git），可用 `./deploy/demo/democtl.sh credentials` 查看。

## 文档站

构建：

```bash
./deploy/build-docs.sh
```

首次构建需要安装 MkDocs Material：

```bash
uv venv deploy/.venv --python 3.13
uv pip install --python deploy/.venv/bin/python 'mkdocs-material>=9.6'
```

部署到 Cloudflare Workers：

```bash
npx wrangler deploy --config deploy/worker/wrangler.toml
```

`deploy/worker/wrangler.toml` 已绑定 `amstroy.com.co` 与 `www.amstroy.com.co` 两个自定义域名。文档源仍位于 `docs/usage`、`docs/cli`、`docs/resources`，构建时会复制到 `deploy/.build/docs-src`，不会改动源文件。

### 登录 Cloudflare

```bash
npx wrangler login
```

本机已配置 `wrangler` OAuth。如果命令超时，可显式使用 API Token：

```bash
export CLOUDFLARE_API_TOKEN=...
export CLOUDFLARE_ACCOUNT_ID=3bb8c9aba99984f5a40119de0f5efdd4
```

## 终端原型

### 一次性配置 Cloudflare Tunnel

```bash
cloudflared tunnel login          # 浏览器中选择 amstroy.com.co 并授权
./deploy/demo/setup-tunnel.sh     # 创建 devkit-demo 隧道并写入 DNS
```

`setup-tunnel.sh` 会生成 `deploy/state/cloudflared.yml`，把 `devkit.amstroy.com.co` 与 `demo.amstroy.com.co` 都指向 `http://127.0.0.1:3000`。`devkit` 是主入口；`demo` 保留为兼容入口。

### 日常启动与停止

```bash
./deploy/demo/democtl.sh start
./deploy/demo/democtl.sh status
./deploy/demo/democtl.sh credentials
./deploy/demo/democtl.sh stop
```

启动脚本会：

- 把 `原型/demo_projects/travel-guide-agent` 复制到 `deploy/state/workspace`，每次启动重置演示数据；
- 把演示专用 `HOME` 指向 `deploy/state/home`，避免读写真实的 `~/.devkit_v04_state.json`；
- 用 `env -i` 清空环境变量，避免把宿主机的 API Key 带进公网会话；
- 只监听 `127.0.0.1:3000`，由 Cloudflare Tunnel 对外提供 HTTPS；
- 使用随机 32 位口令、最多 4 个并发客户端；Cloudflare Tunnel 会改写 Host，ttyd 的 Origin 校验不适用，因此由 Basic Auth 作为访问边界；
- 在 `deploy/demo/demo_entry.py` 中禁用 `!bash` 前缀和外部编辑器，降低公网终端的命令执行风险。

### 访问异常排查

**页面能打开，但终端反复 `Connection Closed` / 重连失败**

ttyd 的 WebSocket 认证 token 在页面加载时获取，并且会缓存在浏览器里。更换口令后，旧页面会继续携带旧 token，ttyd 日志会显示：

```text
User code denied connection: protocol=tty
```

处理方式：

1. 关闭该域名的所有旧标签页；
2. 用无痕窗口打开主入口 <https://devkit.amstroy.com.co/>（或清除 `demo` / `devkit` 站点的 Cookie 与 Basic Auth 缓存）；
3. 使用 `./deploy/demo/democtl.sh credentials` 输出的当前用户名和口令。

**终端偶发 `Reconnecting`**

公网到 Cloudflare 边缘的网络抖动会导致 WebSocket 重连；ttyd 已把 ping 间隔放宽到 30 秒，重连时应用会重新启动。如果仍然频繁发生，可把 `deploy/state/cloudflared.yml` 的 `protocol` 改为 `http2` 后重启：

```bash
# 在文件顶层加入：
# protocol: http2
./deploy/demo/democtl.sh restart
```

### 注意

- 终端演示依赖本机持续开机、联网，且 `ttyd` 与 `cloudflared` 进程保持运行。合盖或休眠会导致 `devkit.amstroy.com.co` 与 `demo.amstroy.com.co` 不可用。
- `democtl.sh` 启动时会运行 `caffeinate -is`，在演示进程存活期间阻止空闲休眠；合盖仍可能休眠。
- Cloudflare Tunnel 提供 TLS，但 Basic 口令仍是访问边界；不要把口令公开在文档或仓库中。
- 如需长期无人值守，可安装 LaunchAgent：

  ```bash
  ./deploy/demo/install-launchd.sh
  ./deploy/demo/install-launchd.sh uninstall
  ```

  同时在系统设置中关闭自动休眠。
- 日志位于 `deploy/state/ttyd.log`、`deploy/state/tunnel.log`。

## 生成物与 Git

以下目录已加入 `.gitignore`，不提交：

- `deploy/.venv/`
- `deploy/.build/`
- `deploy/dist/`
- `deploy/state/`
