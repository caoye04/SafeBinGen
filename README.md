# SafeBinGen

**基于安全约束 DSL 与测试反馈闭环的二进制格式解析器自动生成工具**

《领域特定语言设计》课程大作业（清华大学软件学院）

小组成员：曹烨、葛冠辰、缪尚宸、唐子涵

SafeBinGen 用声明式语言 **BinSpec** 描述二进制格式的字段布局、字节序、位域、长度依赖和 `where` 约束；编译器先通过 Lark 构建 AST、用 Z3 证明长度与中间算术的范围安全，再确定性地生成零外部依赖的 C99 解析器。当前实现支持 **UDP**、**IPv4 头** 和 **TPKT** 三个协议子集。

例如 UDP 的 `length` 包含 8 字节头部：

```text
endian = big;
packet UDP {
    src_port: u16;
    dst_port: u16;
    length:   u16 where length >= 8;
    checksum: u16;
    payload:  bytes[length - 8];
}
```

`where length >= 8` 让编译器能够证明 `length - 8` 不会发生无符号下溢；即使静态证明通过，生成的解析器仍会在读取每个字段前检查实际输入的剩余长度，并在不足时返回 `SBG_TRUNCATED`。

## 项目状态

第 2 阶段与正式冒烟实验的交付物已齐备：

- ✅ BinSpec v0 编译器：Lark 前端 + Z3 静态检查 + C99 代码生成
- ✅ UDP、IPv4 头、TPKT 三个协议子集
- ✅ 独立手写期望（12 条）、AST 自动边界样例（21 条）、新增 holdout（25 条）
- ✅ 编译器回归测试 6/6；正式实验 58/58；ASan+UBSan 58/58（Linux/GCC）
- ✅ 实现报告、基础实验方案、实验报告
- ✅ 最终汇总报告 LaTeX 源文件与已编译 PDF（31 页）
- ⏳ 课堂汇报 PPT 与最终提交前的组内校对

选题报告中更完整的设想（`optional`/`match`/`repeat`/嵌套、12–15 个协议、Scapy/Kaitai/Direct LLM-to-C 基线、真实模型调用等）属于后续扩展，未计入当前已实现范围。

## 功能与支持范围

| 能力 | 当前状态 |
|---|---|
| 规约 → C99 | [frontend.py](./safebingen/frontend.py) 解析 AST；[check.py](./safebingen/check.py) 检查引用顺序、位域对齐、约束可满足性与算术范围；[codegen.py](./safebingen/codegen.py) 只为通过完整检查的 AST 生成 `.h/.c`；Z3 反例、超时或 `unknown` 均不放行 |
| 语言特性 | `u8/u16/u32/u64`（含字段级 `be/le`）、`bits[N]`、`bytes[expr]`、字段后 `where`、`+ - *`（乘法需常量）、`(expr as u16/u32/u64/u8)`、`//` 注释 |
| 协议子集 | UDP 头与载荷；IPv4 固定头、原始选项和载荷；TPKT 头与原始数据；不验证校验和、不重组、不递归解码 |
| 测试与对照 | [回归测试](./tests/test_compiler.py)、[独立手写样例](./tests/golden/cases.json)、[AST 边界样例生成](./experiments/boundaries.py)、[C 编译运行驱动](./experiments/smoke.py)、[消融脚本](./experiments/ablation.py) |
| 反馈闭环 | [feedback.py](./experiments/feedback.py) 可回放人工候选并比较样例差异，提供 `--adapter` 外部接口；真实模型调用**未开展** |
| 不支持 | `optional`、`match`、`repeat`、嵌套结构、数组、非常量乘法、多谓词/字段；不支持语法会明确报错 |

## 快速开始

需要 Python 3、可用的 C99 编译器（默认 `clang`；无 clang 的 Linux 可设 `CC=gcc`）和 `make`。依赖固定在 [requirements.txt](./requirements.txt)：`lark==1.2.2`、`z3-solver==4.13.3.0`。首次 `make setup` 需要网络，之后默认测试可离线运行。

```sh
make setup      # 创建 .venv，安装固定依赖
make test       # 编译器回归测试 6 个 + 12 条手写样例（编译并运行生成的 C）
make demo       # 离线反馈回放 + 生成 build/demo/UDP.{h,c}
make smoke      # 手写 + 自动生成样例，保存逐例结果到 build/runs/<timestamp>
make ubsan      # 同一批样例，开启 UBSan
CC=gcc make sanitize   # ASan + UBSan（Linux/GCC；macOS/Apple Clang 17 的 ASan 环境会失败）
make ablation   # 编译期判定 CSV：结构检查 vs 完整检查
```

单独验证一次编译诊断：

```sh
.venv/bin/python -m safebingen check examples/invalid/udp_missing_bound.binspec
# 预期非零退出，并报告 UDP.payload 的长度表达式存在反例
.venv/bin/python -m safebingen check examples/udp.binspec
# 预期通过
```

正式实验：

```sh
CC=gcc .venv/bin/python -m experiments.formal.run_formal \
    --out runs/<new-id>-formal --cc gcc
```

## 实验效果摘要

完整实验设置、指标口径、表格和效度威胁见 [docs/实验报告.md](./docs/实验报告.md)，原始数据见 [`runs/20261218T082831Z-formal/`](./runs/20261218T082831Z-formal/README.md)。

