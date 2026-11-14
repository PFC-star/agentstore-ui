安装教程：


curl -fsSLO https://amstroy.com.co/download/trismind_devkit-0.6.2-py3-none-any.whl
uv tool install ./trismind_devkit-0.6.2-py3-none-any.whl
trismind --version

输出应为：

TrisMind DevKit   0.6.2
Agent Core        0.6.2

启动 Demo：

mkdir -p ~/agents/travel-demo && cd ~/agents/travel-demo
trismind demo
