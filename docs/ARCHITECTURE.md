# 目录与职责

后端按职责归入 `backend/`，插件入口委托页面接口、指令编排和能力查询组装。数据库、配置格式、外部 API 地址和工具名称保持原有约定。内部 Python 导入路径已迁移，不保留根目录兼容副本。

```text
main.py                         AstrBot 注册、生命周期、入口及事件适配
backend/
  config.py                     配置读取、规范化、持久化
  models.py                     请求/结果结构、模型配置与参数策略
  api/
    routes.py                   WebUI 路由目录
    comfyui.py                  工作流导入、检查、任务查询与提交接口
    settings.py                 配置读取、保存、回滚及工作流配置写入
    generation.py               生图、参考图上传、服务商发现与额度
    gallery.py                  图库浏览、收藏、删除、导出与外部状态
    imports.py                  导入预检、上传票据、提交与编辑
    preferences.py              浏览器主题与图库偏好 Cookie
    logs.py                     日志筛选、分页详情与清空接口
  commands/
    parser.py                   无宿主依赖的指令参数解析
    handler.py                  指令编排，显式注入事件图片解析等依赖
  tools/
    capability_catalog.py       服务商/模型发现、批量选择
    capabilities.py             完整能力载荷组装
    schemas.py                  本插件图片工具的嵌套参数定义
    image_context.py            本轮工具附图来源说明与宿主包装适配
    delivery.py                 当前请求的发送入口限制与实际执行集合绑定
  generation/service.py         生图校验、批次、并发、结果登记与复现
  generation/concurrency.py     服务商、模型与官方账号共享限流
  generation/comfyui_runtime.py  ComfyUI 生图、图库、会话任务与恢复协调
  generation/preview.py          自定义 JSON 请求预览，复用校验与请求构造
  observability/
    store.py                    每日业务日志、脱敏、筛选、保留与清空
    http.py                     请求和响应日志，图片与 Base64 摘要
    integration.py              生图、页面操作与系统事件记录
  comfyui/
    catalog.py                  节点事实、解析/执行指纹及语义目录组装
    rules/node_adapters.json    控件布局、种子契约与来源依据
    rules/prompt_analysis.json  提示词流向、条件处理与成图节点语义
  providers/
    executor.py                 服务商调度和长期客户端实例
    errors.py / http.py         共用错误、HTTP 校验及图片响应读取
    discovery.py                模型发现与能力提取
    openai_images.py / gemini.py OpenAI / Gemini 图片协议
    agnes.py                    Agnes 模型预设、参考图与返回格式协议
    nai_direct.py / custom_json.py NAI 第三方及自定义请求协议
    comfyui/
      client.py                 ComfyUI HTTP/WebSocket 协议
      workflows.py              执行图规范化、参数绑定、执行计划
      job_store.py              任务/修订事务、会话查询、引用、归档及清理决策
      job_manager.py            异步任务生命周期、有界等待、恢复与关闭
      job_files.py              文件校验、共享图片写入及旧缓存操作
      job_types.py              任务状态、期限和快照校验
      storage.py                当前任务正文编码与还原
      imports.py                图片/JSON 导入结果适配
      ui_sync.py                仅同步明确写入的界面控件，兼容位置与具名值
      global_seed.py            已知全局种子提交钩子的映射与回写核验
      output_metadata.py        运行结果回写核验及 PNG 工作流元数据修正
    novelai/
      client.py                 官方生成/额度请求、Vibe 缓存与编码锁
      protocol.py               官方接口请求/响应处理
      catalog.py                模型能力目录
      inputs.py                 高级输入处理
      inpaint.py                蒙版与重绘合成
  gallery/
    store.py                    统一异步入口、修改锁、仓储组装与缓存修订
    context.py                  共用路径、数据库连接策略及外部异常回调
    imports.py                  导入、编辑、合并和批次收据事务
    queries.py                  图库查询、详情与媒体读取
    records.py                  生成记录、收藏、删除及导出事务
    assets.py                   资产、引用和临时保护
    external_records.py         外部图库索引与权限校验
    metadata_records.py         元数据缓存及回填
    storage.py                  当前图库正文编码与轻量投影
    maintenance.py              配额、清理和健康维护
    projection.py               参数投影和检索字段转换
    errors.py / constants.py    存储错误类型和共享规则
    external.py                 外部图库扫描及来源适配
    timestamps.py               外部图片的时间判定
  metadata/
    parser.py                   元数据解析的公共入口
    common.py / readers.py      共用解码、时间识别和图片字段读取
    novelai.py                  NovelAI 字段及隐写数据
    stable_diffusion.py         SD 参数文本
    comfyui/
      parser.py                 工作流遍历与生成参数提取
      graph.py                  从界面图读取已知控件与连线
      candidates.py / evidence.py 提示词候选、显示快照及证据核验
      user_rules.py             手动文本流声明、约束与规则指纹
  parameters/exchange.py        参数复制、导入与复现草稿映射
  media/                        图片格式/编码/缩略图/文件名及文件辅助函数
  database/schema.py            数据库正式/开发版本和迁移
  database/payloads.py          共享压缩正文、owner 引用与垃圾回收
  database/maintenance.py       完整磁盘统计、备份轮换与受控空间回收
  database/migrations/          固定版本正文转换及可续跑的图片布局迁移
    images_layout.py           旧 history 图片目录转为 images，协调文件与路径事务
  ui/                           浏览器主题、图库偏好的传输格式
pages/image-studio/
  app.js                       页面启动、生图与图库/详情协调
  parameters.js                模式参数解析、默认值与选项校验
  logs.js / logs.css           日志查询、过滤与详情显示
  components/                  通用展示、平衡布局算法与弹窗生命周期
  settings/controller.js       配置草稿、参数行为编辑、设置布局及保存流程
  settings/external-sources.js 外部来源配置
  gallery/controller.js       图库操作和详情参数展示
  gallery/imports.js           导入队列、图组编辑和快照缓存
  gallery/metadata*.js         浏览器图片元数据读取和参数展示
  comfyui/controls.js / .css   工作流配置与编辑
  comfyui/node-rules.js / .css 手动文本节点绑定、预览与规则管理
  novelai/controls.js / .css   官方参考图、角色与重绘输入
  vendor/                      随包附许可证的第三方静态资源
tests/
  backend/
    comfyui/                   工作流解析、执行与任务恢复
    gallery/                   图库、导入与外部来源
    providers/                 Provider 协议与高级输入
    observability/             日志脱敏、保留与业务事件记录
    storage/                   数据库、正文与存储维护
    config/                    配置、参数行为与默认值
    integration/               指令、工具及跨模块生成流程
    tooling/                   安装包与验证入口
  webui/                       浏览器场景
  support/                     隔离服务和数据库升级样例
  fixtures/                    可重复生成的最小图片元数据样例
scripts/                       验证入口和发布包构建
```

