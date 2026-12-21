# 开发验证

在插件仓库根目录运行 `python scripts/verify.py`，默认依次检查 Python 格式与静态错误、JavaScript 语法、Git 空白错误、全部 Python 测试，最后构建并校验安装包。浏览器测试按需指定，不会默认运行全部历史场景。

验证脚本始终使用启动它的 Python 解释器。请先激活包含 AstrBot 依赖的虚拟环境；脚本不会自动安装依赖、启动真实生图请求或提交 Git。

## 准备环境

需要 Python 3.12+（同时满足所用 AstrBot 版本要求）、Git，以及 Node.js 20+。AstrBot 可以已安装在当前虚拟环境，也可以使用源码目录：

```bash
# 当前目录为插件仓库。
ASTRBOT_SOURCE="/path/to/AstrBot"

# 使用已激活的虚拟环境。
python -m pip install -r "$ASTRBOT_SOURCE/requirements.txt"
python -m pip install -r requirements.txt pytest ruff fastapi uvicorn httpx
```

调用验证脚本时使用 `--astrbot-root /path/to/AstrBot` 指定源码。默认查找插件同级的 `AstrBot` 目录；现有 `PYTHONPATH` 会保留。`ASTRBOT_ROOT` 是宿主的可写运行目录，不用于指定源码；验证脚本忽略继承值，替换为本次独立临时目录，防止宿主导入时迁移现有配置。单独运行 pytest 或宿主导入脚本时，也应在独立临时目录中执行并显式设置临时 `ASTRBOT_ROOT`。

浏览器依赖通过仓库内的锁文件安装：

```bash
npm ci
npx playwright install chromium webkit
```

Playwright 固定为 `1.62.0`，对应 Chromium revision `1234` 和通常使用的 WebKit revision `2336`（部分操作系统使用其官方覆盖版本）。Linux 缺少浏览器系统依赖时，可自行运行 `npx playwright install --with-deps chromium webkit`。该命令可能需要系统包管理权限，验证脚本不会替你执行。

`node_modules` 仅供开发测试，不进入插件安装包；插件运行不依赖 Node.js 或 Playwright。

## 常用命令

```bash
# 默认检查：静态检查 + 全部 Python 测试 + 构建安装包
python scripts/verify.py

# 只运行指定类别；多个标志可以组合
python scripts/verify.py --backend
python scripts/verify.py --static --package

# 列出浏览器测试场景
python scripts/verify.py --list-webui

# 各场景均启动独立测试服务和数据目录
python scripts/verify.py --webui comfy_workspace comfy_provider --browser chromium
python scripts/verify.py --webui comfy_gallery_run --browser webkit

# 触屏显示图、实际双击缩放、迟到响应和资源回收
python scripts/verify.py --webui mobile_display media_objects

# ComfyUI 显示快照批量匹配：上游变化、下游约束、导入与图组编辑
python scripts/verify.py --webui import_snapshot_matching

# 有证据的显示快照自动识别、手动内容保护、详情与编辑器来源
python scripts/verify.py --webui display_snapshots

# 手动文本节点绑定、预览失效、规则保存删除与手工字段保护
python scripts/verify.py --webui node_rules

# 图组标题内联编辑、取消、搜索和刷新持久化，以及卡片信息显示设置
python scripts/verify.py --webui gallery_titles gallery_card_info

# 可同时执行后端、选定的浏览器场景和打包
python scripts/verify.py --backend --webui comfy_workspace --browser chromium --package

# 分模式参数默认值、实际提交值、日志筛选与关闭后的入口隐藏
python scripts/verify.py --webui mode_defaults logs parameter_policy --browser chromium

# 请求预览、放弃更改、重复 ID 草稿隔离与尺寸默认值
python scripts/verify.py --webui request_preview settings_discard settings_identity size_defaults --browser chromium

# 日志分页、模式参数和设置／画廊布局；使用各场景声明的浏览器矩阵
python scripts/verify.py --webui logs mode_defaults parameter_policy settings_masonry gallery_display
```

