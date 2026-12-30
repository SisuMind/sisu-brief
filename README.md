# Sisu Brief · 今日简报

SisuMind 的多语种静态简报。首页聚合最近 24 小时的内容，按原文发布时间从新到旧排列。重点分数只用于筛选。标题和 AI 摘要独立展示，每条注明时间、机构和直达原文的链接。

**v0.14.0** · [新闻质量与来源路线图](CONTENT_ROADMAP.md) · [产品定位与设计](DESIGN.md) · [更新交互与维护检查](DESIGN.md#更新如何交给读者决定)

**发布前请阅读 [来源政策和发布核查](PUBLISHING.md)。** 工作流限定在公开仓库 SisuMind/sisu-brief 中。

| 频道 | 来源和处理 | 简报语言 |
| --- | --- | --- |
| 全球经济 | 国家统计局最新发布、美联储、BLS、BEA、欧洲央行 | 中文、英文 |
| 芬兰 | 芬兰统计局、赫尔辛基市的开放文本 | 中文、英文、芬兰语 |
| 库奥皮奥 | 市政府公告暂时仅列机构、时间和链接，未送入模型 | 原文链接 |

[本轮质量报告](https://sisumind.org/sisu-brief/quality.json) · [来源处理清单](sources.json)

在线芬兰版块另列 Kela、Suomi.fi、Vero 近期公告。Migri 与 Studyinfo 只提供官方入口。公告标签来自标题明确措辞，具体适用范围和现行状态请查原文。

免费无广告网页另设 Yle 原文标题区。标题直达原文，不进模型、归档、邮件或自有 RSS。接入广告前需停用或取得相应许可。原来采用的部分商业媒体已经移出默认采集。

## 本地运行

使用 Python 3.12。若要生成新摘要，先运行本地 Ollama，拉取 qwen3:4b-instruct，再设置环境变量 BRIEF_MODEL=qwen3:4b-instruct。未设置模型时仍可采集、复用之前的摘要并展示原文链接。

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python brief.py --scheduled --public
python build.py
```

在浏览器打开 output/site/index.html。可以单独运行 python brief.py --channel finland 检查本地采集结果。不要把不同批次的公开频道文件混合构建。

- 按实际开始采集时间向前取 24 小时，左开右闭。数据存 UTC，展示和日历均为北京时间。国家统计局无时区时间按北京时间解析。芬兰统计局使用原始发布页的完整时间。
- --scheduled 从 output/site/archive.json 复用有效摘要。按规范化的原文链接和输入指纹识别新增与更正。每个频道每轮最多处理 6 条待办，较新的优先。超过上限的条目在后续轮次仍可见时补处理。未发布前已从短订阅源移除的内容可能漏采。
- --public 只在 output/public 中导出摘要、时间、引用和状态等字段。原文摘录限于本机或当前构建，不能发布 output/local。运行 python build.py 时单独取 Yle 直链标题。可用 DISABLE_YLE=true 关闭。
- 归档按发布日期和原文链接合并，保留最近 90 个有记录的日期。旧期号迁移时会过滤不在当前摘要来源范围的历史稿。跨频道搜索和收藏也按原文时间倒序。收藏和偏好只保存在浏览器。
- 模型不可用或校验失败时显示原文入口。单个来源故障保留其他来源和有效缓存。所有频道均无健康源时停止发布。经济指标每 6 小时检查一次并标注取数时间，失败时保留上次成功数据。图表百分比表示最近两次有效观测的相对变化。
- 芬兰语摘要支持慢读、译文和词卡，构建可使用固定版本的 SisuMind/finnish-learn 词表及 MIT 声明。只匹配完整词形，不读取用户的学习记录。

## 政策追踪

在「全部」「芬兰」或「芬兰生活」的政策追踪区展开时间线，查看各次公告的日期、阶段和原文。点「追踪更新」后，变化会显示在页面更新提示和「我的关注」。读完可点击「标为已阅」，或在阅读设置中清除全部事件追踪。追踪仅保存在当前浏览器，关闭应用后不发送系统通知。

首批专题包括芬兰 2027 年税卡有效起日和学生福利改革。倒计时使用芬兰日历日，不推断法律状态或个人资格。普通公告只在入选期间检查更新。若资料无法核实，以官方最新原文为准。

## 个性化阅读

进入[阅读设置](https://sisumind.org/sisu-brief/#settings)，勾选感兴趣的主题，填写关注词和屏蔽词，用上下箭头调整导航顺序。保存后打开「我的关注」查看匹配结果。原有时间流仍由新到旧排列。

「芬兰生活」集中展示居民相关的简报、公共服务公告和本地施工信息。移民和升学可从公告栏前往 Migri 和 Studyinfo。公告和施工只在联网时展示。两个新增频道均由页面筛选现有来源，不另发订阅或邮件。

导出 JSON 仅包含主题、关键词和频道顺序。导入后检查预览并保存，取消可丢弃本次修改。已读、收藏、语言和主题明暗留在当前浏览器。

## 阅读体验

- 「今日重点」按影响评分精选最多 5 条达标摘要，点击跳到正文。下方新闻仍按最新在前排列。
- 点击「未读」或打开原文可以标为已读，再点「已读」可撤销。只看未读可与频道、重点、搜索和收藏筛选叠加。「回到最新」清除阅读筛选。
- 顶栏圆形按钮依次切换跟随系统、深色、浅色。主题和阅读记录保存在本机浏览器。
- 新版弹窗区分新增新闻、新增公告和公告修订。手动更新保留筛选条件并尽量回到原文位置。

## 定时更新与费用

[Actions 工作流](.github/workflows/daily.yml) 在每小时第 7 分钟排程，计划每天 24 次。页面显示实际检查时间。在线页面会检查轻量的 version.json，内容变动时弹出提示。读者可选择「立即更新」或「稍后再看」，稍后可通过右下角悬浮按钮手动刷新。仅检查时间变化不会弹窗。手动运行可选单一频道或 all。只有 main 的完整构建可以部署到 Pages。

Pages 使用 GitHub Actions。主仓库默认启用发布，将 Actions 仓库变量 BRIEF_PUBLISH 设为 false 可暂停后续定时运行和部署。删除该变量后恢复。已经上线的站点仍可访问。DISABLE_AI=true 停止生成新摘要，已经通过校验的缓存仍然保留。关闭 AI 后如需撤稿，还要处理归档。

- 单个标准 Ubuntu 构建按需启动一次 Ollama 容器。没有新增待处理条目时不拉模型。无需长驻服务器、数据库或付费模型密钥。工作流对私有仓库跳过运行，定时构件保留 1 天。
- [公开仓库的标准运行器免费](https://docs.github.com/en/billing/concepts/product-billing/github-actions)，仍须遵守[资源和用途条款](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features)、[Pages 限制](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)及账号存储预算。请监测流量和使用量。这里的零服务器成本不包括域名和内容授权。
- [定时事件](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)在高峰期可能延迟或丢失。公开仓库长期无活动（60 天）会自动停用定时工作流。若长时间未更新，检查 Actions 状态、来源和部署记录。

## 安装与离线阅读

在 HTTPS 或 localhost 下访问站点。支持安装提示的浏览器会显示「安装简报」，也可用浏览器菜单安装。iPhone 使用 Safari 的分享菜单添加到主屏幕。直接打开本地 HTML 仅可预览。

首次访问完成缓存后，断网重开可阅读最近一次成功保存的简报及归档。缓存只作用于项目路径。原文和 Yle 标题区仅在线可用。恢复网络后可点击重新连接。打开页面期间每 15 分钟检查版本号，后台内容按小时构建。

## 订阅

按频道和语言提供八个 RSS 文件，经济频道缺少芬兰语时回退英文。私人邮件默认关闭，仅在北京时间每日 07:07 对应的排程首次运行成功时尝试发送一次，手动运行和重跑均不投递。地址和密码只放在仓库 Secrets。

| 类型 | 键 | 内容 |
| --- | --- | --- |
| Secrets | SMTP_HOST、SMTP_USER、SMTP_PASSWORD | SMTP over TLS，端口 465，使用专用应用密码 |
| Secrets | MAIL_FROM、MAIL_TO | 单一发信和收信地址 |
| Variables | MAIL_CHANNELS | 默认全部，可填 economy,finland |
| Variables | MAIL_LANGUAGES | 默认 zh,en，可包含 fi，逗号分隔不加空格 |
| Variables | MAIL_MIN_SCORE | 默认 0，可选 70 只收重点，无匹配则不发 |
| Variables | MAIL_ENABLED | 确认收件地址和授权后设为 true 启用，删除即可停用 |

每频道每语言最多六条。无摘要且阈值为零时只列链接。

## 更正及许可

reviews/YYYY-MM-DD.json 使用北京时间日期和完整来源链接。新稿在每种语言下填写 title 与 summary，并保留 score。旧稿兼容 summary 与 analysis。摘要优先补充时间、影响对象、比较基准或生效条件，区分预测、提案和已确认的事实。系统会过滤部分照搬原句的输出，检查可识别的百分比、百分点和跨语言数字差异，失败时保留原文入口。自动检查无法判断全部语义、正负方向或数字归属，重要信息仍需核对原文。

原创代码使用 [MIT](LICENSE)。第三方内容及商标权利归相应权利人。
