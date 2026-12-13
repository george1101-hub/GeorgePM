# 注释共享组件接入

本目录的 `annotation-pointer.js` / `.css` 负责圆点、实线及箭头；`annotation-adapters.js` 只映射现有模型和宿主生命周期。两种适配器均不复制业务文案、不生成第二份DOCS、不截获产品点击。所有接口在同一浏览器文档中使用，不使用eval或Function。

## 标准沙盒：生成新的工作副本

```sh
python3 assets/annotation-pointer/embed_annotations.py --html /path/to/project/候选原型.html --adapter sandbox --output /path/to/project/候选原型-注释工作副本.html
python3 assets/annotation-pointer/embed_annotations.py --html /path/to/project/候选原型-注释工作副本.html --adapter sandbox --check
```

`--new PATH`是`--output PATH`的别名。目标须是不同于输入、尚不存在的新文件，父目录须已存在。工具拒绝封存/snapshot目录、OD插件目录、原生sandbox包及直接全局技能目录；符号链接按真实路径判断。不覆盖输入或已有输出，不安装、发布或更新原生包。

工具把CSS放入head，把资源清单、core、adapters、可选host桥接、boot依次放在全部原脚本之后。只移除和重建本工具拥有的六个ID：

- `annotation-pointers-style`
- `annotation-pointers-resources`
- `annotation-pointers-core`
- `annotation-pointers-adapters`
- `annotation-pointers-host`（可选）
- `annotation-pointers-boot`

已嵌入的工作副本可再作为输入生成另一个新副本；相同资源与桥接的转换保持幂等。其他脚本、样式和产品内容逐字保留。`--check`逐一比较本目录三个资源的实际字节SHA、标签属性、manifest、host摘要及精确boot正文/加载顺序；不是只数DOM。它不执行JS，缺宿主hook会在boot运行时明确抛错。

**锁版边界：** 默认boot是项目扩展。锁版宿主可能禁止附加样式/脚本；本工具不修改或放松原生validator，不宣称原生通过。仅可在当前项目已有获准扩展通道中接入，并登记三个资源、host、boot摘要；按该通道核原生保持性和负例。没有这种通道时，只生成/评估候选工作副本，不改锁版输入或OD包。

## 标准Sandbox桥接API

按顺序加载CSS、core、adapters后：

```js
const pointers = AnnotationAdapters.installSandbox();
pointers.refresh();
pointers.select('home-r1', {source: 'host'});
pointers.inspect();
pointers.destroy();
```

默认读取：

- `script#sandbox-model`的JSON，以及`window.getSandboxState()`。
- `#preview-content`内当前surface的requirements/moduleOdId；document-only、无锚点和当前迭代carried项不造标注。
- `#preview-scroll`作为viewport；H5优先当前可见`.project-phone`作为frame，否则使用当前surface。Web使用当前surface。
- 右栏`#requirement-list`内的稳定`data-requirement-id`，或原生`makeOdId('requirement', id, 全模型索引)`；最后只允许当前选中卡兜底，不按显示编号猜DOM顺序。当前原生模板使用全模型flat索引。

bridge将`bindDocs=false`，保留原生DocPanel事件；保存原`selectRequirement`，防止core与原生回调递归或重复选择。它接替`window.renderMarkers/updateMarkerPositions`，包装已有`selectRequirement/selectSurface/setViewMode/setPlatform/setZoom/setPreviewScroll/renderAll`，清空并隐藏/inert旧`#marker-layer`。core监听自身所需滚动、缩放和DOM变化，不再加第二个全局观察器。

再次install会先destroy旧实例。destroy恢复旧marker层属性和仍由本bridge持有的全局函数，再调用旧renderMarkers重建原生标识；其他工具之后接管的函数不被覆盖。

可选参数：`model/getState/viewport/frame/product/getTarget(requirement,surface)/getDoc(requirement,surface)/selectRequirement(id)`覆盖非标准宿主；`subscribe(refresh)`可返回取消订阅函数。`getScopeKey()`允许覆盖默认`version::platform::surfaceId`，切scope清旧线、红框与Web计时。core的`color/gap/webGap/diameter/hitSize/opacity/zIndex/side`等展示配置原样透传；模型getter仍由adapter产生。