`--webui` 接受去掉 `webui_` 和 `.cjs` 的场景名，也接受完整文件名。多次传入同一场景只执行一次。

场景发现递归扫描 `tests/webui/`，子目录中仍使用同样的短名称；重名场景会报错，避免悄悄漏跑。共享路径集中在 `tests/support/webui_paths.cjs`，新增场景应使用该辅助模块而不是假定固定目录深度。

`--list-webui` 中的浏览器标记：

| 标记 | 行为 |
| --- | --- |
| `selectable` | 支持 `--browser chromium` 或 `--browser webkit`；未指定则保留该脚本原有浏览器矩阵 |
| `chromium` | 既有脚本固定使用 Chromium |
| `native-matrix` | 既有脚本内含固定的多浏览器矩阵，请省略 `--browser`；脚本会拒绝无法兑现的浏览器覆盖 |
| `node` | 无需浏览器的 JavaScript 测试，例如哈希逻辑 |

浏览器覆盖通过现有脚本的 `STUDIO_BROWSER`、`STUDIO_BROWSERS` 或 `STUDIO_ENGINES` 传递，不会把 Chromium 运行伪装成 WebKit。窗口尺寸与明暗主题仍由每个场景自行定义。较早场景的界面断言需要随产品行为维护，失败不能直接视为通过。

图片元数据回归使用 `tests/fixtures/image_metadata.py` 生成最小合成样例，经 `tests/support/webui_fixtures.cjs` 提供给浏览器；NovelAI、ComfyUI、A1111 与 WebP 导入分支不再因本地 `data/image/` 缺少真实图片而跳过。私人图库样本仅用于另行授权的额外验证，不进入仓库或安装包。后端复用 ComfyUI 运行环境和图库图片生成器分别位于 `tests/support/comfy_runtime.py`、`gallery_images.py`，无需从其他测试文件导入这些公共夹具。

`test_import_inspection.py` 和 `--webui import_inspection` 覆盖原图检查与入库的一致性，包括 NovelAI 常规／隐写参数、ComfyUI PNG／WebP、A1111 EXIF、无生图参数图片、读取失败及检查期间移除图片。检查请求使用原始图片字节，不创建导入暂存或画廊记录；用户手动修改在确认入库后保留。ComfyUI 分支与规则操作分别由 `import_batch_choices`、`import_snapshot_matching` 和 `node_rules` 覆盖。

## 隔离、超时和结果

对话工具回归覆盖工具定义中的模型选择与调用前提、同轮能力复用、模式参数/中文字段/数值约束、ComfyUI 持久任务与会话鉴权、任务恢复和显式幂等、结果来源说明、资产登记重试及复制部分成功。人格提示词和其他插件上下文不应被追加或改写。ComfyUI 使用假客户端暂停和释放执行、注入错误，并检查实际提交次数；这不代表真实服务商生图或真实 LLM 选型已经验证。

工具 Schema 的标准 JSON Schema 校验不能代替上游接口校验。`test_skills_like_contract.py` 额外检查普通模式与 `skills_like` 参数阶段的 OpenAI／Google 工具定义，确保字符串枚举不含空值；能力查询回归核对省略模式、两种模式筛选及内部空字符串兼容行为。这些是离线检查，不代表所有 Gemini 模型或中转接口已完成在线验证。

`test_tool_feedback.py` 核对图片查看与任务等待的参数边界在 OpenAI、Anthropic、Google 格式以及普通模式、`skills_like` 参数阶段中保持一致，包括资产编号必填、1～8 项限制、查看精度枚举和 0～30 秒等待范围；有效小数等待时间和省略可选参数仍可使用。

