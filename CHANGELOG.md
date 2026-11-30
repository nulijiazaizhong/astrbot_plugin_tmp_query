## 更新内容

## 版本 v2.0.2

- 新增 `资讯`、`资讯 SCS`、`资讯 TruckersMP`、`资讯 全部` 命令，返回 Astro_Momo 中文分享海报和文章链接。
- 新增 `news_notify` 配置分组，支持 SCS Software 与 TruckersMP 新资讯自动检测；首次默认仅记录基线，不推送历史文章。
- 推送前确认博客文章和海报已经发布，支持群聊去重、失败重试、重启后断点续推；检测间隔、接收群和发送间隔沿用 `update_notify`。
- 配合 Go API 与 Astro_Momo 自动翻译中文标题、摘要和正文，保留原文章图片、链接和排版；FeedBurner 支持通过代理获取。
- 优化中文海报的中英文混排、省略号和二维码文字对齐；资讯源不再包含 ProMods，其他地图和服务器 ProMods 功能保持不变。

## Unreleased

### 架构与数据源

- 完成配置、真实数据模型、统一异常、HTTP 生命周期、TTL 缓存和脱敏日志基础设施。
- TMP 业务请求统一通过 接口，移除 TruckersMP、Trucky、公共 VTCM 和 ETS2Map 的业务直连及公共备用源。
- 地图资源统一通过 ETS2-map-toolkit，移除旧瓦片域名、模板隐式 fallback 和固定 ProMods 投影。
- 保留 AstrBot 官方加载、命令和消息方式，Python 要求调整为 3.11+。
- 移除全部旧版本兼容设置及迁移逻辑；旧配置键不再读取，翻译开关位于 `translation.enable` / `translation.cache_enable`。
- DEBUG 日志补充 接口 完整请求 URL（敏感查询值脱敏）、HTTP/业务状态码及 DLC 返回条数，不记录认证头或完整响应。
- 按 Go 分支重写全部 接口 客户端契约：统一 `/api/v1`，新增 `/map/online`、`/health`、`/ready`，支持 RFC3339、Go 版新增字段、X-API-Key/Bearer 及 HTTP 错误响应体。
- 明确 DLC 命令语义：`DLC 全部` / `DLC 列表` 查询全部、`DLC 地图` 查询 type=1、`DLC 帮助` 输出命令帮助及 Go 版 0–6 分类。
- `DLC` 帮助在支持的平台提供 `DLC 全部`、`DLC 地图` 及玩法、货物、挂车、改装/内饰、涂装、免费分类回调按钮，不支持的平台回退为带 DLC 前缀的文字命令；帮助、按钮回调及 QQ 官方平台的全部 DLC 查询固定使用纯文本并显式 `use_t2i(False)`，避免 AstrBot 全局文转图触发媒体限制。
- DEBUG 日志补充 DLC 输出平台、按钮状态、图片配置和最终 `use_t2i(False)` 决策，便于确认实际发送分支。
- DLC 查询结果改为按分类显示标准 Markdown 表格，名称左对齐、现价和折扣右对齐，保留按钮及 QQ 官方 `use_t2i(False)`。
- 活动详情使用 Go 版 `/events/{id}`；今日活动列表及其专用 `/events` 列表封装、`EventCollection` 模型已删除。
- 接入 Go 版 `/server/time` 服务器时间及 `supportETS2GameVersion` / `supportATSGameVersion` 版本字段，提供 `服务器 时间` 子命令、ATS 版本展示和自动变化通知。
- 删除 `历史车队` 和 `今日活动` 命令及相关业务代码；保留 `活动 [活动ID]` 与 VTC 详情，时间查询归入 `服务器 时间` 子命令。
- 所有命令通过 AstrBot 官方 `command` 以完整命令名注册并补充描述，按“服务器”和“DLC”进行逻辑分组；`查询` 合并 `查` 别名，`DLC 全部` 合并 `列表` 别名。按钮帮助迁移到 `服务器 帮助`、`DLC 帮助`，旧 `DLC列表`、`美卡服务器`、`路况`、`服务器时间` 不再单独注册。
- 移除会与根帮助冲突的 `command_group`：AstrBot 在 waking 阶段会对指令组根命令直接返回“参数不足”。`服务器` 与 `DLC` 根命令改为精确匹配的帮助处理器，直接输出文字和 QQ 官方机器人按钮并停止继续传播，分类命令由各自的完整命令名处理；服务器帮助同样显式 `use_t2i(False)`。
- 统一 T2I 图片改为深色高对比卡片样式，优化标题层级、表格分隔线、数字列语义右对齐和窄屏字号间距，保留 marked Markdown 渲染链路。
- 服务器帮助补充“路况 s1”和“游戏时间”按钮及真实回调，与 ETS2、ATS 按钮一样支持 QQ 官方机器人，不支持按钮的平台显示对应文字命令。
- OneBot 的 DLC 查询默认使用重构前的 760px 深色卡片图片，避免 AstrBot 全局 T2I 生成错位白色表格；渲染失败时回退为普通 Markdown 文本并显式 `use_t2i(False)`，其他第三方平台可通过 `display.dlc_list_image` 使用相同样式。
- OneBot 的 `服务器 ETS2` / `服务器 ATS` 默认使用深色 T2I 表格图片，渲染失败时回退为 Markdown 文本并显式 `use_t2i(False)`；QQ 官方和其他平台输出保持不变。
- QQ 官方普通 DLC 命令允许输出深色卡片图片，普通服务器命令允许输出深色表格图片；按钮触发的 DLC 和服务器查询仍固定使用 Markdown 纯文本，避免按钮交互回复中的媒体限制。
- OneBot 等不支持按钮的平台不再发送 `ActionRow`，DLC 和服务器帮助直接输出纯文本命令，修复同时出现 `fallback_text` 与 `[Button unavailable]` 占位标签的问题。
- `菜单` 更名为 `TMP菜单`：QQ 官方显示服务器、DLC、排行榜和插件版本快捷按钮，其他机器人统一发送深色 T2I 菜单图片；排行榜按钮固定使用文本，避免按钮回复携带图片。
- 服务器命令统一使用 Go 版 `/api/v1/server/list`，按文档 Server 字段输出在线、人数、队列、限速、碰撞、警车和 AFK 状态。
- 项目不再内置公开 接口 地址，配置默认保持中性本地地址；部署时通过插件配置填写实际地址。
- 地图配置支持多选：`map.sources` 逗号分隔多个地图 source，`map.games` 逗号分隔可用游戏（默认 `ETS2,ATS`）；默认游戏固定为 ETS2，不在列表内时取列表首个游戏。
- 从 WebUI 移除 `map_default_game`、`map_default_source`、`map_metadata_ttl_seconds`、`map_cache_max_entries`、`http_timeout_seconds`、`http_max_connections`、`http_max_connections_per_host`，代码固定使用内置值（ETS2 / TMP / 300 秒 / 64 条 / 10 秒 / 100 / 20），配置文件残留同名旧值不再读取。
- 更新通知群配置使用 `update_notify.include_groups` 接收名单。留空表示推送到所有受支持的群，填写后仅名单内的群接收；`*` 等同于留空。旧平铺键不再读取。
- WebUI 配置重写为 `tmp_api`、`map`、`http`、`display`、`translation`、`news_notify`、`update_notify` 七个 object 分组；认证值使用密码框，日志级别使用下拉框，并发、重试和通知间隔使用滑块，重试退避改为 float。旧平铺配置键不再读取，升级后需重新填写。
- `update_notify.include_groups` 改为 `_special: "umo"` 的会话多选列表，可通过 WebUI“显示会话”选择接收通知的群；字符串群号配置和原有匹配规则继续兼容。
- `map.games` 和 `map.sources` 改为带中文标签的多选下拉列表，不再需要手动填写逗号分隔字符串；原有字符串和数组解析均保留。
- HTTP 响应大小上限改为按 MB 配置（`http.max_response_mb`，默认 8 MB），内部按 1024×1024 转换为字节；旧 `max_response_bytes` 配置不再读取。
- 为全消息监听器和全部按钮回调补充描述，并通过测试约束所有命令、监听器和回调必须提供描述。
- 修复 WebUI 多选迁移把 `ETS2,ATS` 等逗号字符串保留为单个列表项时插件加载失败的问题；游戏和地图 source 现在同时支持多选项及列表项内逗号分隔，无需手动修改旧配置。
- 修复同时选择 ETS2 与 ATS source 时 `American_Promods` 被误判为非法的问题；source 改为按全部启用游戏校验，默认 source 仅从默认游戏可用选项中选择。
- `map.games` 和 `map.sources` 的 WebUI 默认值改为空列表，不再携带预设游戏或地图 source；空选择在运行时回退到全部可用项，避免插件加载失败。
- 接入 `officialETS2GameVersion` 和 `officialATSGameVersion`，更新通知与 `插件版本` 统一显示“当前欧卡版本”和“当前美卡版本”，移除旧的官方 Steam 版本与兼容性计算及推送前重复查询。
- 支持版本与当前游戏版本不一致时，更新通知和 `插件版本` 会追加“插件支持版本与当前游戏版本不匹配”；字段缺失时不误报。
- 玩家查询显式 `use_t2i(False)`：无头像时始终输出纯文本，有头像时输出头像加文本，避免默认头像用户整段信息被 AstrBot 全局文转图转换。
- 玩家信息改为 `TruckersMP 玩家档案` 卡片式文本布局，按玩家、车队、游戏数据和账号状态分区，使用 `├/└` 层级线；无数据区块自动隐藏，保留全部原始字段。
- `查询` / `查` 支持直接 @已绑定用户；修复真实 AstrBot At 组件的枚举类型未被识别的问题，可正常读取被 @ 用户的绑定 TMP ID。
- QQ 官方 webhook 适配器不会把普通用户的 @ 转成 At 组件，因此增加 `<@用户ID>` 原始文本解析兜底，并在 DEBUG 日志记录查询命令的路由和识别结果。
- @ 查询同步适配 OneBot 的 At 组件和 `[CQ:at,qq=...]`，以及 Discord 的 `<@用户ID>` / `<@!用户ID>`；不同平台继续使用各自命名空间的绑定数据。
- 翻译功能按 Go 版接口核对并更新文档：插件继续使用 `/other/translation?text=`，上游 Index-Translate 优先、百度降级并使用 Redis 缓存；插件不复制其实现，修正旧“百度翻译”注释。
- 玩家档案补充车队 ID、车队成员 ID、加入车队时间和赞助可见性，使用接口已有字段并保留无数据区块自动隐藏。
- 修复 `查<@用户ID>` 这类命令与 @ 之间没有空格时路由返回空的问题；现在有空格、无空格、At 组件和原始文本提及均可正常分发，普通聊天仍不会误触发。
- 补充 QQ 官方 webhook 的 `<@OpenID>` 文本提及解析，即使消息中没有可识别的 At 组件，也能查询被 @ 用户的绑定账号。
- DLC 帮助的 8 个按钮及文字命令统一使用 DLC 前缀（DLC 全部、DLC 地图、DLC 玩法、DLC 货物、DLC 挂车、DLC 改装/内饰、DLC 涂装、DLC 免费），由带 DLC 前缀的完整命令解析，不再提供裸分类命令；服务器按钮对应命令明确为 `服务器 ETS2` / `服务器 ATS`，不注册裸 `ETS2` / `ATS`。
- DLC 帮助显式 `use_t2i(False)`，避免 AstrBot 全局文转图吞掉按钮；不支持按钮的平台按每行按钮标签回退为可直接发送的文字命令。

### 功能迁移

- 玩家查询与绑定、实时定位、VTC 已有字段、排行榜、DLC、足迹地图、TMP 版本检测和群通知已迁移。
- 服务器 game 筛选、热门路况、完整封禁列表、游戏时间、活动、Steam ID 解析和部分 VTC 字段因 接口 契约缺口保留命令但返回明确兼容性错误，不使用旧接口绕过。
- 绑定数据支持旧格式双读、平台命名空间、QQ 官方 OpenID、备份和原子写入。
- 足迹按服务器隔离，支持异常点过滤、断线、主路线视野、多地图合并和空数据处理。

## 版本v2
- 重构此项目 v2 (更好的优化/修复bug/修复漏洞)
- 完善词库
- 修复联机插件更新通知因同群多个会话或并发检测而重复推送，失败重试和重启后按平台、群号保留已发送记录。
