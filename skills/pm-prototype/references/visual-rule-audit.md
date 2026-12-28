# 阶段二视觉规则的真实消费审计

修订身份：`VISUAL-CONSUMER-20261109`。用于当前任务明确要求生成、修复或验收阶段二外壳；不自动修改冻结原型、全局包、运行时、验证器或记忆。

## 生成与验收的同一份映射

把当前规范与用户覆盖编成“规则条款 → 元素语义角色 → selector/状态 → Expected → Actual → 通过/失败/不适用”矩阵。Expected来自规则/已授权覆盖，不能从现有CSS反抄。节点ID、文件哈希、字段非空、源重建一致只是身份/结构证据；样式声明或140ms字符串不等于可见行为通过。

父级、主级、叶级是授权路由模型的展示角色，和元素能否点击无关。给可跳转父菜单应用主级样式，不因用了a/button就降成叶级；一级、二级、三级以及必要深层节点逐类核字号、行高、字重、颜色、缩进、竖线、尾控件和文本可用宽度。只对本轮真实平台验证，不增加端或推广项目树宽。

标题上距3.2px作用于**编号＋标题整个heading组**，从卡片内容上缘量到该组布局盒上缘；编号和标题仍同一基线。工作台字体需检查最终子元素，body字体不能覆盖旧壳在编号等元素上显式设置的等宽字体。

展开文字/箭头的视觉高16px、宽随内容，44×44是居中的**透明命中覆盖层**。它不参与正文行盒高度或强制换行。正文后有足够空间时同行，空间不足才自然换行；同时测实际段落行盒、最后字到控件的距离、伪元素几何与中心/四边真实点按，不能把button.getBoundingClientRect达到44×44当通过。内容卡可定位/点击时，命中覆盖层不误触父卡或邻近操作。

有状态箭头通过已有节点状态更新或经实测等效方式产生140ms可见过渡；跨状态重建节点导致直接跳到终态不算过渡。记录中间帧、终态及节点连接性；减少动态时按显式媒体偏好豁免中间帧。

右卡、编号、pointer、定位入口和UI List共用已有适配器的documentOnly/target及共享渲染判据。Sandbox从`AnnotationAdapters.sandbox({...AnnotationPointerHost,model,getState}).getItems()`取当前结果；适配器未就绪先只读，加载后刷新。必须展开实际共享host配置（包括getTarget），不能另造默认target解析。目标须连接且布局宽高均大于0，自己或祖先滚动可达的屏外目标允许；零面积wrapper须通过实际host映射真实组件，否则只读。不能只凭moduleOdId对应DOM存在就造定位。 共享判据一致与目标完备分别验收：就绪后本场景应展示的组件必须有正面积target，不能把缺目标自动降只读当通过。Expected可按已确认需求列requiredTargetIds；requireTargets:true同时要求所有非documentOnly适配器条目具备目标。例外仅以allowedMissingTargets:[{id,reason}]逐项明确，不由missing状态自动生成。

原生href、普通点击、冷打开、刷新及历史往返消费同一已授权路由ID/参数解析结果。有效目标不能只在preventDefault点击分支里正确，直接打开却忽略子路由。未知/范围外目标按项目已明确策略处理；版本概览仍是工作台画布，不新增业务路由。 完整规范URL往返以外，还须用合法surface但缺node/origin/context的入站地址与矛盾旧会话来源交叉验证，按项目已确认的默认来源契约解析，不清业务数据；项目默认video等不得全局硬编码。此类缺参数入站可用项目专项浏览器检查补齐，不假称当前routes接口已覆盖。

三栏主文分别给人读关键条件/动作/结果、具体操作与预期、实现约束/联动/未接入边界；来源、字段、完整状态/异常放展开或既有技术资料。逐组件核实，不粘贴不相关页面的模板；已声明同规则来源的共享组件可复用同一正文，不把这种复用误判为错。自动检查只发现原始字段泄漏/机械复制等可观测问题，语义审阅仍需独立完成。

自动适配以**顶栏及左右面板占位后真实中央scrollport**的可用宽、高两轴取min；完整产品框都在中央边界内。手动缩放可在中央独立滚动，宿主和侧栏不跟着滚，顶部/左右文字不随产品缩放。覆盖宽矮、窄矮、高窗及mode/resize/auto→manual→auto恢复；不写死项目手机尺寸。

## 可执行浏览器审计

```sh
node scripts/audit-stage2-workbench.mjs --html /abs/index.html --mapping /abs/mapping.json --output /abs/audit.json --rules /abs/workbench-shell-contract.json --playwright /abs/playwright/index.mjs
```

不安装依赖；通过 `--playwright`、`STAGE2_PLAYWRIGHT_MODULE` 提供已存在 Playwright 模块，或使用正常可解析的 `playwright` 包。只读被测HTML，报告写调用方指定路径。报告绑定HTML/mapping/rules哈希；这些哈希不代替规范检查。报告PASS仅覆盖配置中的实际断言，不能冒称整个阶段二全部规范通过。完整矩阵必须逐条注明已测、未测或有依据的不适用。

