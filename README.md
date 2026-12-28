# GeorgePM

[![GeorgePM Tests](https://github.com/george1101-hub/GeorgePM/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/george1101-hub/GeorgePM/actions/workflows/tests.yml)

**把一个产品需求从评审稿带到可操作的原型，再交给研发和测试。**

[English](README.en.md) · [离线示例](examples/meeting-room/README.md) · [复盘改进](docs/retrospective.md) · [版本记录](CHANGELOG.md) · [验证范围](VALIDATION.md) · [贡献流程](#贡献与许可)

GeorgePM v0.5.0 提供三个可独立使用的 Skill。适合产品经理、设计师、开发和测试共同维护同一版需求。可以直接从一处修改或一个问题开始，不必每次重做整个流程。

## 先试一个会出错的预约

下载并解压后，用浏览器直接打开 [demo.html](examples/meeting-room/demo.html)。在「松间」预约 **11:00–12:00** 会遇到冲突。把开始时间改成 **11:30**，上一场恰好结束，这次就能预约。再取消下午的预约，看原时段能否重新使用。刷新恢复初始记录。

![离线会议室示例，左侧选择时段，右侧核对日程和预约记录](docs/images/meeting-room.png)

这个例子里，“相邻时段允许创建”叫作 **AC-004**。从 [需求规则](examples/meeting-room/stage1-prd.md) 可以追到 [表单与状态](examples/meeting-room/stage2-contract.md)，再到 [交付验收](examples/meeting-room/stage3-delivery.md)。示例模拟单人操作，真实并发、权限与持久化另行验证。

## 看一段录屏，解释两次冲突

[8.4 秒无声录屏](examples/meeting-room/booking.mp4)里，第二次和第三次提交的时间相同，结果却不同。把它和当前需求一起交给能读取视频的助手，问「哪次冲突是因为时间重叠？哪次是因为刚刚预约成功？给出时间点。哪些结论还需要服务端验证？」

[用 GPT-6.3 Astra 评审访谈、录屏和长任务](docs/recording-review.md) · [查看三个时间点的答案](examples/meeting-room/README.md#读懂同一个时段的两次结果)。也可以只用文字和浏览器完成练习。

## 追一条验收，看看哪一版改了规则

在解压后的目录运行下面这条命令。只需 Python 3.10 或以上版本。

```sh
python3 scripts/check_handoff.py --example --trace AC-004 --baseline examples/meeting-room/previous-prd.md
```

示例旧稿把首尾相接算作冲突，现行稿允许创建。输出中的 `baseline.changes` 会列出变动的需求和验收字段，`trace.rows` 会标出 AC-004 在三份文档里的原文和行号。即使当下三份表都一致，你仍能发现相对旧稿的变化。

也可以直接问「AC-004 为什么允许创建？给出需求、原型和交付依据，说明服务端还有什么没测。」[看交接示例](examples/meeting-room/README.md) · [用自己的资料比对](docs/handoff-check.md)

## 一句话选对入口

同一个预约场景，可以问三个不同的问题。无需写阶段名。

| 直接问 | 对应入口 | 应该得到什么 |
| --- | --- | --- |
| 访谈里有人提议两场之间留十分钟，会上只定了改提示。哪些要写进需求？ | `pm-define` | 提示改动和待评估的建议分开，原预约规则保留 |
| 刚才预约成功了，为什么又说被占用？看得出动效顺不顺吗？ | `pm-prototype` | 按时间点核对输入、反馈和记录变化，标出录屏无法证明的部分 |
| 交付稿还写着相邻时段冲突。旧报告通过了，新版 AC-004 能签吗？ | `pm-deliver` | 定位规则差异、适用版本和待复测条件 |

只要译文、纪要或视频时长时，直接处理该任务。原先的创建、局部迭代、完整交付和点名调用都可继续使用。

**如果短问没有选中技能**，可以明确点名，或将[项目选择规则](docs/project-routing.md)合并到目标项目已有的 `AGENTS.md` 或 `CLAUDE.md`，保留原有内容。该文件可单独复制到尚无项目指令的目录并按宿主命名。插件不会自动改写配置。[Codex 的技能说明](https://learn.chatgpt.com/docs/build-skills)解释了为什么部分版本默认只列名称和位置。

## 按现在的工作选入口

| 入口 | 适合什么情况 | 可以直接这样问 |
| --- | --- | --- |
| [pm-define](skills/pm-define/SKILL.md) | 想法收敛、PRD、只审需求或增量变更 | 只审这版 PRD，找出“建议”被写成硬限制的地方，给出会被误拦的例子。 |
| [pm-prototype](skills/pm-prototype/SKILL.md) | 新建原型、局部交互与评审工作台 | 只修确认弹窗的取消与重开，保留原有样式和其他页面，复测键盘与同页定位。 |
| [pm-deliver](skills/pm-deliver/SKILL.md) | 交付规格、验收、已有资料问答或交付复盘 | 根据当前交付资料回答 AC-004 是否已在服务端验证，引用文件和原文，缺证据时直接指出。 |

需求阶段按已知材料澄清边界。完整原型阶段提供演示、评审原型和 UI 工作任务清单，页面树、产品画布与说明卡共享编号。交付阶段按产品、设计、开发、测试共用的版本组织可供 AI 读取的项目资料。各岗位都可以据此查规则、看界面和追溯验收。工具间的自动同步需另行配置。

![作者既有工作流的脱敏评审原型，页面树、产品画布与三类说明](docs/images/stage2-sandbox-split.png)

上图来自作者 2026 年 10 月 23 日的真实原型，经脱敏处理。[配图说明](docs/visual-examples.md) 另有线框布局示意。完整评审外壳由模型按工作台规范生成，离线会议室页面仅演示业务交互。

## 安装

[公开仓库](https://github.com/george1101-hub/GeorgePM) · [GitHub 已发布版本](https://github.com/george1101-hub/GeorgePM/releases/latest)

要试指定版本，请使用该版本解压后的根目录，保留隐藏目录。下方的 `/absolute/path/to/GeorgePM` 换成包含 `plugin.json` 的实际路径。若已经有同名来源，先确认它指向的版本，避免同时加载同名 Skill。

**Codex CLI**

```sh
codex plugin marketplace add "/absolute/path/to/GeorgePM"
codex plugin add georgepm@georgepm-marketplace
```

**Claude Code CLI**

```sh
claude plugin marketplace add "/absolute/path/to/GeorgePM"
claude plugin install georgepm@georgepm-marketplace
```

从 GitHub 添加来源时，可把第一条命令里的路径换成 `george1101-hub/GeorgePM`，拿到的是远端内容。安装后在新会话里选择对应技能。在 Codex 中也可以输入 `$pm-define`、`$pm-prototype` 或 `$pm-deliver`。

只用一个 Skill 时，将 `skills/` 下相应的完整目录放入宿主支持的位置，保留该目录的参考资料、样式和脚本。跨阶段检查和示例只随完整包提供。插件本身不绑定特定模型、不额外要求 API 密钥，不会自动部署或对外发送资料。

参考 [OpenAI 插件打包说明](https://developers.openai.com/plugins/build/plugins) 和 [Claude Code 插件安装说明](https://code.claude.com/docs/en/plugins/install)。自有仓库分发与官方商店收录是不同渠道。

## 检查交接有没有漏项

在完整包根目录使用 Python 3.10 或以上版本，无需安装第三方模块。

```sh
python3 scripts/check_handoff.py --example
python3 scripts/validate_package.py
```

第一条命令检查示例的 **2 条需求、6 条验收**，并输出三份文档的摘要。它能发现编号错挂、验收漏传以及同一编号的前置、操作或预期发生变化。按 [交接检查说明](docs/handoff-check.md) 标记自己的 Markdown 表格后，也可以检查自己的项目。第二条检查插件清单、资源、相对链接与部分敏感信息模式。

工作台审计需要已安装的 Node.js、Playwright 和浏览器，不自动下载。详见 [审计说明](skills/pm-prototype/references/visual-rule-audit.md) 与 [复测命令](VALIDATION.md)。表格一致、原型模拟、真实服务验收分别记录。

## 贡献与许可

**所有改动（包括文档）都必须提交拉取请求（PR）并通过自动测试，才能合入 `main`。即使自动测试已通过，也不能直接推送或强推到 `main`。**

1. **创建分支。** 从最新的 `main` 创建工作分支。没有仓库写入权限时，先 Fork 仓库，在自己的副本中创建分支。
2. **修改并自测。** 在仓库根目录运行上面的两条检查命令，再参考[验证说明](VALIDATION.md)测试受影响的功能。请使用虚构数据，不要提交私人资料或凭据。
3. **提交 PR。** 推送工作分支，向 `george1101-hub/GeorgePM` 的 `main` 发起 PR。说明改动、影响范围和验证结果。修复问题时，请附上复现步骤、预期和实际结果。
4. **等待自动测试通过。** 在 PR 的 **Checks** 中查看 [GeorgePM Tests](https://github.com/george1101-hub/GeorgePM/actions/workflows/tests.yml)。必需检查 `Package, handoff and Chromium` 未完成或失败时不能合并。若失败，查看日志，修复后推送到同一分支。若 `main` 有新提交，先同步到工作分支，再等待最新检查全部通过。

[来源说明](docs/provenance.md) · [MIT License](LICENSE)