## 入口与依赖

`main.py` 保留 AstrBot 的插件类、装饰器和注册签名。插件不注入系统提示词；`on_llm_request` 只复制并记录本请求的工具集合，准备阶段保留所有工具名称。独立副本避免后续调整影响全局集合或下一条消息。调用前的模型选择、入参和资产使用约定写在各工具描述中，动态状态及下一步只由相应工具结果返回。能力工具调用 `query_capabilities(settings, ...)` 获取载荷，再由入口维护本次事件和配置修订的能力查询状态；返回说明明确限定当前用户消息、已查询的 `model_ref` 及 `query_modes`。修改生成参数值不要求重新查询，新事件或插件配置修订改变后则需重新查询。搜索摘要不会授予直接生成的权限。纯载荷模块不导入插件入口或 AstrBot 事件。

`backend/tools/schemas.py` 在 AstrBot 解析并注册本插件的工具后，复制其参数 schema 并补全 `references` 和 `messages` 的对象字段、枚举及数量约束；能力查询和生成工具还将阶段判断与查询复用范围保留在参数对象的 `description` 中，模型选择及附件使用说明保留在对应字段中。AstrBot 的 `skills_like` 第二阶段清空工具总说明，但继续传递参数 schema，因此这些调用前提仍然可见。仅处理本插件刚注册的能力查询、图片生成与发送工具，不替换宿主解析器或其他插件定义。服务端继续执行互斥字段、会话授权和文件校验，参考图错误返回对应 `reference_index`、`reference_field`，不能仅依赖模型遵循 schema。

