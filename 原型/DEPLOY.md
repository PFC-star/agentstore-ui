# DevKit 部署

## 本机 / 局域网

```bash
./serve.sh
```

终端原型固定监听 `0.0.0.0:3000`，教程网页固定监听 `0.0.0.0:3001`。本机访问 `http://127.0.0.1:3000` / `http://127.0.0.1:3001`，同一局域网可使用本机地址（例如 `http://192.168.1.4:3000` / `http://192.168.1.4:3001`）。

如果 `3000` 已被公网演示占用，`serve.sh` 会跳过本地 ttyd，只启动教程站；公网演示由 `deploy/demo/democtl.sh` 独立管理。

更新源码后执行：

```bash
./serve.sh update
```

`update` 会重启 ttyd，重新加载当前源码，端口和访问地址不变。`./serve.sh status` 查看状态，`./serve.sh stop` 停止服务。

## 已配置的公网演示

仓库里已有命名隧道配置时，使用：

```bash
./deploy/demo/democtl.sh restart
./deploy/demo/democtl.sh status
./deploy/demo/democtl.sh credentials
```

当前固定域名：`https://demo.amstroy.com.co/`。它使用 `deploy/state/credentials.env` 中的 Basic Auth 口令，并把 `原型/demo_projects/travel-guide-agent` 复制到隔离的 `deploy/state/workspace` 后运行。

## 固定公网地址（另一个 Tunnel）

稳定公网地址不能由 localtunnel 或 Cloudflare Quick Tunnel 保证。本脚本支持 Cloudflare Named Tunnel：将 Cloudflare 控制台生成的 Tunnel token 设置为 `CLOUDFLARE_TUNNEL_TOKEN`，并在 Cloudflare 控制台将固定域名路由到本机 `http://127.0.0.1:3000`：

```bash
export CLOUDFLARE_TUNNEL_TOKEN='由 Cloudflare 生成的 token'
./serve.sh update
```

之后域名由 Named Tunnel 固定，源码更新只执行 `./serve.sh update`，不需要更换链接。若需要公网同时访问终端和教程，建议在 Tunnel 配置中分别将两个 hostname 路由到 `http://127.0.0.1:3000` 与 `http://127.0.0.1:3001`。
