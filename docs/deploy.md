# 服务器部署指南

本地测试通过后（见 `local_setup.md`），按以下步骤部署到服务器。

---

## 一、购买服务器

创建时选择：

- **镜像**：基于操作系统镜像 → Ubuntu 22.04
- **地区**：境外（香港、新加坡）或国内均可

创建完成后记下服务器的**公网 IP 地址**。

---

## 二、连接服务器

```bash
# 替换为你的服务器 IP
ssh ubuntu@你的服务器IP
```

首次连接会提示确认指纹，输入 `yes` 回车。

---

## 三、安装 Python 环境

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install python3 python3-pip python3-venv -y

# 确认版本
python3 --version   # 需要 3.9+
```

---

## 四、上传项目文件

在**本地终端**（不是服务器）执行：

```bash
# 先在服务器上创建目录
ssh ubuntu@你的服务器IP "mkdir ~/holiday_bot"

# 把项目上传（替换路径和 IP）
scp -r /本地/bot_v2/* ubuntu@你的服务器IP:~/holiday_bot/
```

**不要上传的文件**：

- `.env`（服务器上单独创建）
- `session.json`（首次运行自动生成）
- `venv/`（服务器上重新创建）
- `test_bot.py`（不需要在服务器跑）

---

## 五、安装依赖

在服务器上执行：

```bash
cd ~/holiday_bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## 六、配置 .env

```bash
nano .env
```

填入（使用重新生成的新 key）：

```env
DEEPSEEK_API_KEY=你的新DeepSeek_API_Key
SERVERCHAN_KEY=你的Server酱_SendKey
MY_WECHAT_ID=           # 先留空，下一步填
```

保存退出：`Ctrl+X` → `Y` → 回车。

---

## 七、首次登录微信

```bash
cd ~/holiday_bot
source venv/bin/activate
python3 bot.py
```

终端显示二维码，手机微信扫码。扫码成功后：

1. 清除旧游标（确保能收到消息）：

```cmd
   python -c "import session; session.save_cursor('')"
```

2. 重新运行 bot：

```cmd
   python bot.py
```

1. 在微信里找到「微信ClawBot」联系人，发送 `help`
2. Bot 回复命令列表，说明连接正常
3. 另开一个终端查看自己的微信 ID：

```bash
cat ~/holiday_bot/session.json
# 找到 "user_id" 字段，格式类似 abc123@im.wechat
```

4. 把 user_id 填入 `.env` 的 `MY_WECHAT_ID`，保存
5. `Ctrl+C` 停止当前进程

---

## 八、设置开机自启

```bash
sudo nano /etc/systemd/system/holiday-bot.service
```

填入以下内容（`ubuntu` 替换为实际用户名，可用 `whoami` 查看）：

```ini
[Unit]
Description=值得庆祝的日子 Bot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/holiday_bot
ExecStart=/home/ubuntu/holiday_bot/venv/bin/python3 bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

保存退出后启动：

```bash
sudo systemctl daemon-reload
sudo systemctl enable holiday-bot
sudo systemctl start holiday-bot

# 确认运行状态（看到 active (running) 即正常）
sudo systemctl status holiday-bot
```

---

## 九、验证部署成功

```bash
tail -f ~/holiday_bot/bot.log
```

日志里应能看到：

```
=== 值得庆祝的日子 Bot 启动 ===
使用已保存的登录凭证
定时任务启动，每日 20:00 执行
开始监听消息...
```

在微信里再发一次 `help`，Bot 正常回复即部署成功。

---

## 十、日常运维

# 查看日志

sudo journalctl -u holiday-bot -f

**重启 Bot：**

```bash
sudo systemctl restart holiday-bot
```

**手动测试 Server酱推送：**

```bash
cd ~/holiday_bot && source venv/bin/activate
python3 -c "from scheduler import _push; _push('测试', '主人，测试消息。')"
```

**需要重新扫码时：**

```bash
sudo systemctl stop holiday-bot
cd ~/holiday_bot && source venv/bin/activate
python3 -c "import session; session.clear_credentials()"
python3 bot.py          # 扫码后 Ctrl+C
sudo systemctl start holiday-bot
```

---

## 十一、每年更新节日数据

每年 12月30日 Bot 会通过 Server酱 提醒你。

```bash
# 本地执行：上传新年数据
scp data_2027.json ubuntu@你的服务器IP:~/holiday_bot/data_2026.json

# 服务器上执行：修改年份
nano ~/holiday_bot/config.py
# 将 YEAR = 2026 改为 YEAR = 2027

sudo systemctl restart holiday-bot
```

---

## 十二、命令速查

| 发送               | 效果                |
| ------------------ | ------------------- |
| `help`             | 查看所有命令        |
| `list`             | 全年节日列表        |
| `list 3`           | 3月节日列表         |
| `月历 3`           | 生成3月月历配文     |
| `节日 4.20`        | 生成4月20日节日配文 |
| `1`                | 取明天的配文        |
| `add 4.20 谷雨`    | 添加自定义节日      |
| `delete 4.20 谷雨` | 删除自定义节日      |

重新生成：重新发送原命令即可。