mapping结构见`visual-rule-audit.schema.json`。可含`readyGlobals`、`viewports:[{width,height,actions}]`、`setup`、`cases`。动作只含`{call,args}`、`{click}`、`{hover}`、`{key}`、`{resize:{width,height}}`／`{resize:"initial"}`、`{waitMs:0..1000}`；call为当前页面已存在全局函数的点路径，不另实现产品状态机。每个case必须有id/clause/kind；actions在该case前执行，minWidth/maxWidth用于显式布局分支。数值CSS默认0.05容差，几何默认1 CSS px，二者分开。

Expected里的单值可写`{"$rule":"docs.title_group_margin_top"}`引用`--rules`中字段。Expected不能从被测页面反推；用户覆盖应在项目映射中记录来源、替代字段和验证范围。

### 开始前与读报告

- 每个 case 使用唯一、非空的 `id`，`clause` 写明规则依据。省略 `viewports` 时运行 1600×900。显式提供时至少列出一组正整数宽高。每个动作只执行一个操作，连续操作拆成多个数组项。
- 先按 [映射结构](visual-rule-audit.schema.json) 检查文件，再看运行结果。脚本在启动浏览器前解析 `$rule` 并校验实际断言。报错路径如 `toolbar.expected.css.font-size`，可直接定位到 case 和字段。
- 退出码 `0` 表示有实际执行且通过，`1` 表示检查未通过或审计中断，`2` 表示参数、输入、映射或浏览器启动出错。先核对退出码和本次报告中的 `status`。映射解析或浏览器启动出错时会写入 `ERROR` 及 `error`，参数不全、输出与输入重合时不写文件。
- `minWidth` 和 `maxWidth` 按该 case 执行动作前的实际视口判断。前一项调整窗口后，下一项沿用调整后的尺寸。`resize:"initial"` 可恢复本轮起始尺寸。未命中分支会保留 `NOT_APPLICABLE` 行，并列出当前宽度和对应边界，所有宽度都没跑到的 case 列入 `uncoveredCases`。存在有效执行时，需逐项解释没跑到的分支或补测。全部分支跳过会报 `NO_APPLICABLE_CASES`，不能据此验收。

### 断言边界

- `styles` 默认只测有布局面积且实际显示的目标：排除 `visibility:hidden/collapse`、自身或祖先 `opacity:0`，以及不参与布局的节点。仅滚出视口的正常布局目标仍可测；子元素明确覆盖继承的 `visibility:hidden` 为 `visible` 时按实际显示判断。需要检查隐藏态样式时显式设置 `includeHidden:true`。默认筛选后没有目标会报告 `NO_MATCHING_TARGET`，不能用隐藏旧页的样式充当当前画面证据。
- 样式映射至少包含一条有效断言。`css` 使用 CSS 属性原名，如 `font-size`。值可为数字、字符串、非空候选数组或比较对象。比较对象只支持 `equals`、`min`、`max`、`contains`（字面子串）、`notContains`（不区分大小写的正则）。浏览器读到空属性值时报告 `MISSING_CSS_PROPERTY`，检查拼写与当前状态后再测。
- `box` 可测 `width/height/x/y/top/right/bottom/left`，也可加 `min` 或 `max` 前缀，如 `maxHeight`。`children` 只统计有布局面积的直接子元素。`count:0` 可明确要求零项。`sameRow:true` 或 `equalWidths:true` 未找到可测子元素时失败。要核对多个控件是否都在场，请同时写明 `count`。单独提供 `rowCenterTolerance` 不会执行同行断言。
- `transition` 保留点击前起始角，并在触发后读取 after-change 样式的时长，按实际 `transform` 属性取值，匹配 `transition-property` 中最后一个 `transform` 或 `all`，并按 CSS 规则循环较短的时长列表；没有匹配属性时为 0。其他属性（如 `opacity`）的时长不能替代旋转时长。起始角、中间帧、终态及节点连接性继续分别检查。
- `locatability` 逐个核对卡片、适配器条目及明确要求的 ID。卡片或条目的 ID 为空、重复、缺少对应项都会失败。`allowedMissingTargets` 只豁免指定 ID 的目标缺失，仍须有对应卡片和适配器条目。目标和祖先都必须显示，透明度为零或 `visibility:collapse` 时不可定位。仅滚出可见区的正常布局目标仍可定位。
- `viewport-fit` 按 [激活画布合同](workbench-authoring.md) 核对映射中的中央端口、当前激活画布和所列工作台控件可见且有布局面积，通过浏览器检查与视口的有效交集，排除被上层滚动或裁剪容器完全裁掉、隐藏或透明的目标。有交集仍需另查局部裁切和其他元素遮挡。概览态可隐藏旧产品框，但 `frame` 必须映射到当前可见概览；不固定选择隐藏产品框。`fitInside:false` 仅允许中央手动溢出，不豁免可见性；故意检查隐藏态的样式请用 `styles` 的 `includeHidden:true`。
- `viewport-fit` 会合并 `chrome` 列表与 `expected.chrome` 中的选择器。任一目标缺失会报告 `MISSING_CHROME_TARGET`。例如 `"chrome":{"#toolbar":{"fontSize":"16px"}}` 放在 `expected` 内即可核字号。数字字号使用 `cssTolerance`，默认 0.05，设为 0 可精确核对。
- `documentation` 按页面与页签组合检查可见卡片。隐藏的旧页卡片不计入本页，主文隐藏按 `EMPTY_MAIN_TEXT` 处理。某个组合没有卡片或卡片缺少对应的 ID 时，报告内会指出该页面与页签，避免其他组合有内容就掩盖漏测。