能力与目录结果明确说明本次查询没有生成图片或提交任务，下一步以“用户要求生图时”为条件，不把查询能力当作生成请求。`next_action` 先给当前步骤的操作，再说明能力复用；这不改写前面已经完成的生成状态，也不强制 Agent 继续生图。

生图后的发送入口选择由 `backend/tools/delivery.py` 按当前事件管理：首次成功登记并返回生成结果的 `asset_id` 后，确认本请求有可用的 `image_studio_send_output`，再仅对本请求隐藏 `send_message_to_user` 和 `pc_send_current_media`。请求先使用独立的 ToolSet，记录其公开工厂方法生成的副本；共享的 `step` 包装在每步开始时额外绑定实际 runner，识别请求与运行上下文中的工具集合。`skills_like` 在 AstrBot 4.30 之前用 `_skill_like_raw_tool_set` 执行工具，在 4.30 起直接使用请求的 `func_tool`，按需缓存展示列表 `_light_tool_set` 和参数列表 `_tool_schema_param_set`。生图成功时重新读取这些字段，隔离其他插件替换的新集合后再过滤，保留工具对象、处理函数及集合子类；不向集合补回任何工具。缺少可用的专用发送入口时保留其他投递路线。任务查询取得生成结果及部分成功结果走同一条件；能力查询、搜索、查看旧图、失败和 pending 不触发。发送限制的状态独立于图片说明适配，`asset` 返回模式也生效。状态不写入配置或数据库，后续失败不会解除已生效的本轮限制，下个事件使用新请求的正常工具列表；宿主或其他插件的全局工具定义保持原样。

最终正文与产物附言的约定仅放在 `image_studio_send_output` 的工具说明中：普通最终正文直接输出，`plain` 仅用于必要附言。发送结果只有在 session 投递成功后才根据有无文字给出避免重复的指引；workspace 结果只表示复制，未知投递状态不声称已发送。这不新增消息内容指纹、投递去重或全局对话约束。

能力结果与执行共享 `ImageModel.parameter_default`，工具默认值依次读取 `default_override`、兼容字段 `default`、模型默认值。参数按已查询模式过滤，并保留适用模式、数值边界与可空标记；界面说明中的相同数值范围不重复发送。`default/all/model/search` 保留同一默认模型标记，选择顺序由工具描述统一约定：用户明确指定、对应模式默认、明确能力缺口时的替代模型；各查询结果的 `next_action` 只指引当前查询的下一步，不重复整套规则。`model_refs` 每次最多 20 项，重复模型只返回一份完整契约，`input_indices` / `requested_refs` 保留各成功输入的对应关系；错误仍按原输入索引返回。

ComfyUI 的模型说明保留管理员提示词说明，用 `prompt_contract.required` 表示是否绑定生成工具的 `prompt` 参数，`reference_slots` 只公开配置名称、从 0 开始的参考图序号、图片/蒙版类型及必填状态，不公开节点图。内置使用说明不推翻用户默认选择；未知 NovelAI 型号不自动宣称支持自然语言，也不引导读取未返回的 `novelai_capabilities`。能力查询的 `asset_policy` 仅说明当前返回方式，资产处理规则由相应工具描述和实际结果说明；附图说明直接对应 AstrBot 显示的 `[Image from tool ..., path='...']` 标记。

