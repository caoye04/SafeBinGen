# SafeBinGen：课程项目与接手说明

**当前交接日期：2026-12-18（基线记录日期 2026-11-25）。第 2 阶段交付物已齐备：BinSpec 编译器、三个协议子集、实现报告、基础实验方案、正式实验报告，以及 macOS/Linux/正式实验三份可复现记录。** 接手时不必重写编译器，也不必先配置大模型账号。先跑 `make test` 和 `make demo`，确认自己拿到的版本能复现下文的结果。

## 1. 背景与分工

这是《领域特定语言设计》课程的四人小组作业。项目要解决的问题是：二进制格式的字段布局、长度依赖和约束容易在手写解析器时被遗漏。SafeBinGen 用声明式语言 **BinSpec** 描述格式，先静态检查规约，再生成 C99 解析器。例如 UDP 的 `length` 包含 8 字节头部：`where length >= 8` 用来证明 `bytes[length - 8]` 不会下溢；即使证明通过，解析器仍要检查实际输入是否够长。这也是最适合课堂演示的一条主线。

| 负责人 | 交付边界 |
|---|---|
| 第 1 位同学 | 调研和选题报告，已交付 |
| **第 2 位同学（当前用户）** | 实现工具、写实现报告、给下一位同学可复现的基础实验方案和冒烟记录 |
| 第 3 位同学 | 在冻结的工具版本上开展正式实验，撰写实验报告 |
| 第 4 位同学 | 汇总前三人的产出，完成总报告和汇报 PPT |

## 2. 文档怎么读

| 文件 | 含义及使用方式 |
|---|---|
| [领域特定语言设计-作业要求.pdf](./领域特定语言设计-作业要求.pdf) | **课程要求的依据。** 第 2–3 页给出工具、演示和报告要求：第 15 周开始汇报（10 分钟介绍、2 分钟讨论），第 18 周之前提交报告，格式参考 LaTeX 模板。 |
| [课程背景.md](./课程背景.md) | 用户提供的四人分工，决定本阶段要交给谁、交什么。 |
| [选题报告.md](./选题报告.md) | 第一位同学的正式产出。描述目标架构、IPv4 示例、拟选协议和对照实验。**它是设计提案，不是已实现功能清单**；12–15 个协议也是拟议评测规模，不是当前支持数量。 |
| [实施计划.md](./实施计划.md) | 第 2 阶段 D1–D8 路线、优先级和验收条件。保留原计划作为对照；开头“尚未实现”是制定计划时的状态。实际进度见本 README。 |
| [docs/binspec-v0.md](./docs/binspec-v0.md) | 当前语言和 C 接口契约：类型、端序、位域、表达式、错误码、切片生命周期，以及各协议明确不检查什么。新增示例或写报告前先读它。 |
| [docs/实现报告.md](./docs/实现报告.md) | 第 2 阶段实现报告：范围、架构、静态检查推导、生成 C 对照、独立验证、已知限制。 |
| [docs/基础实验方案.md](./docs/基础实验方案.md) | 给第 3 位同学的基础实验方案：RQ1–RQ4、数据集隔离、命令、指标分母、异常口径和新增样例步骤。 |
| [docs/实验报告.md](./docs/实验报告.md) | 在冻结版本上执行的正式冒烟实验报告：RQ1–RQ4 结果、数据集、测量口径、效度威胁与限制；原始记录见 `runs/20261218T082831Z-formal/`。 |
| [report/main.tex](./report/main.tex) | 最终汇总报告的 LaTeX 源文件（`ctexart`，XeLaTeX 编译）；编译说明见 [report/README.md](./report/README.md)，已编译预览见 [report/main.pdf](./report/main.pdf)。 |
| [report/main.pdf](./report/main.pdf) | 最终汇总报告 PDF（31 页）；未找到官方模板时按课程要求的六部分结构排版，拿到官方模板后可迁移章节内容。 |

## 3. 目前实现到哪里了

