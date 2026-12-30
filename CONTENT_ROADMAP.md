# Sisu Brief 新闻质量改进建议

2026 年 12 月 30 日 · 供选题和工程评审

## v0.14.0 首批事件

- 税卡专题只比较 [Kela 公告](https://www.kela.fi/news/taxation-of-kela-benefits-in-2027-request-a-new-tax-card-if-necessary)和 [Vero 年度指南](https://www.vero.fi/en/individuals/tax-cards-and-tax-returns/tax_card/tax-card-at-the-turn-of-the-year/)中的 2027 年税卡起始日，不延伸至个人税率。
- 学生福利专题只比较 Kela [12 月 14 日公告](https://www.kela.fi/news/changes-to-kela-benefits-in-2027)和[12 月 17 日公告](https://www.kela.fi/news/changes-to-kela-benefits-in-2027-1)中同一学生福利法案的提案与议会通过阶段。多数条款、监护人补助与利息补助分列。来源发生冲突、缺失或改版时保留核查入口。两篇不算独立来源。
- 旧版方案与当前实现有差异时，以 [设计文档](DESIGN.md) 和 sources.json 为准。后续可增加具体法案编号，仍需逐案审阅。

## v0.11.0 本轮质量检查

每次生成 quality.json 和 GitHub Actions 摘要。常规来源正常率使用状态为 ok 的数量除以全部常规源。重复率以最近 24 小时去重前的采集数为分母。新摘要通过率只统计实际送入模型的条目，包含复写后通过的结果。没有样本时为 null。仅链接条目包括主动限制、模型未处理和拒绝的情况。首轮拒绝原因与复写次数分别记录。每频道每轮最多额外复写一条，复写稿仍需通过全部校验。

BLS RSS 返回 403 或 429 后保留官方入口，下一轮从上一份线上质量报告恢复 24 小时退避时间。指标 API 独立运行。报告仅反映本轮，不把没有新公告当成来源故障。Kela 和 Suomi.fi 可检查正文。Vero 只核对 RSS 标题，不计入正文检查数。受众和阶段标签仅基于可识别的英文标题，不跟随日期自动推断已生效。

## v0.10.0 实现

四个来源只在在线版相应频道出现，不进入模型、归档、离线版、邮件或自有 RSS。构建时单独获取，各自失败时只显示官方入口。权限或来源结构变化时，可从 core/official.py 的 groups 中移除相应源，并从页面移除相关署名和入口。

- [Kela 主页](https://www.kela.fi/main-page)和 [Suomi.fi 公告](https://www.suomi.fi/news)各选近 30 天最多三条带日期的英文标题，保留原文链接。相同标题不同 URL 分列，不推断修订或法律状态。版本超过一天隐藏标题。对所列公告执行下述变更检测。
- 施工只选主地点在 Kuopio、未结束且七天内已开始或将开始的计划。按修订时间倒序选四条，排除过期快照，页面在计划结束或简报超过三小时隐藏记录。仅供规划，实时情况请看官方地图。
- [Eurostat 月度失业率](https://ec.europa.eu/eurostat/databrowser/view/une_rt_m/default/table?lang=en)使用同一月份、总年龄、全部性别和季调口径。最近五期内找不到双方都有且无特殊标记的值时不展示数值。

## v0.10.0 日期与事实校验

- 每次构建只读取当前入选公告的官方页面，核对标题后在内存分析段落。只标出明确英文句式中的生效日、有效起日、停服区间。分别显示多个日期，可能遗漏跨句限定、提案状态或其他写法。不得据此认定整个政策已通过或自动判断个人资格。
- policy.json 保存网址、文本和日期列表的哈希值及检测元数据。上次见到后保留最多 30 天，不存正文。首次建立基线，随后同一链接内容变化时显示 UTC 检测日并触发手动更新提示。检测日可能晚于实际修订日。不同网址不推定为同一政策。页面不可核对时保留原始入口。
- 新生成的摘要按百分比数值与单位匹配，再核对附近可识别的涨跌方向和比较期，校验中英文大额人民币换算与来源是否一致。未通过时保留原始链接。规则不能验证所有指标归属、单位和上下文，既有历史归档未重新审校。
- 回归测试使用 python -m unittest -v，涉及正文识别时核对 Actions 中 Notices checked 数量，并复查在线版、离线版与订阅文件。

以下是继续扩大处理范围前的研究和验收计划。

## 优先做什么

建议用两周验证一个目标。读者看完一条简报，能准确复述“发生了什么、涉及谁、何时生效”，能一键找到官方出处。优先提升每条内容的可靠性和可用性。试验用本机非公开样稿，比较相同事件在当前流程与新流程中的结果，不混入生产 RSS、归档或公开 Actions 构件。

## 最值得修正的两种错误

**同一个标题，政策状态可能已经改变。** Kela 在 [12 月 14 日](https://www.kela.fi/news/changes-to-kela-benefits-in-2027)和 [12 月 17 日](https://www.kela.fi/news/changes-to-kela-benefits-in-2027-1)发布了同名文章。前者写的是学生福利法案获通过后的安排，后者确认议会已通过，而且不同条款有不同的生效日。两篇相隔三天，恰好会跨过当前 24 小时采集窗。

- 标题相同只生成待核对线索。原文 URL、原始发布日期、修订时间、法规名称、适用群体和生效日期共同判断是否属于同一事件。保存前后引用和状态变化，旧版明确标记有后续进展。
- 分开记录提议、议会通过、生效、修订、撤回。不能把所有条款压缩成一个生效日期。若状态或时间无法核实，保留官方链接。
- 新版本覆盖旧版本后，检查网页、RSS、归档和用户已保存的旧副本。书签现在存的是快照，建议联网后按原文链接提示更正。过期福利政策不在离线副本中作为当前指南展示。

**数字相同，含义仍可能颠倒。** 当前百分比集合检查能发现部分凭空新增的数字，无法可靠识别涨跌方向颠倒、同比和环比互换、预测与实际错配。为每个数字保留主体、指标、统计期、基期、调整方式、方向、数值、单位、修订状态和官方链接。先用结构化数据和确定性模板生成数字句，再让模型简化文字。三语分别回查事实字段，不可只比较译文之间是否一致。

## 来源选择与边界

| 优先级 | 可试验的内容 | 处理方式 |
| --- | --- | --- |
| 1 | [芬兰统计局](https://stat.fi/en/about-us/get-to-know-statistics-finland/legislation/terms-of-use)的物价、就业和经济产出 | 现有来源先做深。依据 [开放接口](https://stat.fi/en/services/statistical-data-services/open-data-and-interfaces)核实表格、统计期和更正。按 CC BY 4.0 标明署名、链接和修改 |
| 2 | [Suomi.fi](https://www.suomi.fi/instructions-and-support/general-information/guides) 的电子政务和公共服务变化 | 官网说明允许按 CC BY 4.0 使用文本。限定自有文本，排除图片和外链作品，核对具体页面、机器访问条件和权利例外 |
| 3 | [Kela](https://www.kela.fi/about-this-website) 的福利政策 | 使用条件包括注明出处并保持内容最新。先做链接及人工复核，具备持续追踪修订、标记过期、处理旧副本能力后再评估自动摘要 |
| 4 | [Fintraffic 交通数据](https://www.digitraffic.fi/en/road-traffic/)中的库奥皮奥计划施工 | 仅选带区域和有效期的计划性事件，超期自动下线。依据[许可条款](https://www.digitraffic.fi/en/terms-of-service/)注明 Fintraffic / digitraffic.fi、原始链接、许可与修改。每小时刷新不适合紧急预警 |
| 5 | [Eurostat](https://ec.europa.eu/eurostat/help/copyright-notice) 的芬兰与欧盟同口径数据 | 先核实每组数据权利例外。翻译、改编和计算要分别遵循变更说明、署名和免责声明要求。不要将新闻稿中的第三方图片或图表一并转载 |

[Kuopio 开放数据目录](https://www.kuopio.fi/kuopionkaupunki/digitalisaatio/avoin-data/)所列数据不能直接推定涵盖全站新闻。继续保留公告直链。[Yle RSS](https://yle.fi/a/20-10008922)维持免费无广告页面直链原始标题，排除 AI 改写及自有订阅分发。

## 样稿和验收

[Suomi.fi 原始公告](https://www.suomi.fi/news/in-future-messages-in-suomi-fi-messages-will-remain-in-the-service-for-five-years-save-important-messages-for-yourself) · 2026 年 11 月 12 日发布 · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · 以下为 AI 中文改写示例，供内部评审。

> **Suomi.fi 将从 2027 年 1 月 18 日起清理超过五年的来信**
>
> 如需长期保留重要信件，请在到期前下载或打印。收件箱会提示哪些信件即将到期。

建议取 30 个事件，覆盖真实更正、多日期、同名不同稿、单位换算、原文信息不足和来源失效。中文、英文、芬兰语分别核对。记录首轮通过数、人工修改原因和只保留链接的比例。验收底线为可追溯的原文链接及许可记录齐全，样本中关键数字、政策状态、适用对象和日期无已知错误。失败条目降级为链接，错误加入回归测试。样本结果不等于全部上线内容的正确率。

## 上线边界

开放许可解决特定素材的再利用问题。对中国大陆业务，还需结合运营主体、提供服务的地点和方式核实[新闻服务许可及稿源要求](https://www.cac.gov.cn/2017-05/02/c_1120902760.htm)、[采编和转载定义](https://www.cac.gov.cn/2017-05/22/c_1121015789.htm)及[生成合成内容标识](https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm)。若在芬兰运营，复核[出版主体和责任编辑义务](https://www.finlex.fi/fi/lainsaadanto/2003/460)及[欧盟 AI 透明度要求](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50)。本建议不是无风险认定。