生成结果和已有资产查看结果先返回来源说明，再附视觉内容，避免把框架包装的工具图片误认为用户上传。部分成功由执行结果明确标记，普通 warning 不改变成功状态；生成、画廊记录、资产登记和投递分别处理失败。普通服务商生图后的画廊/参考清理失败保留输出；资产登记失败的 `result_` 恢复编号只在当前事件有效，ComfyUI 则使用持久任务恢复。查看和投递仍校验资产所属会话，但不要求模型能力查询；批量复制先完成全量授权与格式校验，再逐项写入并报告成功路径和失败项。

`backend/tools/image_context.py` 在运行时包装 AstrBot 的 `ToolLoopAgentRunner.step`，不修改宿主文件。`on_agent_begin` 将状态绑定到当前插件实例、事件和 `run_context`；生成及查看入口登记本插件实际返回的 JSON 正文、图片索引及资产编号。原 `step` 正常耗尽后，在下一轮请求与上下文压缩前，只校验上下文末尾的本次工具调用组：工具名称、正文、调用编号、图片序号与缓存图片路径均须对应，文件名可含宿主追加的 UUID 后缀。附图标记须与相邻图片的 `image_url.id` 对应；宿主明确省略图片时保留省略原因，缩放或拼图时按预览标注。全部验证通过后，原位删除工具正文中宿主追加的原生发送建议，并在图片标记旁补充生成结果或已有图片查看的说明与 `asset_id`。原消息和图片对象、`user` 角色、图片数据与宿主其余提醒均保留；不扫描旧消息或改写其他工具的内容。

沙箱文件上传和下载仅在实际传输时加载 `get_booter`，优先使用 `astrbot.core.astr_agent_runtime.computer.computer_client`，该路径不存在时使用 `astrbot.core.computer.computer_client`。本地工作区操作不需要沙箱模块。

安装要求 AstrBot 4.x 及已知的异步生成器签名；版本或签名不匹配则不安装。结果被截断、结构或图片对应关系不符时放弃本步改写、清除待处理状态并记录一次警告，不读取或修改宿主溢出文件。取消或异常不会应用未完成结果。重复安装不叠加有效处理；卸载时仅在类方法仍为自身包装的情况下恢复原方法，若其他插件已加外层包装则只停用自身层，保留外层包装。这一适配不扩大工具集合过滤范围，也不改变旧会话。

宿主会在 `step` 结束前输出工具日志和中间 `tool_call_result` 事件，因此这些位置可能仍含原始包装文字。图片说明的验收位置是下一次模型请求的消息列表；原生工具事件不能单独证明模型收到的最终内容。1.4.2 已通过一次真实链路测试，直接确认后续模型请求收到替换后的图片说明与工具列表；此适配不改变多模态接口的消息角色，单次结果也不能保证所有模型始终正确理解来源。验证方式、两阶段工具集合加固及其他插件兼容性边界见 [测试说明](TESTING.md)。

各 API 控制器通过构造参数接收配置读取函数、存储、服务获取函数等明确依赖。每次请求读取当前设置，避免保存配置后仍使用旧快照；不通过继承或全局状态访问插件实例。`SettingsAPI` 使用原有设置锁完成持久化与回滚，成功后调用入口的配置应用函数更新运行服务。`ImportsAPI` 管理待上传项目与批次锁，`GalleryAPI` 管理导出下载票据，插件维护与关闭流程显式调用它们。

`routes.py` 仅集中登记现有路径、方法、处理函数和描述。处理函数继续经过插件入口的薄包装；不改变宿主提供的认证、上下文绑定或返回格式。

`backend/` 子包的 `__init__.py` 保持轻量。内部调用使用明确的相对导入；测试引用相应的新模块，避免根目录转发层和模块别名掩盖循环依赖。

`backend/comfyui/` 的声明不依赖 Provider 执行或图库解析器。两份内置规则集中在该目录，显示节点的输入与缓存字段只在 `node_adapters.json` 声明，解析语义引用它。读取元数据使用明确的读取字段，写回界面使用经过验证的布局和约束，用户文本规则不获得控件写入或种子执行权限。解析指纹只覆盖实际读取的规则，种子执行约束与源码说明等无关变动不会使解析缓存失效。