| 问题 | 结果摘要 |
|---|---|
| RQ1 解析正确性 | 58/58 通过（手写 12 + 自动生成 21 + holdout 25）；合法样例字段与消费字节数全部匹配，违规样例全部正确拒绝；ASan+UBSan 下同样 58/58，无 sanitizer 报告 |
| RQ2 Z3 贡献 | 合成集 11 条应接受规约无误拒；20 条应拒绝规约中，关闭 Z3 的 `check_structure_only` 漏检 10 条（7 条算术/转换类 + 3 条不可满足 `where`），完整 `validate` 零漏检；基线集同样 `validate` 零漏检 |
| RQ3 反馈闭环 | 真实模型调用**未开展**；离线人工回放 3 轮（缺约束被静态拒绝 → 端序错误编译通过但 3/4 开发样例不符 → 修正后 4/4 通过）；不作为模型效果结论 |
| RQ4 规模与耗时 | UDP/IPv4/TPKT：DSL LOC 8/17/7，生成 C 41/89/39 行；生成中位数约 2.0–4.0 ms，编译约 42–46 ms，运行约 0.60–0.65 ms/例（含进程启动） |

> 以上是课程项目在冻结工具版本上的正式冒烟实验，不是第三方独立基准，也不是“零漏洞”证明。holdout 与合成规约由小组成员按契约编写，自动生成集不是独立 oracle。

## 文档与报告

| 文件 | 内容 |
|---|---|
| [领域特定语言设计-作业要求.pdf](./领域特定语言设计-作业要求.pdf) | 课程作业要求 |
| [选题报告.md](./选题报告.md) | 第 1 位同学的调研与设计提案（不是已实现清单） |
| [实施计划.md](./实施计划.md) | 第 2 阶段 D1–D8 路线与优先级 |
| [docs/binspec-v0.md](./docs/binspec-v0.md) | 语言与 C 接口契约：类型、端序、位域、表达式、错误码、切片生命周期、不检查项 |
| [docs/实现报告.md](./docs/实现报告.md) | 实现范围、架构、静态检查推导、生成 C 对照、独立验证、已知限制 |
| [docs/基础实验方案.md](./docs/基础实验方案.md) | RQ1–RQ4、固定输入、命令、指标分母、异常口径、新增样例/协议步骤 |
| [docs/实验报告.md](./docs/实验报告.md) | 冻结版本上的正式冒烟实验结果、分析与效度威胁 |
| [report/main.tex](./report/main.tex) | 最终汇总报告 LaTeX 源文件（`ctexart`，XeLaTeX 编译；编译说明见 [report/README.md](./report/README.md)） |
| [report/main.pdf](./report/main.pdf) | 最终汇总报告 PDF（31 页；未找到官方模板，按课程要求的六部分结构排版） |

## 运行记录

| 记录 | 内容 |
|---|---|
| [runs/20261125T125450Z](./runs/20261125T125450Z/README.md) | macOS/Python 3.9.6/Apple Clang 17 基线：单测 6/6、手写 12/12、手写+自动 33/33、UBSan 33/33、离线反馈 3 轮、ablation 4 规约 × 2 模式；含 macOS ASan 环境失败日志 |
| [runs/20261218T081125Z-asan](./runs/20261218T081125Z-asan/README.md) | Linux/GCC 15.2.0 下 ASan+UBSan 33/33，无 sanitizer 报告；源码哈希与基线一致 |
| [runs/20261218T082831Z-formal](./runs/20261218T082831Z-formal/README.md) | 正式 RQ1–RQ4 实验：58 条样例普通与 ASan+UBSan 均 58/58；RQ2 判定/耗时；RQ3 离线轨迹；RQ4 规模/耗时 |

每条记录包含 `manifest.json`（提交号、平台、编译器、flags、依赖版本、源码 SHA-256）、`inputs.json`（输入与期望）和 `cases.csv`（逐例期望、实际、通过与否）。`build/` 与 `.venv/` 被 `.gitignore` 排除，只是本机缓存。

## 项目结构

```text
SafeBinGen/
├── safebingen/              # BinSpec 编译器（Lark 前端、Z3 检查、C99 生成、CLI）
├── examples/                # UDP / IPv4 / TPKT 规约与无效规约示例
├── tests/                   # 编译器回归测试与 12 条独立手写期望
├── experiments/             # 冒烟驱动、边界样例、反馈回放、消融脚本
│   └── formal/              # 正式实验脚本、holdout 样例与标注规约
├── docs/                    # 语言契约、实现报告、基础实验方案、实验报告
├── report/                  # 最终汇总报告 LaTeX 源文件与 PDF
├── runs/                    # 可移交运行记录（manifest/inputs/cases/日志）
├── Makefile
├── requirements.txt
└── README.md
```

## 已知限制

- 仅支持 UDP、IPv4 头、TPKT 三个协议子集，不是完整网络协议栈；
- 语言不支持 `optional`/`match`/`repeat`/嵌套/数组/非常量乘法；
- Z3 只证明已生效 `where` 约束下的算术范围和 `where` 可满足性，不证明协议语义、运行输入长度或循环终止性（尚无循环）；
- 反馈闭环只有离线人工回放，真实模型调用未开展；诊断粒度到样例/字段值，不能定位语义错误；
- 正式实验只有 58 条样例、3 个协议，holdout 与合成规约不是第三方盲测集，耗时不是性能基准；
- 冒烟驱动固定 64 KiB 输入缓冲、单例 5 秒超时；macOS/Apple Clang 17 上 ASan 环境失败，Linux/GCC 记录不代表所有工具链；
- 最终报告的 LaTeX 模板为通用 `ctexart`，如拿到官方模板需要迁移章节内容；封面学号/任课教师等信息待按提交要求补充。

## 成员分工

| 负责人 | 交付边界 |
|---|---|
| 第 1 位同学 | 调研和选题报告 |
| 第 2 位同学 | 工具实现、实现报告、基础实验方案、冒烟与 ASan 验证、最终报告 LaTeX 初稿 |
| 第 3 位同学 | 基础实验方案上的正式实验与实验报告 |
| 第 4 位同学 | 汇总前三人的产出、总报告定稿与汇报 PPT |
