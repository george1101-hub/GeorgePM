# 从复盘到可复验的改进

v0.3.0 保留三阶段的调用名。下表按问题对应到实际入口、工具和测试。案例经过通用化，不携带项目配置、业务代码、私有地址或客户数据。

| 复盘发现 | 在哪里处理 | 怎样验证改进 |
| --- | --- | --- |
| 把运营建议误作硬上限，把预览隐藏误作生产下线 | [阶段一范围与决策](../skills/pm-define/references/scope-and-decisions.md) | 只给出“建议两小时”，检查是否凭空拒绝两小时零一分钟。另查直接访问、刷新与历史恢复 |
| 规则覆盖多入口，切账号、换对象或过期后可能沿用旧状态 | [原型状态与多入口](../skills/pm-prototype/references/implementation.md) | 分别走进入、确认前变化、重复提交、成功后刷新。示例时钟固定，真实账号与周期需另测 |
| 参考只观察到失败页，新做的成功态容易被当作已观察事实 | [覆盖表](../skills/pm-prototype/references/coverage-and-review.md) | 每个状态分开标注，检查示例值是否流入配置，演示记录是否改变真实统计 |
| 工作台与项目断点不同，首尾窗口通过，中间宽度顶栏挤列 | [工作台合同补充](../skills/pm-prototype/references/workbench-authoring.md) 和 [审计测试](../tests/test_workbench_audit.py) | 合成页扣除侧栏后，容器宽 320 与 560 时按钮同排，440 时故意换行。审计必须只在中间尺寸报错。具体尺寸仅用于此测试 |
| 弹窗消失后旧高亮残留，重新打开会错误选中 | [真实共享组件](../skills/pm-prototype/assets/annotation-pointer/annotation-pointer.js) 和 [浏览器测试](../tests/review-resources.mjs) | 隐藏时不可定位，打开后从说明按 Enter 滚到目标，关闭再开不恢复旧高亮。仅滚出视口时仍可定位 |
| 注释工具重新嵌入后仍沿用旧的业务来源摘要 | [嵌入工具](../skills/pm-prototype/assets/annotation-pointer/embed_annotations.py) 和 [测试](../tests/test_annotation_embedding.py) | 相同来源重复生成保持一致。改变正文后旧摘要校验失败，重新嵌入产生新的来源摘要。指定的桥接脚本缺失也要失败 |
| 在长表格上滚轮到不了文档末尾 | [阅读样式](../skills/pm-deliver/assets/reading-boundary.css) 和 [浏览器测试](../tests/review-resources.mjs) | 鼠标停在表内，横向滚表、纵向到正文末尾并返回。在内存中恢复旧隔离方式，验证滚动确实被拦截 |
| 沿用数量相同，但验收被换了需求或改了文字 | [交接检查](handoff-check.md) 和 [正反例](../tests/test_handoff.py) | 错挂同数量编号、漏事件、把允许改成拒绝，都应失败并指向差异 |
| 只改截图却重写旧规则，或把历史验证移到新文件 | [增量与核验](../skills/pm-deliver/references/revision-and-evidence.md) | 对照允许变化的字段、各图原始来源和挂载前后摘要。仅重测受影响路径，保留历史结果的原版本 |
| 准备文件、上传、回读与登记被混为一次成功 | [分发交接](../skills/pm-deliver/references/revision-and-evidence.md) | 以“文件已核实但登记失败”为演练，只处理登记，避免重复上传。插件不执行自动发布 |

## 如何在自己的项目里使用

可在交付后提出这样的请求。

> 请复盘这次取消流程。按需求、原型、交付列出同一条规则在哪里发生偏差，哪些已有指引没有真正执行，哪些只适用于这一个项目。给出最小修复、可复现的失败和一个正常对照。先出复盘，不改共享配置。

可直接复用 [复盘表](../skills/pm-deliver/references/revision-and-evidence.md)。表中前两列描述建议如何处理，第三列给出检查方法。实际运行过的范围以 [验证记录](../VALIDATION.md) 为准。