Provider 调度通过显式适配函数和长期客户端组合；共用 HTTP/图片读取与专属协议分开。NovelAI Vibe 缓存、失败缓存和并发锁随客户端存活，不在每次请求重建。ComfyUI 文件组件不打开数据库、也不决定资源是否过期；任务仓储持有事务和引用决策，异步任务管理器只负责任务生命周期。

`ProviderError.request_status` 根据实际失败阶段区分 `not_submitted`、`rejected` 和默认的 `unknown`。本地预检可以确认未提交；生图 HTTP 4xx（408 除外）标记明确拒绝，5xx、超时及响应/结果下载失败保守标记未知。Vibe 编码可能已经产生费用，失败仍保留未知状态。批次保留逐请求状态并归纳，执行中的 `ValueError` 不会冒充提交前校验错误；已取得的部分图片继续返回。工具入口据此返回 `validation_failed`、`upstream_rejected`、`generation_unknown`，不解析错误字符串判断状态；已有的 `asset_registration_failed` 与 `delivery_unknown` 继续独立处理。

对话中的 ComfyUI 请求由入口调用 `ComfyRuntime.submit_agent()`，并通过 `image_studio_task` 接回 `inspect_agent()` 或 `list_agent()`；WebUI、指令和对话共用原任务管理器。提交与查询返回内部任务对象，入口只向模型暴露状态、进度、恢复信息和最终图片资产；最近任务列表直接使用轻量投影。`job_manager.wait(..., timeout_seconds=...)` 到期返回当前状态，调用方取消等待也不取消工作流。恢复仅调度同一持久任务，已有远端请求不会因工具超时而重复提交。

`list_agent()` 的空结果只代表当前会话没有可查询的 ComfyUI 任务；返回说明不推断其他服务商是否生成过图片，也不把一次查询当成提交。等待和恢复仍必须提供已有的 `task_id`。

图库通过通用删除后回调通知生成协调层核对已发布结果，回调在图库提交及释放锁后执行。任务仓储自行判断恢复依赖和共享文件引用；回调失败由统一维护重试，图库不依赖 ComfyUI Provider 实现。

## 页面状态

前端保留原生 JavaScript 模块工厂与既有加载顺序。通用弹窗拥有自己的打开/关闭与退出动画状态；导入模块拥有上传队列、编辑草稿和受容量限制的快照缓存；设置模块拥有配置草稿、已保存基线和保存/重读队列。它们通过明确回调访问导航或当前选中图片，不持有整个应用状态。

脚本与样式入口集中在 `pages/image-studio/index.html`，日志页面由独立的 `logs.js`、`logs.css` 负责。参数行为编辑及设置布局由设置模块负责；详情与设置共享平衡布局算法，各自管理观察器与调度。图片缓存和手势交接的状态归属保持不变。

自有静态资源使用与插件版本一致的 `1.6.0` 缓存标识，避免升级后旧脚本与新资源混用；第三方库保留自身版本号。

图库列表、详情导航和图片缓存仍由 `app.js` 协调，既有手势、模糊背景与媒体复用组件沿用原边界。此处保留紧密相关的状态以避免跨组件转交期间重置缓存或丢失手势。后续可依据实际新增功能继续提取，不以文件行数作为唯一拆分目标。

1.3.1 的画廊使用 `gallery/list?light=1` 获取不含图片字节的列表，立即展示卡片占位，再通过既有单图接口加载预览；未指定 `light` 的调用保持兼容。列表请求使用修订号防止迟到响应覆盖当前页，图片加载使用独立页面会话和最多四个并发请求，优先处理可见及邻近卡片。预览复用详情页的图片身份、缩略图版本缓存及请求去重；同页刷新保留 DOM，过期页面只停止待执行图片任务，已发出的 bridge 请求不再更新旧卡片。