| 状态 | 内容与代码入口 |
|---|---|
| 已实现：规约 → C | [`frontend.py`](./safebingen/frontend.py) 用 Lark 建 AST；[`check.py`](./safebingen/check.py) 检查引用顺序、位域对齐、约束可满足性及长度运算；[`codegen.py`](./safebingen/codegen.py) 只为通过完整检查的 AST 生成 `.h/.c`。Z3 找到反例、超时或不能证明时均不能放行生成。 |
| 已跑通：三个协议子集 | [UDP](./examples/udp.binspec) 头与载荷；[IPv4](./examples/ipv4.binspec) 固定头、原始选项和载荷；[TPKT](./examples/tpkt.binspec) 头与原始数据。不是完整网络协议栈，不验证校验和、不做重组或递归解码。 |
| 已实现：测试与对照入口 | [编译器回归测试](./tests/test_compiler.py)、[独立手写样例及期望字段](./tests/golden/cases.json)、[基于 AST 的有界样例生成](./experiments/boundaries.py)、[编译并运行 C 的实验驱动](./experiments/smoke.py)。[消融脚本](./experiments/ablation.py) 只对比规约的编译期判定，不执行完整检查拒绝的产物。 |
| 已跑通：离线反馈回放 | [`feedback.py`](./experiments/feedback.py) 依次验证人工准备的三个 UDP 候选：缺少长度约束 → 补约束但端序错误 → 两者都正确。实际诊断和字段比对会重新运行；**候选不是模型现场生成的**。已有 `--adapter` 外部可执行程序接口，仓库没有真实模型调用的验证记录。 |
| 未完成 | 课堂汇报 PPT 与最终提交前的组内校对；真实模型调用、`optional`、`match`、`repeat`、嵌套结构、Scapy 对拍、Kaitai / Direct LLM-to-C 基线与 12–15 协议评测（选题报告 P2）。当前 3 个协议子集上的正式冒烟实验已完成（见 [`docs/实验报告.md`](./docs/实验报告.md)），最终报告 LaTeX 初稿已完成（见 [`report/main.tex`](./report/main.tex)）。 |

## 4. 新环境怎样复现

需要 Python 3、可用的 C99 编译器（默认 `clang`）和 `make`。已验证的开发环境为 Python 3.9.6、Apple Clang 17；Python 依赖固定在 [requirements.txt](./requirements.txt)。首次安装需要取得依赖，之后的默认测试和演示均可离线运行。以下命令在仓库根目录执行：

```sh
make setup      # 创建 .venv，安装固定版本 Lark、z3-solver
make test       # 编译器回归测试 + 12 个手写样例（会编译和运行生成的 C）
make demo       # 回放三轮 UDP 候选；生成 build/demo/UDP.h、UDP.c
make smoke      # 手写样例 + 自动生成样例，保存逐例结果
make ubsan      # 同一批样例，开启 UBSan
make ablation   # 输出 CSV：结构检查与完整检查各自接受/拒绝了哪些规约
```

想单独验证一次编译诊断，可运行 `.venv/bin/python -m safebingen check examples/invalid/udp_missing_bound.binspec`。**预期是非零退出**，并指出 `UDP.payload` 的长度表达式存在反例。对应的正确版本是 `examples/udp.binspec`。

### 上次实际观察到的结果

| 检查 | 观察结果 | 可移交证据 |
|---|---|---|
| `make test` | 6 个编译器测试方法通过；独立手写样例 **12/12** 通过，合法输入比对字段及消费字节数 | [`runs/20261125T125450Z/handwritten/cases.csv`](./runs/20261125T125450Z/handwritten/cases.csv)（逐例数据） |
| UBSan + 有界样例 | **33/33** 通过：12 个手写、21 个自动生成。当次未观察到 UBSan 报告 | [`runs/20261125T125450Z/ubsan/`](./runs/20261125T125450Z/ubsan/) |
| ASan + UBSan（Linux/GCC） | **33/33** 通过：12 手写、21 自动；未观察到 ASan/UBSan 报告，无 `EXEC_ERROR` / `TIMEOUT`。在 Ubuntu 26.04 + GCC 15.2.0 上取得，补齐了 macOS 环境缺口 | [`runs/20261218T081125Z-asan/README.md`](./runs/20261218T081125Z-asan/README.md)（逐例数据与日志） |
| UDP 离线反馈 | 第 0 轮静态拒绝；第 1 轮通过静态检查但与手写期望不符；第 2 轮通过 4 个开发样例 | [`runs/20261125T125450Z/feedback/trace.json`](./runs/20261125T125450Z/feedback/trace.json) |
| ASan + UBSan（2026-11-25 macOS） | **未取得有效 ASan 结果。** 空 C 程序探针在 ASan 初始化期间 5 秒超时，`make sanitize` 报 `ENV_ERROR` 并在测试任何解析器之前停止。这不能算解析器缺陷，也不能写成 ASan 通过；后续已在 Linux 环境补齐（见上一行） | [`runs/20261125T125450Z/asan-env-error.txt`](./runs/20261125T125450Z/asan-env-error.txt) |

