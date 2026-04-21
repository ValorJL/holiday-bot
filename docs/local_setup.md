# 本地启动流程

部署到服务器之前，先在本机跑通，分四个阶段，每个阶段都有明确的成功标志。

---

## 前置条件

```bash
python3 --version   # 需要 3.9 或以上
```

如果版本不够：

- macOS：`brew install python@3.11`
- Windows：去 python.org 下载 3.11 安装包

---

## 第一步：安装依赖

```bash
cd bot_v2

# 创建虚拟环境（推荐，避免污染系统 Python）
python3 -m venv venv

# 激活虚拟环境
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate           # Windows

# 安装依赖
pip install -r requirements.txt
```

**成功标志：** 安装过程无报错，`pip list` 能看到 `langchain`、`httpx`、`langgraph` 等包。

---

## 第二步：配置 .env

```bash
cp .env.example .env
```

用文本编辑器打开 `.env`，填入：

```env
DEEPSEEK_API_KEY=你的新DeepSeek_API_Key
SERVERCHAN_KEY=你的Server酱_SendKey
MY_WECHAT_ID=           # 先留空
```

安装依赖：
pip install tzdata

---

## 第三步：运行单元测试

在激活虚拟环境的前提下运行：

```bash
pip install pytest
python -m pytest test_bot.py -v
```

不依赖微信和 DeepSeek，几秒内完成。

**成功标志：** 所有测试显示 `PASSED`，无 `FAILED`。

如果有测试失败，根据错误信息排查，不要继续下一步。

---

## 第四步：测试 AI 配文生成

这一步会真实调用 DeepSeek API，消耗少量 token，耗时约 30-60 秒。

```bash
python -c "
from commands import handle
print('=== 测试节日配文 ===')
print(handle('节日 4.4'))
"
```

**成功标志：** 打印出完整配文，包含开头「无趣的生活需要仪式感和盼头」、正文建议、标签、结尾短句。

---

## 第五步：测试 Server酱推送

```bash
python -c "
from scheduler import _push
_push('测试推送', '主人，这是一条本地测试消息，如果收到说明 Server酱配置正确。')
"
```

**成功标志：** 命令行打印「Server酱推送成功」，手机微信服务通知里收到消息。

如果没收到：检查「方糖」公众号是否已关注，以及 `.env` 里的 `SERVERCHAN_KEY` 是否正确。

---

## 第六步：本地完整运行（接入微信）

```bash
python bot.py
```

终端显示二维码，用手机微信扫码。扫码后：

1. 清除旧游标（确保能收到消息）：

```cmd
python -c "import session; session.save_cursor(''); import json; d=session._load(); d.pop('user_id', None); open('session.json','w').write(json.dumps(d, ensure_ascii=False, indent=2))"
```

2. 重新运行 bot：

```cmd
   python bot.py
```

3. 在微信里找到「微信ClawBot」联系人，发送 `help`
4. Bot 应回复命令列表

确认功能正常后，找到自己的微信 user_id：

```bash
cat session.json
# 找到 "user_id" 字段，格式类似 abc123@im.wechat
```

把这个值填入 `.env` 的 `MY_WECHAT_ID`，然后 `Ctrl+C` 停止。

**成功标志：** 所有命令正常响应，`session.json` 里有 `user_id` 和 `credentials` 字段。

---

## 第七步：确认可以上服务器

全部通过后，把以下文件上传到服务器（**不要上传 `.env` 和 `session.json`**，服务器上单独创建）：

```
bot_v2/
├── bot.py
├── ilink.py
├── commands.py
├── scheduler.py
├── session.py
├── pipeline.py
├── agents.py
├── graph.py
├── prompts.py
├── data_loader.py
├── config.py
├── data_2026.json
├── requirements.txt
└── .env.example        # 仅作参考，服务器上不用这个
```

然后按 `deploy.md` 继续。