1.3.2 的触屏主图增加 `gallery/image/<id>?detail=display&max_edge=...`。显示预算根据屏幕适应尺寸和 DPR 选择 768／1024／1536／2048 桶；返回的 `width/height` 保持原图逻辑尺寸，`display_width/display_height` 表示实际显示图尺寸。`backend/media/display.py` 在线程中生成去除元数据、保留透明度的 WebP，并发最多 2 个，编码缓存限制 16 MiB／48 项；资源状态在缓存使用前和返回前重新检查。原有 preview、original、下载及参考图接口保持契约，不新增持久缓存文件或数据库迁移。

手机和平板的详情、灯箱复用同一显示图缓存，放大时才请求原图，缩回时恢复显示图。灯箱闲时队列每轮只启动一个阶段，详情的主图升级避开活动手势。`media-objects.js` 将高清原图的 base64 在线程中转为 Blob URL；不支持 Worker 时按块处理并让出主线程，URL 由灯箱会话持有，远离当前图片或关闭时释放。显示用 URL 不进入原图数据缓存，也不作为下载或参考图内容。双击倍率按 fit 计算，解码缓存同时限制 8 项和估算 32 MiB RGBA 像素占用；这些预算各自独立，不代表浏览器总内存上限。

导航反馈独立于图片处理队列。详情页分别记录请求目标与主图已绘制的图片身份，换图时及时替换前景，只有已显示同一图片的清晰度升级才等待闲时；不能因命中缓存保留旧图直到滑动层撤除。浏览器尚未完成主图解码时，已落地的滑动层继续覆盖旧前景，后续触摸仍可立即接管；冷图可交接至明确的占位图。灯箱图片条跟随 PhotoSwipe 已确认的 `potentialIndex`，在主图弹簧动画结束前即可更新组别、选中项并按帧居中，下载目标与权限使用同一索引；滑动取消后跟随组件恢复。图片条保留同一玻璃容器，未缓存缩略图仍通过受限闲时队列读取。

## 持久化边界

`StarTools.get_data_dir` 仍是运行数据目录入口，配置、数据库文件 `history.sqlite3`、任务修订和资产编号沿用原约定。本地原图与参考图统一放在 `images/assets`，预览缓存放在 `images/thumbnails`；旧 `history/assets`、`history/thumbnails` 由独立的 `database/migrations/images_layout.py` 在首次初始化时迁移。外部图库原图保留来源路径。

图片布局迁移先预检冲突和符号链接，校验后通过链接或复制准备目标文件，再用单一事务更新资产、预览和 ComfyUI 已知图库路径，提交后清除已核验旧副本及空目录。迁移日志支持中断续跑，未知旧目录内容保留；日常统计兼容新旧布局。这一文件与路径转换不增加数据库修订；当前数据库为正式 v4，插件版本为 `1.6.0`。

`GenerationStore` 保留异步调用、原修改锁、缓存修订和取消保护。同步事务整体移入对应仓储，仓储共用 `GalleryContext`，不创建独立修改锁，也不通过代理访问整个 store。跨仓储调用以显式服务回调传入，数据库连接仍由原事务发起者持有。ComfyUI 任务继续使用同一图库数据库和原任务状态机，结构迁移由 `backend/database/schema.py` 集中处理。

对话任务授权使用 `comfy_jobs.request_json.agent.scope_hash`，与可选的调用身份展示字段分开；归档仍保留该哈希和请求标识。仓储在展开正文前按会话范围过滤，无绑定的旧任务不会被自动授予对话权限。显式 `request_id` 与会话哈希共同派生任务 ID，复用已有 `BEGIN IMMEDIATE` 事务和请求指纹校验实现幂等；未提供标识的请求仍独立执行。新增任务查询和恢复接口只使用现有 JSON 字段，不改变正式数据库 v4、不触发结构迁移。详细行为见 [ComfyUI 接入](COMFYUI_IMPLEMENTATION.md)。