1.4.2 的投递入口回归应检查：请求准备钩子仅复制工具集合，保留所有名称、不注入系统提示词；仅本轮首次成功取得已登记生成资产后，且本请求具备 `image_studio_send_output` 时，隐藏本请求的 `send_message_to_user` 和 `pc_send_current_media`。普通模式和 `skills_like` 模式的可见与原始执行集合应一致受限，其他工具及全局工具定义保持原样。需覆盖通过任务查询取得结果、部分成功、资产登记失败后重取、后续失败不解除，以及下条消息恢复正常列表。能力查询、搜索、查看旧图、失败、pending 和缺少专用发送工具时均不得触发。发送说明应限定在本工具中；session 成功按有无文字给出避免重复的指引，workspace 和不确定投递不应声称已发送。这些检查验证状态边界与返回内容，不证明模型永不重复发送，也不构成按内容去重。

工具附图包装的回归入口为 `tests/backend/integration/test_agent_image_context.py`。使用隔离的宿主 runner 和假提供方，检查生成结果与已有图片查看的来源说明、同正文的重复调用、多张图片、混合其他工具及不支持图片输入的模型。须验证修改发生在下一次请求和压缩前，原消息及图片对象、`user` 角色和图片数据保持不变，旧历史与其他工具不受影响。结构不符、图片路径或调用编号不符、截断结果、取消及异常应保持原内容；还需检查重复安装、卸载、其他插件外层包装和不支持的宿主版本或签名。

查看 LLM trace 时，应检查工具执行后下一次模型请求的消息列表（Provider 接口参数为 `contexts`）。AstrBot 的工具日志及中间 `tool_call_result` 事件在包装修正前产生，仍显示旧说明不等于模型收到旧说明。自动化回归使用模拟结果，不调用真实 LLM、生图或发送服务；实机证据单独记录如下。

### AstrBot 4.30 兼容性

1.6.0 正式版在 AstrBot 源码 `a40a71592` 上通过 2,856 项 Python 回归、静态检查和安装包校验。在 AstrBot 4.29.4、4.30.0、4.30.5 三个正式标签上各通过 263 项工具集成测试。正式版 ZIP 在上述四个环境以及 4.26.5 上均完成独立初始化、接口注册及卸载。验证使用模拟服务，不调用真实生图接口或向聊天平台发送消息。

使用 `python scripts/verify.py --backend --astrbot-root /path/to/AstrBot` 指定宿主源码，分别验证旧版和新版。运行目录由脚本隔离。安装包需另行解压到独立目录，确认从该目录初始化插件，注册 61 个 Web 接口和 5 个工具，并能正常卸载。

- `test_service_and_tool.py` 使用当前宿主的沙箱模块和模拟文件传输，验证同一会话上传、下载及临时文件回收。
- `test_agent_delivery_scope.py` 和 `test_agent_delivery_rebuild.py` 覆盖普通模式与两阶段工具模式、按需创建的简略和参数列表、同批执行、后续请求及其他插件替换工具集合。
- `test_agent_image_context.py` 覆盖两种缓存文件名、缩放、拼图、图片省略、调用编号及图片序号错配。图片必须能被宿主实际解码。

AstrBot 4.26.5 的 Anthropic 工具转换只复制参数对象的字段和必填项，不保留顶层 `description`。这会影响能力查询和生图工具在参数阶段的整体说明；OpenAI、Google 格式以及字段级说明不受此限制。该版本的插件加载与文件传输可独立验证。

### 1.5.2 回归范围

2026-11-06 发布验证：完整 Python 回归 **2731 项通过**；239 个 Python 文件的静态与格式检查、126 个 JavaScript 文件的语法检查，以及正式安装包校验通过。仅出现宿主 `audioop` 和插件注册装饰器的两条既有弃用警告。

工具回归覆盖 Gemini 枚举兼容性、能力查询省略模式与两种模式筛选、内部空字符串兼容、资产编号必填及数量边界、查看精度枚举、等待时间上下限和可选参数行为。普通模式与 `skills_like` 参数阶段的 OpenAI、Anthropic、Google 转换保留相应约束。

浏览器定向验证使用 Chromium 与 WebKit，覆盖 1440px 桌面和 390px 触屏尺寸：参考图标题及右侧空白处不会触发按钮高亮或文件选择，上传按钮和键盘 Enter 正常；主题滑块标题点击或触摸可聚焦正确输入，不改变数值，方向键可调整该滑块。浏览器模拟不代替真实手机验证。

