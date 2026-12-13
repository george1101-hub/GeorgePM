---
name: pm-prototype
description: 把确认需求做成可交互原型，或迭代、验收已有原型及其评审工作台。Use for interactive prototypes, localized UI revisions and prototype review. 不接管生产服务实现。
---

# GeorgePM · 交互原型

按用户语言说明当前输入、设计方向、演示边界与能实际验证的结果。沿用项目规范及已确认的选择，优先复用已有组件。没有品牌规范时简述自行选择的依据。默认交付离线单页 HTML，按需改为工程入口并注明依赖。

## 先按范围取材料

- **只评审**。只读检查给定页面或成品，列状态、复现动作、实际与预期、来源和影响。缺运行条件时说明静态结论的局限。
- **局部改动**。核对当前基线、相关 REQ/AC 与实际组件，追到共享实现和所有受影响入口。保留其他平台、路由、外壳和冻结项目。只读下表相关细则并定向回归，结论限本次改动。
- **新建或完整验收评审工作台**。读取 [工作台合同](references/workbench-authoring.md)、[结构化规格](references/workbench-shell-contract.json)、[实现与回归](references/implementation.md) 和 [覆盖表](references/coverage-and-review.md)。默认保留演示 Demo、评审原型、UI List 和真实文档入口。当前用户明确限定为小样或指定其他形态时写清差异。
- **未确认的需求**。先整理关键缺口。获授权的探索稿标明假设。只有影响范围或结果的冲突才需再确认。

| 涉及内容 | 执行时读取 |
| --- | --- |
| 参考复用、路由、状态与冻结 | [实现与回归](references/implementation.md) |
| 外壳、页面树、三栏或缩放 | [工作台合同](references/workbench-authoring.md) 与 [滚动隔离](references/scroll-isolation.md) |
| 移动预览、设备切换 | [移动预览](references/mobile-preview-chrome.md) 与 [框体样式](assets/mobile-preview-frame.css) |
| 编号、详情卡与 UI List 定位 | [共享注释接入](assets/annotation-pointer/integration.md)，加载核心、适配器和样式并在成品验证 |
| 完整交付或审计 | [覆盖表](references/coverage-and-review.md) 与 [可执行审计](references/visual-rule-audit.md) |

## 每次改动都要守住的边界

1. 从任务交接与活动文件核对版本、摘要、角色、平台、页面与排除项。有效产品决议约束范围，确认的非占位原型细化交互，设计系统约束样式。显式模拟按确认需求判断。冲突列出来源，不按文件新旧猜选。
2. 让需求、组件、状态、说明与任务清单共享稳定编号。明确区分参考中实际观察的部分和新增适配。弹窗通常是页内状态。关闭时说明仅可阅读，打开后再定位真实锚点，跳转同页说明保留当前状态。
3. 标出模拟身份、示例数据和未接服务。示例记录不修改实际余额、权益、库存或次数。多入口同一规则用相同判断，提交前复核对象及有效期。失败保留可恢复输入，成功后复查列表与下一次操作。
4. 用最终文件实际测主路径、异常、退出、键盘和受影响布局。中间窗口与缩窄再恢复都要测。区分实测、静态和未执行。没有浏览器只交未验证草稿。验收结果绑定被测版本，改源后重验受影响项。
5. 输出入口、覆盖、模拟边界、证据与未决项。未经授权不写外部服务、不部署。阶段三只在已授权时继续。