### case接口

- `styles`：`selector,pseudo?,expected:{css:{"font-size":11,"font-family":{"notContains":"mono"}},box:{minHeight:44}}`。可用expected.children:{count,equalWidths,sameRow}检查等宽页签/标题同行。全部匹配的可见元素都测；includeHidden可显式包含折叠元素。CSS条件支持数值、字符串、候选数组及equals/min/max/contains/notContains。
- `flow`：`paragraph,text,toggle,expected:{lineHeight:16,visualMaxHeight:16,hit:[44,44],marginLeft:7.2}`。text/toggle是段落内selector，实际逐卡滚到可见后测最后行/行盒、自然内容宽及透明区域五点真实点击（aria-expanded前后必须变化）。可用fixtureRemainingWidth:45和fixtureText创建同款临时DOM样例，核剩45px时不因44px最小按钮宽被迫换行，测后移除；fixture只测布局/命中，原控件负责功能点击。naturalWidth与clickEdges默认true，可按实际控件显式记录不适用。
- `transition`：`trigger,selector,pseudo?,expected:{duration:140,from:0,to:90,stableNode:true,intermediate:true}`。在同一浏览器任务内触发并用RAF采帧，不通过手动把状态切到终态伪造动画。支持现有控件的0→90变形；其他重点动效应补项目专项。
- `locatability`：`cards,model?:"#sandbox-model",getState:"getSandboxState",hostGlobal?:"AnnotationPointerHost",idAttribute?:"data-requirement-id",locatableClass?:"is-locatable",number?:".requirement-number",expected:{numberRequired:true,keyboardRequired:true,requireTargets:true,requiredTargetIds:["confirmed-required-id"],allowedMissingTargets:[]}`。使用共享Sandbox适配器，不复制项目自己的canLocate逻辑；Web等不要求数字的项目将numberRequired设false。
- `viewport-fit`：`frame,port,chrome?:["selector"],expected:{fitInside:true,hostNoOverflow:true}`。扣掉中央端口border/padding后测四边。manual场景使用fitInside:false、localOverflow:true；chrome可配expected.chrome各selector的fontSize以证不缩工作台文字。
- `routes`：`routes:[{id,selector,expected,actions?}],readers,expected:{history:true}`。readers如`{"surface":{"global":"getSandboxState","invoke":true,"path":"surfaceId"},"type":{"global":"ProjectPrototype.state","path":"dimensionType"}}`。逐route对比点击/原生href冷开/刷新及可选历史前后；historyKeys可选回退前需保持的当前语义状态键，stateTimeoutMs控制有界就绪等待，避免断言不相关页面缓存被清空。只消费本地file href，不打开外部业务。Expected包含足以区分同页不同状态的字段。测试会重新载入本地HTML；页面自己的脚本与资源仍会执行，调用前确认被测页仅包含获准的本地模拟与资源。脚本不修改输入HTML，不提供网络隔离。
- `documentation`：`pages:["id"],navigateCall:"ProjectWorkbench.navigate",tabs:[{id,selector}],cards,idAttribute?,main,evidence,forbiddenMainPatterns?,sharedComponents:[{pattern,reason}],expected:{duplicateMinChars:40,maxMainLength?}`。采三栏主文/展开分层；跨不相关组件主文或同组件跨页签连续复制片段达到诊断长度时失败，共享族必须明确pattern及同源理由。40仅为可配置复制诊断阈值，不是产品文案长度标准；不提供maxMainLength就不硬限字数。仍须逐组件人工语义复核。

## 真实前向验证

先在可恢复旧产物上观察有意义失败，再在当前修复候选上用同映射验证通过；只改检查器的预期来迁就现有CSS不算修复。保留before/after、调用入口、实际输出与负例。固定原生校验继续保留，新增审计不放宽其验证器；没有覆盖的条款必须明确未测。只更新authoring规则不意味着已打开应用会话热加载，也不自动迁移其他冻结项目。