验证使用独立运行目录与模拟服务，未调用真实 LLM、生图或聊天投递。实机已核对同一修复代码的运行中工具定义和插件初始化；这不代表对所有 Gemini 模型或中转路径完成在线调用验证。数据库沿用正式 v4。

### 1.5.0 回归范围

2026-11-05 发布验证：完整 Python 回归 **2691 项通过**；236 个 Python 文件的静态与格式检查、126 个 JavaScript 文件的语法检查通过。出现两条既有弃用警告（宿主 `audioop` 和插件注册装饰器），无测试失败。

Chromium 的 `mode_defaults`、`logs`、`parameter_policy`、`request_preview`、`settings_discard`、`settings_identity`、`size_defaults` 七组浏览器场景全部通过，覆盖桌面与手机宽度；请求预览和放弃更改另覆盖 320px 窄屏。这些浏览器结果不代替真实 iPhone Safari 验证。正式安装包由构建脚本检查版本、必需运行文件、前端资源和数据排除规则。

本次验证使用隔离的 AstrBot 运行目录与模拟 Provider，不执行真实模型、生图或消息投递，也不修改宿主权限或旧会话。检查范围包括：

- 能力与目录查询只报告本次查询行为，生成指引以用户要求生图为条件；成功、部分成功、全部查询失败及空目录分别提供合适的下一步，能力复用规则放在操作说明之后。
- 注册后的实际工具 schema 包含 `references`、`messages` 的对象属性、枚举和数组约束，不改动其他插件工具；执行端继续校验互斥字段、参考图访问与投递格式。
- 参考图错误包含对应索引和字段；错误路径不触发生图，不静默丢弃无效的显式参考项。
- ComfyUI 空列表只报告当前会话的任务范围；没有原任务时不要求查询原任务，不声称其他服务商也没有生成。
- 生图 HTTP 拒绝、提交前检查、超时、响应解析与结果下载失败返回各自的 `request_status`；批次综合失败证据，保留部分成功图片，执行阶段 `ValueError` 不误报成提交前失败。工具返回区分 `validation_failed`、`upstream_rejected`、`generation_unknown`，并保留资产登记、投递未确认的既有边界。
- Agnes 三组模型预设、按模式构造请求和解析 URL／Base64 结果、参考图 Data URI、单张拆分、代理与失败状态。
- 分模式 Schema 默认值、类型与枚举覆盖，WebUI、能力查询、指令和执行保持一致；互斥模式使用同一请求键时不互相删除有效值，切换模型后尺寸回退到有效默认值。
- 自定义 JSON 的分模式模板、占位符及非法输入校验；请求预览复用实际构造、脱敏并展示分批，不调用上游生成接口。
- 日志等级、日期与类型筛选、分页、脱敏、保留清理及关闭后隐藏入口；放弃更改的确认与取消、主题恢复、列表排序以及重复 ID 的草稿隔离。

专用入口包括 `test_capability_contracts.py`、`test_capability_catalog.py`、`test_provider_failure_state.py`、`test_agnes_provider.py`、`test_mode_parameters.py`、`test_custom_json_preview.py`、`tests/backend/observability/` 及工具集成测试。这些回归验证代码行为和返回说明，不能证明真实 LLM 不再提前结束或使用无权限的代码工具；未新增内容去重或强制生图机制。Agnes 与 NovelAI 官方仍待可用账户完成成功生图验证。下面的 1.4.2 测试数量和实机记录属于历史版本，不计作本次正式版验收。

### 1.4.2 实机验证与限制

2026-09-20 在 AstrBot 4.27.4、`full` 普通工具模式下，使用真实私聊的配置、人格、历史及其他插件上下文完成一次文生图和 QQ 投递测试。测试请求经事件队列注入，使用真实 LLM 与默认生图服务；QQ 投递通过平台适配器的私聊主动发送接口完成，不覆盖 QQ 入站解析及被动回复的消息编号机制。

