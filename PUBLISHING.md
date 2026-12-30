# Sisu Brief 发布前核查

评估日期为 2026 年 12 月 30 日。假定读者包括中国大陆、芬兰及其他地区，当前免费无广告，将来可能接入广告。以下为根据公开规则作出的产品风险评估，不能替代针对运营主体和各地业务的法律意见。

## 发布判断

可以本地开发、测试和审阅。暂不扩大公开发布。尚未确认运营主体和运营地、中国大陆互联网新闻许可及其业务范围，也未确认所有来源的自动摘要、翻译、归档和再分发授权。现有线上版本也要核查，尤其是对商业媒体和 Yle 的自动处理。切换本地分支不会停止现网定时任务。

### 在线参考资料

[四个来源的现行范围和条款](CONTENT_ROADMAP.md)仅涉及官方标题直链和结构化数据，未扩大 AI 摘要、归档或订阅授权。正式站已运行，前述许可问题仍待运营方确认。

### 中国大陆

- [《互联网新闻信息服务管理规定》第 2、5、15 条](https://www.cac.gov.cn/2017-05/02/c_1120902760.htm)覆盖境内向公众提供的互联网新闻信息服务，经济等公共事务在范围内。是否属于境内提供，需要结合主体、运营及实际服务方式判断。免费、海外托管、附原文链接均不能单独证明豁免。
- [许可管理实施细则第 3 条](https://www.cac.gov.cn/2017-05/22/c_1121015789.htm)将选编其他主体已经发布的新闻再发布纳入转载服务定义。AI 拟题、编译和摘要还需要检查是否涉及采编发布。若适用，先核实许可服务类别、[最新稿源范围](https://www.cac.gov.cn/2026-12/09/c_1798575513734121.htm)、编辑审核和原作者、原标题、编辑真实姓名等标注要求。国外机构的开放许可不能替代稿源资格。当前模板没有自动补齐这些要素。
- [《著作权法》第 5、24 条](https://ipc.court.gov.cn/zh-cn/news/view-6244.html)区分单纯事实消息和受保护的表达。即使事实可以独立表述，也应核对具体标题、选编、翻译及访问条款。
- 结合具体服务形态核对[《生成式人工智能服务管理暂行办法》](https://www.cac.gov.cn/2023-07/13/c_1690898327029107.htm)和[《人工智能生成合成内容标识办法》](https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm)。页面和订阅提供可见 AI 提示。HTML 的 data 属性只用作页面语义，不能视为已满足文件元数据、平台声明和隐式标识的所有要求。

### 芬兰及欧盟

- [欧盟数字单一市场版权指令第 4、15 条](https://eur-lex.europa.eu/eli/dir/2019/790/oj/eng)分别涉及文本与数据挖掘保留权利和新闻出版者权利。超链接的例外不能扩大解释为全文采集、机器改写或系统性归档授权。还须检查[芬兰版权法](https://www.finlex.fi/fi/lainsaadanto/1961/404)、数据库权和来源协议。
- 面向公众提供公共利益信息的 AI 文本，应按[欧盟 AI 法案第 50 条](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50)核实角色和透明度义务。页面逐条提示，RSS 与邮件正文也标明 AI。模型校验不等于人工编辑。若在芬兰运营定期网络出版物，应依据[芬兰大众传播言论自由法](https://www.finlex.fi/fi/lainsaadanto/2003/460)核实适用范围、责任编辑、出版者信息、记录留存及更正渠道。
- 暂不使用追踪、广告脚本或用户账号。语言、频道、筛选、已读、收藏和关注偏好存于本机。偏好 JSON 明文包含个人关键词，仅由读者手动导出。页面托管方和外链目标仍会处理网络请求。接入广告前应复核[芬兰通信监管机构的 Cookie 指引](https://www.traficom.fi/files/media/file/Guidance_on_the_use_of_web_cookies_for_the_service_providers.pdf)，评估 GDPR、非必要追踪同意、撤回机制、隐私说明和跨境传输。其他投放地区需分别评估。

## 事件资料

v0.14.0 的 event_fact 只用于指定资料上的事实字段核对、来源链接与结构化修订记录。来源原文不进入模型、新闻归档、订阅或离线副本。每个新增专题都需核对具体资料的使用条件、事实范围和截止时间。发布前对照 [Kela 使用条款](https://www.kela.fi/about-this-website)和 [Vero 资料使用说明](https://www.vero.fi/en/About-us/contact-us/efil/information-about-vero.fi-and-using-its-content)。普通 Vero 新闻仍按 RSS 标题规则处理。

## 来源处理

v0.11.0 使用 [sources.json](sources.json) 声明来源、地址、处理方式和复核参考页。清单记录当前工程范围，不证明法律许可。增加新闻源需同步核对频道和清单。未登记来源或更换常规地址会中止发布。

- digest 可用于模型、摘要归档及订阅。links 只输出来源、发布时间和链接。两种均需匹配预定频道。
- notice 允许在线标题和正文变更检测。headline 仅在线展示 Yle 原标题。rss_title 仅对官方 RSS 标题提取日期与标签。data 是在线结构化资料。indicator 为指标缓存。directory 仅提供直达入口。
- [Vero 使用说明](https://www.vero.fi/en/About-us/contact-us/efil/information-about-vero.fi-and-using-its-content)允许自动获取和外部展示，注意个别例外，避免暗示背书。仅从[英文新闻 RSS](https://www.vero.fi/api/rss/news/en)读取标题、日期和原始链接。禁止将标签用于个税判断。
- [Migri](https://migri.fi/en/rss-feeds) 与 [Studyinfo](https://opintopolku.fi/konfo/en/) 暂不自动采集。扩大范围前先核对证书、授权和接口。


| 来源 | 当前代码的处理 | 对外发布前还要核对 |
| --- | --- | --- |
| [芬兰统计局](https://stat.fi/en/about-us/get-to-know-statistics-finland/legislation/terms-of-use)、[赫尔辛基市](https://www.hel.fi/en/decision-making/about) | 用开放文本生成独立标题和短摘要，注明机构、原文、AI 改写及 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 保留署名、许可和改动说明，排除第三方素材、图片和特殊声明 |
| [国家统计局](https://www.stats.gov.cn/wzgl/202302/t20230217_1912857.html) | 仅用最新发布目录，标明引自国家统计局网站及域名，跳过可识别的作者字段和限制性文本 | 只按免费公共信息用途评估。自动筛查未必能识别署名、转载或禁止引用的材料，需人工确认。广告上线前重审 |
| [美联储](https://www.federalreserve.gov/disclaimer.htm)、[BLS](https://www.bls.gov/opub/copyright-information.htm)、[BEA](https://www.bea.gov/help/faq/147) | 机构信息的事实摘要，附来源 | 核查特殊权利及第三方内容，不用标志或暗示背书 |
| [欧洲央行](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html) | 仅使用新闻稿及参考汇率，列出来源、AI 整理或计算的相对变化 | 保持准确，排除署名论文及其他例外 |
| [Yle RSS](https://yle.fi/a/20-10008922) | 免费无广告页面单独展示原始标题，标题直达 Yle。排除图片、摘要、翻译、归档、自有 RSS 和邮件 | 接入广告、营销或付费功能前停用并清理旧页面和构件，或另获许可。可设置 DISABLE_YLE=true |
| [库奥皮奥市](https://www.kuopio.fi/feed/) | 仅列发布时间、发布机构和链接 | 未核实新闻正文的自动改写和再分发许可。取得相应依据后才调整 links_only |
| [The Guardian](https://www.theguardian.com/help/terms-of-service)、BBC Business、Bloomberg、中新网及统计局署名解读 | 从默认采集移除，不把相关旧稿重新打包 | The Guardian 有自动提取和 AI 使用限制。其余来源未核实所需权利，逐一取得依据再接入 |

## 开放发布之前

1. 确认运营主体、主要服务地区及许可。对每个地区决定稿源、允许的处理方式、署名、编辑责任与纠错机制。一个全球可读的静态页面无法实现可靠的地区隔离。
2. 用实际运行环境测试来源条款、技术可用性、语言质量、数字和日期。审核归档迁移，保留合法需要保留的旧版备份。旧网页、公开仓库历史和已有 Actions 构件不会被本次代码自动清理。
3. 仅在核查通过后启用发布。遇到争议时先停更，单独处理已上线的站点、归档、订阅和构件。停更不会撤回旧页面或已发送邮件。
4. 引入广告前重新核查所有来源和 [GitHub Pages 使用限制](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)。当前免费配置未包含商业化承诺。
