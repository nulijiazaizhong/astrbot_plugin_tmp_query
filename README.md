# astrbot_plugin_tmp_query

欧洲卡车模拟 2 / TruckersMP 查询插件，支持玩家、定位、排行榜、DLC、足迹地图和版本通知。

本版本完成模块化重构：TMP 业务数据只通过独立部署的 [ETS2-TruckersMP-API](https://github.com/nulijiazaizhong/ETS2-TruckersMP-API) 获取，地图瓦片和元数据只通过 [ETS2-map-toolkit](https://github.com/nulijiazaizhong/ETS2-map-toolkit) 获取。插件不复制或接管这两个项目。下文中的“接口”均指 ETS2-TruckersMP-API。

## 环境与依赖

- Python 3.11+
- AstrBot 4.5+
- 独立部署的 [ETS2-TruckersMP-API](https://github.com/nulijiazaizhong/ETS2-TruckersMP-API)
- 独立部署的 [ETS2-map-toolkit](https://github.com/nulijiazaizhong/ETS2-map-toolkit)
- 使用图片输出时需要 AstrBot 可用的 HTML 渲染环境；大量使用时建议自渲染服务

在 AstrBot 插件市场搜索 `astrbot_plugin_tmp_bot`，或通过仓库地址安装：

```text
https://github.com/nulijiazaizhong/astrbot_plugin_tmp_query
```

## 必要配置

WebUI 按七个分组显示配置。旧版平铺配置键不再读取，升级后请按分组重新填写。

| 分组            | 配置项与默认值                                                            | 说明                                                                                                            |
| --------------- | ------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `tmp_api`       | `base_url=http://127.0.0.1:9100`、`concurrency=6`                         | Go 版接口地址和并发限制；客户端自动使用 `/api/v1`                                                               |
| `tmp_api`       | `auth_header` / `auth_value`（空）                                        | 部署方启用认证时成对设置；认证值在 WebUI 中以密码框显示                                                         |
| `map`           | `base_url=http://127.0.0.1:8080`、`default_version=1.62`                  | toolkit 服务根地址和默认地图版本                                                                                |
| `map`           | `games=[]`、`sources=[]`                                                  | 可用游戏和地图 source 均通过 WebUI 多选下拉框选择，默认空；未选择时运行时回退到全部可用项，不会因空配置加载失败 |
| `http`          | `max_retries=2`、`retry_backoff_seconds=0.25`、`max_response_mb=8`        | 网络错误、429、5xx 的重试和响应大小限制（MB）                                                                   |
| `display`       | `query_show_avatar_enable=true`、`dlc_list_image=false`、`log_level=INFO` | 玩家头像、其他第三方平台 DLC 图片和日志级别                                                                     |
| `translation`   | `enable=true`、`cache_enable=false`                                       | 接口翻译和进程内翻译缓存                                                                                        |
| `news_notify`   | `enable=false`、`notify_first_run=false`                                 | 双平台官方资讯检测；检测间隔、接收群和发送间隔沿用 `update_notify`，海报发布后才推送                             |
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

## 命令

所有命令均在 `main.py` 通过 AstrBot 官方 `command` 以完整命令名注册，并带有描述；按“服务器”和“DLC”进行逻辑分组。独立输入 `服务器` 或 `DLC` 时，会输出文字帮助和查询按钮（QQ 官方机器人同样适用）；`服务器 帮助` 和 `DLC 帮助` 提供相同内容。OneBot 等不支持按钮的平台直接显示纯文本命令帮助，不发送按钮组件或 `[Button unavailable]` 占位标签。

### 独立命令

| 命令                          | 功能与当前状态                                                           |
| ----------------------------- | ------------------------------------------------------------------------ |
| `绑定 123` / `解绑`           | 绑定或解除 TMP ID；兼容旧绑定及 QQ 官方 OpenID                           |
| `查询 123` / `查 123`         | 玩家资料、里程、VTC、赞助、封禁摘要、在线状态；`查` 是 `查询` 的官方别名 |
| `定位 123`                    | 实时坐标、附近玩家、方向、城市和 toolkit 地图                            |
| `总里程排行` / `今日里程排行` | Top 10 及绑定用户个人名次                                                |
| `足迹` / `足迹 s1`            | 北京时间当天轨迹；支持 s1、s2、a、p、多服务器合并                        |
| `查违规 123`                  | 保留命令；完整封禁列表接口缺失，玩家查询仍显示当前摘要                   |
| `活动 38603`                  | 按活动 ID 查询活动详情，使用 Go 版 `/events/{id}`                        |
| `VTC 67596`                   | 显示 接口 已有车队资料，缺失字段会注明                                   |
| `插件版本`                    | TMP 版本、ETS2/ATS 支持版本、当前欧卡版本和当前美卡版本                  |
| `资讯` / `资讯 SCS` / `资讯 TMP` | 根命令显示 SCS/TMP 按钮；分别查询 SCS Software、TruckersMP 最新资讯 |
| `TMP菜单`                     | 命令帮助；QQ 官方显示快捷按钮，其他机器人发送统一的深色 T2I 菜单图片     |

直接输入 `资讯 SCS` / `资讯 TMP` 时，QQ 官方和其他协议都发送 Astro_Momo 中文海报和文章链接；仅 QQ 官方按钮回调固定只发送文章链接，均显式 `use_t2i(False)`。

### 服务器命令

| 命令                          | 功能                                                  |
| ----------------------------- | ----------------------------------------------------- |
| `服务器 帮助`                 | 显示服务器查询帮助及 ETS2、ATS、路况 s1、游戏时间按钮 |
| `服务器 ETS2` / `服务器 欧卡` | 查询欧卡服务器状态、人数、队列和特性                  |
| `服务器 ATS` / `服务器 美卡`  | 查询美卡服务器状态、人数、队列和特性                  |
| `服务器 路况 s1`              | 保留命令；接口 尚无热门路况接口                       |
| `服务器 时间`                 | 使用 Go 版 `/server/time` 查询游戏内时间              |

OneBot 的 `服务器 ETS2`、`服务器 ATS` 默认使用深色 T2I 表格图片，渲染失败时回退为 Markdown 文本并显式禁用全局 T2I；QQ 官方普通服务器命令也可输出深色表格图片，但按钮回调固定使用 Markdown 纯文本，其他第三方平台的显式查询同样支持图片。

### DLC 命令

| 命令                    | 功能                                                                 |
| ----------------------- | -------------------------------------------------------------------- |
| `DLC 帮助`              | 显示 Go 版 0–6 分类和查询按钮；显式 `use_t2i(False)`，不生成帮助图片 |
| `DLC 全部` / `DLC 列表` | 查询全部 DLC（不传 type）；`列表` 是 `全部` 的官方别名               |
| `DLC 地图`              | 查询地图 DLC（type=1）                                               |
| `DLC 玩法`              | 查询玩法 DLC（type=0）                                               |
| `DLC 货物`              | 查询货物 DLC（type=2）                                               |
| `DLC 挂车`              | 查询挂车 DLC（type=3）                                               |
| `DLC 改装/内饰`         | 查询改装和内饰 DLC（type=4）                                         |
| `DLC 涂装`              | 查询涂装 DLC（type=5）                                               |
| `DLC 免费`              | 查询免费 DLC（type=6）                                               |

DLC 查询结果使用标准 Markdown 表格。OneBot 和 QQ 官方机器人的普通 DLC 命令默认使用重构前的 760px 深色卡片图片（封面、简介和价格），渲染失败时回退为普通文本并显式禁用全局 T2I；QQ 官方按钮回调始终使用 Markdown 纯文本，不输出图片。其他第三方平台可按 `display.dlc_list_image` 配置使用相同的卡片图片。旧命令 `DLC列表`、`美卡服务器`、`路况`、`服务器时间` 已分别迁移到上述指令组，不再单独注册。

玩家命令继续支持显式 TMP ID、绑定 ID 和 @用户。**Steam ID 输入暂不可用**，因为 接口 当前没有按 Steam ID 解析玩家的接口，不会回退 TruckersMP 官方 API。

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
- `tmp_plugin_update_state.json` 保留现有群组、版本与资讯基线、通知去重和失败重试状态；首次启用资讯检测默认只记录基线，不推送历史文章。
- 自动资讯由 API 整理，Astro_Momo 定时写入文章并在构建时生成 `/share/<slug>.png`；插件确认海报可访问后才主动推送，避免发出未发布链接。

升级前仍建议手工备份整个插件数据目录。真实部署后必须验证接口响应、地图 manifest/metadata/瓦片、插件加载卸载，以及目标聊天平台的实际消息链路。

## 许可证

本项目采用 [GNU General Public License v3.0](LICENSE)。