逐次采集实际 Provider 请求确认：

- 生成前、未查询能力而被拒绝后、完成能力查询后，两个冲突发送工具均保持可用。
- 唯一一次真实生成成功后，可用工具从 24 项减至 22 项，移除 `send_message_to_user` 与 `pc_send_current_media`。
- 下一次模型请求中的图片旁带有“由你调用生图工具生成”的说明，当前结果中的宿主原生发送建议已移除。
- 模型使用 `image_studio_send_output` 和 `asset_id` 发送原图，随后单独输出最终正文；图片与文字各投递一次，平台调用均正常返回，未出现重复发送。

本次只生成一张图片。模型最初跳过能力查询，由校验拦下并补查，没有额外调用生图服务。测试后恢复临时采集包装并移除辅助插件及其接口；私人会话、原始 trace 与测试辅助代码不进入仓库或发布包。自动化验证共 2496 项通过，静态检查与安装包构建通过。

上述实机样本不能保证模型以后始终正确理解图片来源，也不等同于客户端送达或已读回执。当时 `skills_like` 两阶段模式只覆盖独立工具集合，其他插件在请求钩子之后重建集合可能遗漏实际执行副本；该限制在 1.5.1 中通过绑定实际 runner 加固，不计入这次历史实机验证。旧会话中的提示词不自动清理。

### 1.5.1 回归范围

2026-11-05 发布验证：完整 Python 回归 **2721 项通过**；239 个 Python 文件的静态与格式检查、126 个 JavaScript 文件的语法检查通过。仅出现宿主 `audioop` 和插件注册装饰器的两条既有弃用警告。

五组浏览器场景全部通过：`logs`、`settings_masonry`、`gallery_display` 使用 Chromium 与 WebKit；`mode_defaults`、`parameter_policy` 使用 Chromium。日志覆盖 320／390／768／1440px，画廊覆盖桌面和 360／390px 窄屏，设置布局覆盖单列、双列、动态内容和窗口尺寸变化。检查包括页码选择条、日期框布局、折叠条目圆角、关闭日志后的入口隐藏、参数适用模式及卡片顺序；浏览器模拟不等同于真实手机验证。

验证使用独立运行目录与模拟服务，不调用真实 LLM、生图或聊天投递。正式安装包检查版本一致性、运行资源完整性和运行数据排除规则；数据库沿用 v4。Agnes 与 NovelAI 官方的成功生图仍待可用账户验证。

`test_skills_like_contract.py` 使用真实 AstrBot 的参数专用 ToolSet 及 OpenAI、Anthropic、Gemini schema 转换，检查工具总说明被移除后，默认模型选择、搜索后查参数、用户要求生图才继续生成、能力复用范围和附件路径说明仍然保留。

`test_agent_delivery_rebuild.py` 配合既有 `test_agent_delivery_scope.py`、`test_agent_image_context.py`，使用真实宿主 runner 与假提供方、假执行器检查工具集合被复制后的展示、参数和执行行为，以及当前事件隔离。发送限制在成功登记资产时生效，不能仅依赖参数 schema 或 `on_using_llm_tool` 抛异常；宿主会捕获后者并继续执行。本轮回归没有真实 LLM、生图接口或聊天发送，不证明模型一定继续生成或正确选型。

### 陪伴插件兼容性核查

2026-11-05 检查陪伴插件 7.1.0（提交 `527bd907`）源码及隔离模拟，未修改陪伴代码或发送真实消息：