上述 macOS 结果固化在提交 `29bb8e2` 上的一次干净复现里，完整说明和限制见 [`runs/20261125T125450Z/README.md`](./runs/20261125T125450Z/README.md)。Linux ASan+UBSan 记录在提交 `371a131` 上取得，源码哈希与基线一致，见 [`runs/20261218T081125Z-asan/README.md`](./runs/20261218T081125Z-asan/README.md)。正式实验记录在提交 `83cc5ba` 上取得，源码哈希同样与基线一致，见 [`runs/20261218T082831Z-formal/README.md`](./runs/20261218T082831Z-formal/README.md)。`runs/` 随仓库传递；`build/` 和 `.venv/` 被 `.gitignore` 排除，只是本机缓存。新运行会创建新目录；冒烟记录看 `manifest.json`（环境、编译参数和文件哈希）、`inputs.json`（输入）、`cases.csv`（预期、实测、通过与否）。**交给其他模型时要给完整项目目录或源码快照，不要只发此 README。** 上述数字仅是开发冒烟记录，不是独立正式评测，也不证明“零漏洞”。

## 5. 后续工作：建议接手顺序

1. **先做干净复现并留证。** 在新目录按第 4 节运行，保留此次环境清单、结果 CSV、输入和反馈轨迹。ASan 已在 Linux 服务器补齐（`runs/20261218T081125Z-asan/`，Ubuntu 26.04 + GCC 15.2.0，`CC=gcc make sanitize`，33/33）；修改源码后需在新环境重跑 `make sanitize`。本机 macOS 的 ASan 环境失败仍单列在 `runs/20261125T125450Z/`，不用 UBSan 成绩代替 ASan。把选定的交付记录放入可移交目录（如 `runs/<run-id>/`），不要只留在 `build/`。
2. **复核 [docs/实现报告.md](./docs/实现报告.md)。** 已用 UDP 规约串起 AST → Z3 反例 → 生成 C → 手写期望值验证，并用 IPv4 展示位域与跨字段长度；每项能力都链接到代码、规约、测试或运行记录。若后续修改工具，应同步更新实现报告和冒烟记录。
3. **复核 [docs/基础实验方案.md](./docs/基础实验方案.md) 与 [docs/实验报告.md](./docs/实验报告.md)。** 方案写清了 RQ1–RQ4、固定输入、运行命令、对照组、指标分母、超时/异常/跳过口径和新增样例/协议步骤；正式实验已按方案在 `runs/20261218T082831Z-formal/` 留下记录（58/58 解析、ASan+UBSan 58/58、合成集 RQ2 零漏检而关闭 Z3 漏检 10/20）。如继续扩展模型/协议/基线，按同一口径新建 run-id；反馈用过的 4 个 UDP 样例不能再冒充独立留出集。
4. **需要验证 AI 合成时再接真实模型。** 现有 `--adapter` 协议：从标准输入读取含 `description`、`language`、`previous`、`diagnostic` 的 JSON，从标准输出返回纯 BinSpec。记录模型版本、输入、每轮诊断、成功及失败轨迹；没有真实运行就明确标记“未开展”。这个步骤不应阻塞第 3 位同学使用基础工具；目前 `docs/实验报告.md` 的 RQ3 已如实标记“未开展”。
5. **最后冻结范围和版本。** 给第 4 位同学源码快照、三份报告（实现、实验方案、实验报告）和可复现记录；给汇报演示 `make demo` 和一条解释静态检查与运行时检查区别的示例。是否扩协议、扩语法、做外部基线，由小组按课程时间再决定，优先级低于完成当前交接。