1.3.x 的数据库正式基线为 v3，已发布迁移保持不变。1.4.0 使用正式 v4：任务、图库和元数据仓储通过 `database/payloads.py` 共享不可变正文，各自持有引用；`gallery/storage.py` 维护轻量投影与按需展开，`providers/comfyui/storage.py` 管理任务编码。正式 `v3 → v4` 的结构、正文和版本在同一备份保护的事务内提交；细节见 [开发与发布维护](DEVELOPMENT.md)及[存储生命周期](STORAGE_LIFECYCLE.md)。

`database/migrations/v4_storage.py` 沿用开发阶段冻结的正文转换契约，不调用日常业务仓储、当前解析器或可变投影代码。版本转换中相似的编码代码属于有意冻结的历史契约，不能随当前业务重构一起改写。正式 v4 将存储结构和图组标题纳入同一发布迁移；最终 4-dev.2 核验及备份后只转换版本标记，不重复编码正文。

图组标题保存为 `generations.title`，与模型名称、提示词及解析投影独立；`POST gallery/title` 经过图库修改锁只更新该列，列表与搜索直接读取。前端 `gallery/controller.js` 管理单个内联编辑器，确认后更新当前卡片，取消不提交；空标题仍回退到原来的模型／来源显示。

`GenerationConcurrency` 由主生成服务持有并随当前设置调整；ComfyUI 执行视图通过构造参数借用同一组件。历史任务和临时工作流不会用快照重新覆盖当前并发上限，异常和取消仍释放已占用的所有层级。NovelAI 官方相同账号继续共用串行限制。

元数据中的 ComfyUI 图分析用于展示和导入参数识别，执行图校验与绑定仍在 `providers/comfyui/workflows.py`。两者保留独立语义，不能把展示用的近似图直接视为可执行工作流。

解析器 10 的显示快照匹配从其关联输出端口向下游追踪，只纳入通向所选保存节点的连线与节点类型，允许该输出上游的提示词来源变化。前端继续校验观察节点与快照来源，遇到歧义不自动选择。普通文本候选和保存输出的匹配仍使用整个保存分支指纹；元数据版本回填更新匹配信息并保留人工覆盖，不改变数据库结构或执行工作流。

解析器 11 将显示快照证据识别放在条件摘要之前。`metadata/comfyui/evidence.py` 按采样阶段与正反向分别汇总文本，只补全已知编码器直接读取的未解析输入；观察节点、文本输入、已知条件链及采样器到所选保存节点的 API/UI 连线需一致且启用。只接纳唯一有效工作流回写，不将候选注入通用静态求值器；未知转换、API 备用值和冲突快照保持手动。直接采用的状态为 `snapshot`，组合或不同阶段保留 `summary`／`partial`，`prompt_sources`／`negative_prompt_sources` 保存使用位置与观察来源，`freshness` 仍为 `unverified`。清零条件不贡献文本，也不标记自动采用；同一编码器在不同链路中的证据独立核验。

解析器 12 将节点字段、控件顺序、已知条件组合和观察节点声明集中到内置 JSON，图遍历、证据核验、冲突与深度限制继续在代码中执行。用户绑定只支持有限的字面值、原样传递、明确拼接和显示回写；直接读取的结果为 `declared`，`prompt_sources` 保留规则身份及用户声明来源。显示快照可以经过已声明的有限文本关系抵达编码器，但未经绑定的节点仍中断自动识别。

安装包显式要求入口和关键后端文件，`backend/` 默认只收集 Python 运行文件，内置规则 JSON 为单独白名单文件；用户规则留在数据目录。打包测试检查遗漏、符号链接、临时数据排除，并在隔离目录从解压包导入全部模块，防止测试意外依赖源码工作区。开发用 npm 依赖、测试、日志和缓存不进入插件包。

## 维护约定

按模块职责新增实现，宿主注册签名集中在 `main.py`；无状态功能不要反向依赖存储入口。保留事务和异步生命周期边界，再考虑进一步拆小。通过统一验证入口检查工具注册、接口、持久化及对应浏览器场景，避免在结构整理中混入生成行为、配置格式或数据库版本变更。