`AnnotationAdapters.sandbox(options)`仅返回core配置，适合显式调用`AnnotationPointers.create(...)`。`installSandbox`返回`refresh/select/inspect/destroy`，不修改模型、验收ID或业务数据。

## DOCS/UIMAP宿主

DOCS和非标准Sandbox必须用本项目内的`--host-script /path/to/project/annotation-host.js`显式声明现有hook。该文件只桥接既有getter和生命周期，不重建文案或绘制箭头。例如：

```js
window.AnnotationPointerHost = {
  getView: () => existingState.view,
  getPlatform: () => existingState.platform,
  getMode: () => existingReviewEnabled ? 'review' : 'browse',
  getDocs: () => DOCS,
  getMap: () => UIMAP,
  getDoc: (view, index) => existingDocCard(view, index),
  viewport: () => document.querySelector('.stage'),
  frame: () => document.querySelector('.product'),
  product: () => document.querySelector('.product'),
  onSelect: (id, meta) => existingAnnotationSelection(id, meta),
  // 纯状态变更未触发DOM更新时，接既有render完成事件。
  subscribe: refresh => existingRenderSubscription(refresh)
};
```

```sh
python3 assets/annotation-pointer/embed_annotations.py --html /path/to/project/DOCS候选.html --adapter docs --host-script /path/to/project/annotation-host.js --output /path/to/project/DOCS注释工作副本.html
```

上述`existing*`必须替为真实宿主变量/函数，不是可直接运行的产品实现。缺`getView/getPlatform/getMode/getDocs/getMap/getDoc`、viewport或frame会明确报错。`getDocs()`可返回完整DOCS或当前`{ui:[]}`；`getMap()`可返回完整UIMAP或当前数组。`getDoc(view,index)`返回现有卡片Element，不返回复制文本。

`AnnotationAdapters.docs(options)`返回core配置；`installDocs(options)`负责创建和可选订阅，返回`refresh/select/inspect/destroy`。item的id是`view:(ui.id或index+1)`，number沿用ui.number或原index+1，保留`view/index`供已有回调映射；例如`screen12:1`和`screen123:1`相互独立。UIMAP为null或document-only时只留说明。

可选`revealTarget(item,{source})/revealDoc(item,{source})`沿用既有定位方法；不提供时core只滚最近可滚动祖先，不调用scrollIntoView推动宿主。`onSelect(id,{source})`默认不改变业务；如需回写原注释选中态，由宿主显式映射。已有DocPanel点击事件的宿主应设`bindDocs:false`并在该事件里调用`pointers.select(id,{source:'doc'})`，避免两套监听。

## 必需验收

资源摘要检查只是接入证据。还须真实浏览器核圆点—实线—箭头终点、内滚动与缩放、隐藏/裁切/空锚点、密集单线、双向定位、Web计时、H5常驻、减少动态和destroy清理。另核原产品点击、路由、焦点、验收契约和原生保护边界。不得把文件可读或资源SHA相同称为实际界面验收通过。

## 公开包适配

嵌入清单只记录输入文件名及完整摘要，不把机器上的绝对路径写进交付 HTML；完整路径如需追溯，保存在项目本地验证记录。资源检查仅核字节与顺序，不证明宿主接入或交互通过。

## 复用时的来源核对

`sourceSha256` 以去掉本工具自有标签后的完整 HTML 字节为准。未改动的副本可重复嵌入，其他内容变化后旧清单不再匹配。先核实改动再从当前有效输入生成新副本，避免把旧测试结果当作新版本证据。指定 `--host-script` 时，检查会要求该桥接存在且字节一致。默认 Sandbox 启动会把实际使用的配置暴露给 `window.AnnotationPointerHost`，便于工作台审计读取。

## 同页弹窗与动态目标

让目标 getter 在每次渲染时返回当前节点，关闭时返回空或将条目标为 documentOnly。宿主在打开、关闭和替换内容后调用 refresh()。关闭期间保留只读说明，禁止假定位。目标消失后清除悬停、选中和计时，再次打开不自动选中上次的目标。仅滚出可视区的真实节点仍允许从说明定位。UI List、说明操作和键盘入口应使用相同判断。