- 陪伴的请求钩子优先级为 `250000`，在 Image Studio 之前完成工具注入及原生发送包装。其 runner 实例包装继续调用原方法，可与 Image Studio 的类级 `step` 包装串联；包装后的发送工具仍叫 `send_message_to_user`，名称过滤有效。
- 使用陪伴真实实例包装与 Image Studio 新逻辑共同运行 `full`、`skills_like` 的隔离模拟，生成与专用发送可执行，同批旧发送工具被拒绝，共享目录未改变。另检查三种响应形态及流式／非流式共六个场景：第二阶段直接答复时，陪伴会清除旧草稿，没有额外释放；宿主允许这一阶段返回文字，因此只查能力后停止仍可能与模型选择有关。
- 陪伴群聊 `group_tool_profile=lean` 主动清空第三方工具，查询、生成及资产发送都会不可用。默认 `full` 和 `standard` 保留这些工具；这与 AstrBot 的 `skills_like` 是不同设置，Image Studio 不绕过该策略。
- 陪伴自身图片工具启用时，系统说明要求生成图通过缓存路径和 `send_message_to_user` 投递，尚未明确限定自身 `image.*` 结果。与 Image Studio 成功后使用 `asset_id` 和 `image_studio_send_output` 的约定存在冲突。语音提示也可能继续引用最初存在、随后被隐藏的原生发送工具。应在陪伴侧限定说明适用范围，而不是由 Image Studio 改写其他插件提示。
- 陪伴的发送保护激活后，群聊 `skip` 或图文附言命中禁词可静默丢弃整条消息并返回 `None`；隔离模拟已复现。Image Studio 目前无法据此识别未投递，因为正常 AstrBot 发送也可能返回 `None`。普通工具执行阶段该保护通常尚未激活，此项是有条件的回执兼容问题，不是常规纯图发送必然失败；本次未增加跨插件回执协议。
- 未发现陪伴将 Image Studio 工具附图当作新的用户附件，或改写正常配对的工具结果来源说明的逻辑。陪伴的相邻文字去重不覆盖图片及图文混合消息，也不能作为 Image Studio 的重复发送保证。

每个浏览器场景都启动自己的 `tests/support/webui_harness.py`，使用系统临时目录和自动分配的 `127.0.0.1` 端口；不复用运行中的部署服务。调用方已有的 `STUDIO_TEST_URL` 会被忽略。测试服务使用假图片提供方，场景中的远程接口采用固定结果或拦截，不需要真实 API Key。

验证结束、检查失败、超时或按 `Ctrl+C` 都会终止本次启动的测试服务及子进程，并清理测试服务的数据目录。截图、测试生成的样例及服务日志保存在 `dist/verification/` 的独立子目录中，可用 `--artifacts-dir` 指定其他位置；这些文件不会进入安装包。

每项检查或浏览器场景默认最多 600 秒，服务准备最多 60 秒。较慢环境可以显式调整：

```bash
python scripts/verify.py --webui comfy_provider --browser webkit --timeout 900 --startup-timeout 90
```

静态检查只覆盖 Git 识别到的已跟踪及未忽略源码，跳过第三方 `vendor` 文件，执行 `ruff check --select F,E9`、`ruff format --check`、`node --check`，以及暂存/未暂存改动的 `git diff --check`。不会自动格式化或修复文件。

如只需单项 Python 回归，仍可以直接运行：

后端测试按 `comfyui/`、`gallery/`、`providers/`、`storage/`、`config/`、`integration/`、`tooling/` 分组；测试文件名和参数化用例保持一致。Python 共享路径由 `tests/support/paths.py` 提供，移动测试不改变插件根目录定位。

```bash
studio_repo="$PWD"
studio_source_root="${ASTRBOT_SOURCE:-$(dirname "$studio_repo")/AstrBot}"
studio_test_workdir="$(mktemp -d)"
(
  cd "$studio_test_workdir"
  ASTRBOT_ROOT="$studio_test_workdir/astrbot-runtime" \
    PYTHONPATH="$(dirname "$studio_repo"):$studio_source_root${PYTHONPATH:+:$PYTHONPATH}" \
    python -m pytest -q "$studio_repo/tests/backend/integration/test_capability_search_tool.py"
)
```

退出码 `0` 表示所选检查全部通过；`1` 表示依赖、检查或超时失败；`130` 表示用户中断。报告验证结果时，应注明所选场景和浏览器，不能将模拟提供方的通过等同于真实服务商生图验证。
