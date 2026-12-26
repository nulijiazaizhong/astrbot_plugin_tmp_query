# astrbot_plugin_tmp_query

欧洲卡车模拟 2 / TruckersMP 查询插件，支持玩家、定位、排行榜、DLC、足迹地图和版本通知。

本版本完成模块化重构：TMP 业务数据只通过独立部署的 [ETS2-TruckersMP-API](https://github.com/nulijiazaizhong/ETS2-TruckersMP-API) 获取，地图瓦片和元数据只通过 [ETS2-map-toolkit](https://github.com/nulijiazaizhong/ETS2-map-toolkit) 获取。插件不复制或接管这两个项目。下文中的“接口”均指 ETS2-TruckersMP-API。

## 环境与依赖

- Python 3.11+
- AstrBot 4.5+
- 独立部署的 [ETS2-TruckersMP-API](https://github.com/nulijiazaizhong/ETS2-TruckersMP-API)
- 独立部署的 [ETS2-map-toolkit](https://github.com/nulijiazaizhong/ETS2-map-toolkit)
- 使用图片输出时需要 AstrBot 可用的 HTML 渲染环境；大量使用时建议自渲染服务
- 可选：独立部署的 [Astro_Momo](https://github.com/nulijiazaizhong/Astro_Momo)，该项目影响插件自动推送 SCS/TruckersMP 资讯

在 AstrBot 插件市场搜索 `TMP查询`，或通过仓库地址安装：

```text
https://github.com/nulijiazaizhong/astrbot_plugin_tmp_query
```

## 必要配置

WebUI 按八个分组显示配置。旧版平铺配置键不再读取，升级后请按分组重新填写。

| 分组            | 配置项与默认值                                                            | 说明                                                                                                            |
| --------------- | ------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `tmp_api`       | `base_url=http://127.0.0.1:9100`、`concurrency=6`                         | 接口地址和并发限制；客户端自动使用 `/api/v1`                                                                    |
| `tmp_api`       | `auth_header` / `auth_value`（空）                                        | 部署方启用认证时成对设置；认证值在 WebUI 中以密码框显示                                                         |
| `map`           | `base_url=http://127.0.0.1:8080`、`default_version=1.62`                  | toolkit 服务根地址和默认地图版本                                                                                |
| `map`           | `games=[]`、`sources=[]`                                                  | 可用游戏和地图 source 均通过 WebUI 多选下拉框选择，默认空；未选择时运行时回退到全部可用项，不会因空配置加载失败 |
| `http`          | `max_retries=2`、`retry_backoff_seconds=0.25`、`max_response_mb=8`        | 网络错误、429、5xx 的重试和响应大小限制（MB）                                                                   |
| `display`       | `query_show_avatar_enable=true`、`dlc_list_image=false`、`log_level=INFO` | 玩家头像、其他第三方平台 DLC 图片和日志级别                                                                     |
| `translation`   | `enable=true`、`cache_enable=false`                                       | 接口翻译和进程内翻译缓存                                                                                        |
| `news_notify`   | `enable=false`、`interval_minutes=360`、`notify_first_run=false`          | 双平台官方资讯检测；独立检测间隔默认 6 小时，接收群和发送间隔沿用 `update_notify`，海报发布后才推送             |
| `short_link`    | `enable=false`、`base_url=`（空）、`token=`（空）                         | 资讯文章长链接改用 Sink 短链；地址和令牌由部署方填写，插件不内置短链服务，生成失败回退原链接                    |
| `update_notify` | `enable=false`、`interval_minutes=30`、`include_groups=[]`                | 自动更新检测、检测间隔；接收通知的群可通过“显示会话”多选                                                        |
| `update_notify` | `notify_first_run=false`、`send_delay_seconds=2`                          | 首次检测推送开关和群推送间隔                                                                                    |

以下参数不暴露到 WebUI，固定使用代码内置值：默认地图类型 `TMP`、地图元数据缓存 300 秒、地图缓存 64 条、共享 HTTP 超时 10 秒、总连接数 100、单主机连接数 20。

本地开发时，接口 默认端口为 9100，toolkit 默认端口为 8080。生产环境必须改为实际部署地址，并确保插件主机能访问 manifest、metadata 和瓦片。

标准地图地址为：

```text
{map_base_url}/{version}/{game}/{source}/{z}/{x}/{y}.png
{map_base_url}/{version}/{game}/metadata/{source}/TileMapInfo.json
{map_base_url}/{version}/{game}/map-manifest.json
```

升级前请备份插件数据目录，并在部署后确认接口与地图服务均可访问。

## 资讯功能依赖与部署配置

资讯命令不是仅调用插件自身的静态数据，而是依赖以下组件按顺序工作：

1. [ETS2-TruckersMP-API](https://github.com/nulijiazaizhong/ETS2-TruckersMP-API) 提供 `/api/v1/news/list` 资讯接口和 `/api/v1/other/translation` 翻译接口。
2. API 的 **Index-Translate**（Compose 默认启动）或可选的百度翻译，将英文标题、摘要和正文翻译成中文。
3. [Astro_Momo](https://github.com/nulijiazaizhong/Astro_Momo) 的 `Sync official news` 工作流定时编写中文文章，并提交到仓库触发 EO 构建。
4. EO 执行完整 `pnpm build`，生成文章页面和 `/share/<slug>.png` 中文海报。插件返回的 `articleUrl`、`shareUrl` 都以实际博客域名 `/blog/`、`/share/` 为路径。

### API 配置

在 API 的 `.env` 或运行环境中设置：

```env
NEWS_BLOG_BASE_URL=https://blog.example.com
NEWS_GITHUB_REPOSITORY=nulijiazaizhong/Astro_Momo
NEWS_GITHUB_TOKEN=具有目标仓库Contents读写权限的GitHubToken
API_KEY=你的API访问密钥
BAIDU_TRANSLATE_APP_ID=可选的百度翻译AppID
BAIDU_TRANSLATE_KEY=可选的百度翻译密钥
```

- `NEWS_BLOG_BASE_URL` 必须与实际博客域名一致，否则文章链接和二维码会指向错误站点。
- 配置 `NEWS_GITHUB_TOKEN` 后，API 发现新文章会主动触发 `Sync official news`；Token 只需目标仓库的 Contents 读写权限。留空时仅使用定时同步，不建议用于生产环境。
- Index-Translate 无需额外配置；百度翻译只作为降级方案，两项留空即关闭。
- FeedBurner 无法直连时，为 API 服务设置 `HTTPS_PROXY` / `HTTP_PROXY`；Docker 内使用宿主机代理地址（例如 `host.docker.internal`），不要直接写容器内的 `127.0.0.1`。
- 部署后先验证 `/api/v1/news/list?source=scs&limit=1`、`/api/v1/news/list?source=truckersmp&limit=1` 和 `/api/v1/other/translation` 均返回 `code=200`。

### Astro_Momo 与 EO 配置

在 `Astro_Momo` 仓库的 **Settings → Secrets and variables → Actions** 中配置：

| 类型           | 名称               | 用途                                                                        |
| -------------- | ------------------ | --------------------------------------------------------------------------- |
| Variable       | `TMP_API_BASE_URL` | API 的公开地址，例如 `https://mp-api.example.com`；可包含或不包含 `/api/v1` |
| Secret（可选） | `TMP_API_KEY`      | API 开启 `API_KEY` 鉴权时填写同一个密钥                                     |

同时确认：

- Actions 允许 **Read and write**，然后手动运行一次 **Sync official news**；之后每小时第 5 分钟、`main` 有新提交或收到 API 的 `official-news-updated` 事件时自动检查。新事件会取消过期的排队任务，避免同步被长期阻塞。
- EO 构建命令为 `pnpm install --frozen-lockfile && pnpm build`，发布目录为 `dist`，Node.js 使用 24。
- `src/assets/fonts/` 已包含完整 Noto CJK 字体，无需在 EO 安装系统中文字体。
- 文章可通过 `https://blog.example.com/blog/<slug>/` 访问，海报可通过 `https://blog.example.com/share/<slug>.png` 访问。自动通知只有在海报可访问后才会发送，否则会保留到下一轮重试。

### 插件配置

在插件 WebUI 中设置：

| 分组            | 配置                                    | 说明                                                                                                  |
| --------------- | --------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `tmp_api`       | `base_url`                              | API 地址，客户端自动补全 `/api/v1`                                                                    |
| `tmp_api`       | `auth_header` / `auth_value`            | 启用鉴权时分别填写 `X-API-Key` 和 `API_KEY`，不需要时留空                                             |
| `news_notify`   | `enable`                                | 是否自动检测 SCS 与 TruckersMP 新资讯                                                                 |
| `news_notify`   | `interval_minutes`                      | 资讯独立检测间隔，默认 `360` 分钟，最短 `30` 分钟                                                     |
| `news_notify`   | `notify_first_run`                      | 建议保持 `false`，首次只记录基线，不推送历史文章；测试时可临时设为 `true`                             |
| `short_link`    | `enable` / `base_url` / `token`         | 开启后资讯文章链接改用 Sink 短链；`base_url` 填 Sink 站点根地址，`token` 填 Sink 的 `NUXT_SITE_TOKEN` |
| `update_notify` | `include_groups` / `send_delay_seconds` | 资讯通知复用接收群和发送间隔；版本检测间隔由本分组独立设置                                            |

插件的 `translation.enable` 用于位置名称翻译，不是资讯中文文章的开关；资讯翻译由上述 API 与 Astro_Momo 流程完成。直接输入 `资讯 SCS` / `资讯 TMP` 时所有协议均发送海报和链接，QQ 官方按钮回调只发送链接。

## 命令

命令在 `main.py` 通过 AstrBot 官方 `command` 注册。`VTC` 由统一入口解析车队查询参数，`服务器` 和 `DLC` 按完整命令名注册。独立输入 `服务器` 或 `DLC` 时，会输出文字帮助和查询按钮（QQ 官方机器人同样适用）；`服务器 帮助` 和 `DLC 帮助` 提供相同内容。OneBot 等不支持按钮的平台直接显示纯文本命令帮助，不发送按钮组件或 `[Button unavailable]` 占位标签。所有命令参数错误后的用法与修正提示均显式禁用 T2I，始终使用纯文本发送。

### 独立命令

| 命令                             | 功能与当前状态                                                           |
| -------------------------------- | ------------------------------------------------------------------------ |
| `绑定 123` / `解绑`              | 绑定或解除 TMP ID；兼容旧绑定及 QQ 官方 OpenID                           |
| `查询 123` / `查 123`            | 玩家资料、里程、VTC、赞助、封禁摘要、在线状态；`查` 是 `查询` 的官方别名 |
| `定位 123`                       | 实时坐标、附近玩家、方向、城市和 toolkit 地图                            |
| `总里程排行` / `今日里程排行`    | Top 10 及绑定用户个人名次                                                |
| `足迹` / `足迹 s1`               | 北京时间当天轨迹；支持 s1、s2、a、p、多服务器合并                        |
| `查封禁 123`                     | 查询当前封禁状态、历史次数及公开封禁详情；隐藏记录会明确提示               |
| `活动 38603`                     | 按活动 ID 查询活动详情，使用 `/events/{id}`                              |
| `VTC 67596` / `VTC 帮助`         | 车队资料及招募信息，或查看车队查询命令                                   |
| `插件版本`                       | TMP 版本、ETS2/ATS 支持版本、当前欧卡版本和当前美卡版本                  |
| `资讯` / `资讯 SCS` / `资讯 TMP` | 根命令显示 SCS/TMP 按钮；分别查询 SCS Software、TruckersMP 最新资讯      |
| `TMP菜单`                        | 命令帮助；QQ 官方显示快捷按钮，其他机器人发送统一的深色 T2I 菜单图片     |

直接输入 `资讯 SCS` / `资讯 TMP` 时，QQ 官方和其他协议都发送 Astro_Momo 中文海报和文章链接；仅 QQ 官方按钮回调固定只发送文章链接，均显式 `use_t2i(False)`。

### VTC 车队命令

发送 `VTC`、`VTC帮助` 或 `VTC 帮助` 查看用法。QQ 官方机器人（含 Webhook）同时显示两排快捷按钮，有效期 5 分钟，点击后以纯文本回复。其他平台显示文字帮助。

- `车队列表`、`最新车队`、`精选车队`、`封面精选` 可直接查询。
- `我的车队` 和 `我的车队概览` 根据点击者绑定的 TMP 账号查询所属车队的资料和统计。可先发送 `绑定 TMP账号ID`，也可直接输入车队 ID 查询。

`VTC` 大小写均可，方括号表示可选参数。下表以车队 ID `67596` 为例，查询单条详情时使用对应列表中的 ID。

| 命令 | 功能 |
| --- | --- |
| `VTC 列表 [最新/精选/封面精选]` | 查看三组车队或指定一组，例如 `VTC 列表 精选` |
| `VTC 67596` | 车主、认证等级、成员数、标签、招募、语言、游戏、DLC、简介、规则、入队要求和链接 |
| `VTC 全部 67596` | 汇总六类列表的数量、查询命令和待处理合作申请数 |
| `VTC 新闻 67596 [新闻ID]` | 新闻列表或单篇新闻正文 |
| `VTC 角色 67596 [角色ID]` | 角色列表或角色排序、颜色、车主标记和创建时间 |
| `VTC 成员 67596 [成员ID]` | 成员列表或成员详情，使用成员记录的 `memberId`，玩家 ID 为 `tmpId` |
| `VTC 活动 67596 [活动ID]` | 主办活动列表或活动详情，包括路线、时间和报名人数 |
| `VTC 参加 67596` | 参加的活动列表，可用 `活动 活动ID` 继续查询详情 |
| `VTC 伙伴 67596` | 合作车队、合作状态和待处理申请数 |

列表每页 10 条，翻页时在末尾加 `第N页`，例如 `VTC 成员 67596 第2页`。也可以把车队 ID 放在类别前，例如 `VTC 67596 新闻`。时间均按北京时间显示。

车队列表使用 `/api/v1/vtc/list`，成员列表使用 `/api/v1/vtc/memberAll`。其余查询使用 `/api/v1/vtc/info`，请部署支持 `include` 和 `newsId`、`roleId`、`memberId`、`eventId` 的 Go API 版本。

### 服务器命令

| 命令                          | 功能                                                  |
| ----------------------------- | ----------------------------------------------------- |
| `服务器 帮助`                 | 显示服务器状态、游戏时间及全部 7 个路况快捷按钮 |
| `服务器 ETS2` / `服务器 欧卡` | 查询欧卡服务器状态、人数、队列和特性                  |
| `服务器 ATS` / `服务器 美卡`  | 查询美卡服务器状态、人数、队列和特性                  |
| `服务器 路况 [e/a] [服务器]` / `路况 [e/a] [服务器]` | 按游戏和服务器查询，显示人数最多的前 10 个地点 |
| `服务器 时间`                 | 使用 `/server/time` 查询游戏内时间                    |

路况命令必须依次填写游戏和服务器：`e` 表示 ETS2（欧洲卡车模拟 2），`a` 表示 ATS（美国卡车模拟）。ETS2 支持 `s1`（Simulation 1）、`s2`（Simulation 2）、`p`（ProMods）、`a`（Arcade）；ATS 支持 `s1`（EU Simulation）、`s2`（US Simulation）、`a`（US Arcade）。例如 `路况 e s1` 查询欧卡 Simulation 1，`路况 a s1` 查询美卡 EU Simulation。

OneBot 的 `服务器 ETS2`、`服务器 ATS` 和路况查询默认使用统一的深色 T2I 表格图片，渲染失败时回退为 Markdown 文本并显式禁用全局 T2I；QQ 官方普通服务器和路况命令也可输出深色表格图片，但按钮回调固定使用 Markdown 纯文本，其他第三方平台的显式查询同样支持图片。

### DLC 命令

| 命令                    | 功能                                                           |
| ----------------------- | -------------------------------------------------------------- |
| `DLC 帮助`              | 显示 0–6 分类和查询按钮；显式 `use_t2i(False)`，不生成帮助图片 |
| `DLC 全部` / `DLC 列表` | 查询全部 DLC（不传 type）；`列表` 是 `全部` 的官方别名         |
| `DLC 地图`              | 查询地图 DLC（type=1）                                         |
| `DLC 玩法`              | 查询玩法 DLC（type=0）                                         |
| `DLC 货物`              | 查询货物 DLC（type=2）                                         |
| `DLC 挂车`              | 查询挂车 DLC（type=3）                                         |
| `DLC 改装/内饰`         | 查询改装和内饰 DLC（type=4）                                   |
| `DLC 涂装`              | 查询涂装 DLC（type=5）                                         |
| `DLC 免费`              | 查询免费 DLC（type=6）                                         |

DLC 查询结果使用标准 Markdown 表格。OneBot 和 QQ 官方机器人的普通 DLC 命令默认使用重构前的 760px 深色卡片图片（封面、简介和价格），渲染失败时回退为普通文本并显式禁用全局 T2I；QQ 官方按钮回调始终使用 Markdown 纯文本，不输出图片。其他第三方平台可按 `display.dlc_list_image` 配置使用相同的卡片图片。旧命令 `DLC列表`、`美卡服务器`、`服务器时间` 已分别迁移到上述指令组，不再单独注册；`路况 e s1` 保留为 `服务器 路况 e s1` 的别名。

玩家命令支持显式 TMP ID、SteamID64、绑定 ID 和 @用户。SteamID64 通过接口的 `/player/info?steamId=` 解析为 TMP ID，查询、绑定、定位和足迹命令共用该解析流程。

## 地图与足迹

- 坐标投影由所选地图的 `TileMapInfo.json` 决定，不再使用固定 ProMods scale/origin。
- 普通 ETS2 服务器使用 `ETS2/TMP`，ProMods 50/51 使用 `ETS2/TMP_Promods`，已知 ATS 服务器使用 `ATS/TMP`；未知 serverId 不猜测、不绘图。
- 足迹按服务器独立查询和过滤，再按地图类型合并，避免跨服务器路线污染。
- 非有限坐标和超出地图范围的点被过滤；30 公里跳点或 90 秒间隔会断线；视野聚焦点数最多的连续段。
- 瓦片 404、metadata 缺失、版本不一致和地图服务不可用均有明确错误，不回退旧瓦片域名。

## 数据兼容

- 默认数据目录仍为 AstrBot `StarTools.get_data_dir('astrbot_plugin_tmp_bot')`。
- `tmp_bindings.json` 的旧字符串值和对象值均可读取；新绑定按 `平台:用户ID` 保存，QQ 官方 OpenID 原样保留。
- 第一次修改绑定或更新状态前创建 `.bak` 备份，写入采用临时文件、fsync 和原子替换。
- `tmp_plugin_update_state.json` 保留现有群组、版本与资讯基线、按群记录的版本发送结果、通知去重和失败重试状态；同时按平台实例保存真实会话目标、消息类型和已确认的 QQ 普通群/频道/私聊场景，供重启后恢复路由，不持久化 `msg_id`。首次启用资讯检测默认只记录基线，不推送历史文章。
- 自动资讯由 API 整理，Astro_Momo 定时写入文章并在构建时生成 `/share/<slug>.png`；插件确认海报可访问后才主动推送，避免发出未发布链接。

升级前仍建议手工备份整个插件数据目录。真实部署后必须验证接口响应、地图 manifest/metadata/瓦片、插件加载卸载，以及目标聊天平台的实际消息链路。

## 许可证

本项目采用 [GNU General Public License v3.0](LICENSE)。
