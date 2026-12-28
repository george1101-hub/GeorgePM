# 可选的三阶段交接检查

从包根目录运行，Python 3.10 及以上，无第三方模块。使用 UTF-8 的 Markdown 工作稿。原项目格式不同时可以沿原格式人工核对，无需为了这一步改造历史文档。

```sh
python3 scripts/check_handoff.py --example
python3 scripts/check_handoff.py prd.md
python3 scripts/check_handoff.py prd.md coverage.md
python3 scripts/check_handoff.py prd.md coverage.md delivery.md
```

## 按编号找原文

```sh
python3 scripts/check_handoff.py --example --trace AC-004
python3 scripts/check_handoff.py --trace REQ-001 prd.md coverage.md delivery.md
```

只提供 PRD 也可以查。传入一个源稿中已定义的 REQ、AC 或 EP，按完整编号匹配。查 REQ 会带出所属的验收、事件和分行覆盖。查 AC 或 EP 会保留所属需求、该编号的定义和直接引用它的下游行，包括错挂行。只有实际提供的阶段才有结果。

读取 `trace.requirement` 和 `trace.rows`。每行的 `stage`、`table`、`at`、`fields` 分别给出阶段、表名、文件名与行号、对应单元格。查询会在本地输出匹配行的全部列。只需检查一致性时省略 `--trace`。工具仍检查所有传入的表，其他编号有错时整体仍返回 FAIL。查不到源编号也会失败。

## 看两版需求之间改了什么

```sh
python3 scripts/check_handoff.py --baseline previous-prd.md prd.md coverage.md delivery.md
python3 scripts/check_handoff.py --example --baseline examples/meeting-room/previous-prd.md --trace AC-004
```

`--baseline` 接受一份单独的旧 PRD。工具先检查它的标记表，再用稳定编号比对新旧需求、验收和事件的所有表列。行顺序、列顺序和同一需求内 AC 列表的排列不影响结果。列名变化、正文变化、编号迁移都会显示。未标记段落和历史下游文件不在比对范围。

`baseline` 包含旧稿文件名、摘要和 `changes`。每一项列出编号、变化类型（added / removed / modified）、变动列名与新旧位置。新增项没有旧位置，移除项没有新位置。差异清单不输出两版正文。删除编号只能说明它从现行表中消失，需核对撤销依据及仍在引用它的入口。

**变更和错误分开看。** 新旧两版各自有效、当前三份文档一致时，结果可以是 PASS，同时列出变动。旧稿无效、当前交接漏项或验收文字冲突都会失败。对比 [示例旧稿](../examples/meeting-room/previous-prd.md) 时，应看到 REQ-001 的需求描述和 AC-004 的 Then 发生变化。结合 [交接示例](../examples/meeting-room/README.md) 判断授权、影响与回归范围。

## 只检查标记的现行表

将标记原样放在对应表格前一行，可隔空行。下面各表在对应文件中只出现一次。表头顺序可调，可加业务列。示例见 [评审稿](../examples/meeting-room/stage1-prd.md)、[覆盖表](../examples/meeting-room/stage2-contract.md) 和 [交接片段](../examples/meeting-room/stage3-delivery.md)。

| 工作稿 | 标记 | 必需列 | 检查内容 |
| --- | --- | --- | --- |
| 需求 | `<!-- georgepm:requirements -->` | REQ, AC | 每个需求一行，至少一条 AC，与验收表双向相符 |
| 需求 | `<!-- georgepm:acceptance -->` | AC, REQ, Given, When, Then | 每条验收一个所属需求，前置、动作、预期必填 |
| 需求，可省略 | `<!-- georgepm:events -->` | EP, REQ | 每个事件一个所属需求，不涉及时整表省略 |
| 原型 | `<!-- georgepm:coverage -->` | REQ, AC, EP | 按需求合并多行，核对验收和事件归属及遗漏 |
| 交付 | `<!-- georgepm:delivery -->` | REQ, AC, EP | 再次对照源稿，防止跨需求错挂 |
| 交付 | `<!-- georgepm:acceptance -->` | AC, REQ, Given, When, Then | 对照原需求，逐条检查归属与验收三列原文 |

标记在阅读模式下不可见。使用单行带首尾竖线的普通表格，每列分隔线至少三个短横，表后留空行。正文里的竖线写成 `\|`。表格放在文档顶层，代码围栏内的示例会被忽略。这里不解析复杂 Markdown、嵌套块、HTML、合并单元格或多行内容。

ID 写成 REQ-001、AC-002、EP-03 或 REQ-Web-1 等，不加格式符。多项用顿号或逗号分隔，空事件写短横线。覆盖和交付允许同一 REQ 按状态拆行，每行至少含一条验收或事件。一个验收或事件需要覆盖多个需求时，本工具的单归属表不适用。未生效提案、旧验收及撤销记录放在标记表外。有意更改验收时先核对决议和版本，再同步源稿与下游，别为消除差异直接改预期。

## 如何读结果

正常返回 0。内容不一致、文件不可用或格式不支持返回 1，命令用法错误返回 2。JSON 含文件摘要、计数与差异，定位到表行的错误含文件名和行号。比较时去掉单元格两端空格，正文变化仍需人工裁决。

PASS 只表明指定表内的编号、关系和继承的验收原文一致。未模拟能力也可以有正确的映射。工具无法判断源稿是否获批、未标记内容是否遗漏、界面能否正常使用或服务是否可用。运行前先选对有效基线，运行后仍需按场景验证。
