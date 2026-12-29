# Sisu Brief

SisuMind 的多频道资讯采集器 · v0.7.2

| 频道 | 内容 | 摘要语言 |
| --- | --- | --- |
| economy | 中美欧经济数据发布、央行公告及财经新闻 | 中文、英文 |
| finland | Yle 芬兰语头条、最新消息和英文新闻（含国际报道） | 中文、英文、芬兰语 |
| kuopio | Kuopio 市政府公告 | 中文、英文、芬兰语 |

当前版本采集 RSS / Atom，按发布时间过滤、合并重复链接或相同标题，保留来源并检查订阅源健康状态。Actions 使用 Ollama 本地 Qwen3 4B，每频道最多两批、每批三条，按批合并同事件并评分。可用仓库变量 DISABLE_AI=true 停用。本地先 ollama pull qwen3:4b-instruct，启动 Ollama，设置 BRIEF_MODEL=qwen3:4b-instruct 后调用。

## 运行

使用 Python 3.12，在项目目录执行

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python brief.py --scheduled
python brief.py --channel finland
```

默认所有频道，未加 --scheduled 时回看最近 24 小时。定时模式取最近已到的北京时间 07:00，左开右闭，统一输出 UTC。国家统计局无时区的日期按北京时间解析。短列表源可能漏掉早前报道，模型仅在同批次内合并跨语言报道，未做跨日补采。

## 自动运行与输出

[GitHub Actions](https://github.com/SisuMind/sisu-brief/actions/workflows/daily.yml) 在 main 推送和每天 UTC 23:00（北京时间次日 07:00）触发，也可手动输入频道名或 all。实际启动时间可能延后。各频道独立运行，构件保留 30 天。

- 本地 output/local/频道/brief.json 含标题、时间、摘录及来源。health.json 记录源状态、最新时间、窗口内数量和无效数（含截止时间后的条目）。超过 60 天无更新标记 stale，频道没有健康源时运行失败。
- Actions 使用 --public，导出 AI 摘要及 output/public 下的链接、时间、频道和健康元数据，省略标题、摘录和错误详情。
- 添加频道时在 channels 下新增英文短名目录，参考现有 config.yaml、sources.yaml 和 prompt.md。工作流自动发现目录。languages、limit 和提示词供可选的 enrich(items, config, prompt) 回调使用，不限制原始采集条数。

## 许可

原创代码使用 [MIT](LICENSE)。第三方新闻、数据及商标的权利归各自权利人，使用时请核对来源条款。

## Web

运行 python brief.py --public --scheduled 后运行 python build.py。可直接打开 output/site/index.html。每次构建也会生成 website 构件。仓库 Settings → Pages → Source 选择 GitHub Actions 后，完整成功的 main 构建可自动部署。

经济频道显示欧洲央行 EUR/CNY、EUR/USD 参考汇率和美国劳工统计局未季调 CPI-U 指数。标注的是最近两次有效观测的相对变化，非同比。数据为构建时抓取，可能滞后。

## Finnish Learn

芬兰语摘要支持系统语音慢读、中英文对照和词卡。构建时使用 SisuMind/finnish-learn 固定版本的词库和 MIT 声明，仅匹配完整词形，不猜测变格。未读取或修改学习进度。本地可把该项目克隆至 finnish-learn 子目录。

## 个性化订阅

[在线阅读](https://sisumind.github.io/sisu-brief/) · [经济 RSS](https://sisumind.github.io/sisu-brief/economy-zh.xml) · [芬兰 RSS](https://sisumind.github.io/sisu-brief/finland-zh.xml) · [库奥皮奥 RSS](https://sisumind.github.io/sisu-brief/kuopio-zh.xml)

切换频道和语言后点击 RSS 获取对应链接。浏览器只在本机记住最近的频道、语言和重点筛选。经济频道无芬兰语时回退至英文。没有摘要时订阅源列出原文链接。

私人邮件默认关闭。仅支持单一收件地址，只有每日定时任务首次成功构建时才投递，手动执行和重跑均不投递。请在 Settings → Secrets and variables → Actions 配置，切勿把地址、密码或订阅者名单提交到仓库。

| 类型 | 键 | 内容 |
| --- | --- | --- |
| Secrets | SMTP_HOST、SMTP_USER、SMTP_PASSWORD | SMTP over TLS，端口 465，使用专用应用密码 |
| Secrets | MAIL_FROM、MAIL_TO | 单一发信和收信地址 |
| Variables | MAIL_CHANNELS | 默认全部，可填 economy,finland |
| Variables | MAIL_LANGUAGES | 默认 zh,en，可包含 fi，逗号分隔不加空格 |
| Variables | MAIL_MIN_SCORE | 默认 0，可选 70 只收重点，无匹配则不发 |
| Variables | MAIL_ENABLED | 确认收件地址和授权后设为 true 启用，删除即可停用 |

每频道每语言最多六条，模型不可用且阈值为零时按链接降级。模型输出可能含错误，阅读重要信息请核对原始来源。

## 更正

reviews/YYYY-MM-DD.json 使用北京时间的期号及完整来源链接定位修订稿。只有当日精选中匹配的条目才会替换，仍由采集器提供引用和时间。页面标记已修订。金额校验比较中英文同时明确写出的部分人民币单位，无法保证所有数字和译文正确。
