# 交接运行记录 20261125T125450Z

**这是什么。** 一个固定提交（`29bb8e2`）在干净工作区上的一次完整冒烟运行，包含编译器回归测试、12 条手写样例、21 条由 AST 自动生成的边界样例、一次 UBSan 运行、一次离线反馈回放、一次 ablation 和一份生成产物。所有原始输出都在本目录，不依赖 `build/`。

**这不是什么。** 不是独立正式评测，不是"零漏洞"证明，也不是 ASan 结果（见第 5 节）。这些数字只说明"本版本在指定集合上未观察到异常"。

## 1. 环境与版本

| 项 | 值 |
|---|---|
| 固定提交 | `29bb8e2eefea057a2f2f701c630298fd58b07ed2`（`git_head` 已写入三个 `manifest.json`） |
| 运行时刻 | 2026-11-25T12:54:50Z |
| Python | 3.9.6 |
| 平台 | macOS-26.6.2-arm64 |
| 编译器 | Apple clang version 17.0.0 (clang-1700.6.3.2) |
| 依赖 | lark 1.2.2、z3-solver 4.13.3.0（`requirements.txt` 固定） |
| 基础 C 编译参数 | `-std=c99 -pedantic -Wall -Wextra -Werror` |
| UBSan 附加参数 | `-g -fsanitize=undefined -fno-sanitize-recover=all` |
| 随机种子 | 无（不采样随机数；边界用例由 Z3 `Optimize` 确定性极小化，见第 4 节） |

## 2. 结果汇总

| 检查 | 结果 | 证据文件 |
|---|---|---|
| 编译器单元测试 | **6/6** 通过 | `unittest.log` |
| 手写样例 | **12/12** 通过（合法用例除状态外还比对消费字节数与全部字段值） | `handwritten/{cases.csv,inputs.json,manifest.json}` |
| 手写 + 自动生成 | **33/33** 通过（12 手写 + 21 自动） | `generated/` |
| UBSan 下同一集合 | **33/33** 通过；未观察到 UBSan 报告，无 `EXEC_ERROR` / `TIMEOUT` | `ubsan/`、`ubsan.log` |
| 离线反馈回放 | 3 轮：第 0 轮静态拒绝 → 第 1 轮编译通过但 3 条样例不符 → 第 2 轮通过 4 条开发样例 | `feedback/trace.json`、`feedback/round-*/` |
| Ablation（编译期判定） | 4 份规约 × 2 种模式 | `ablation.csv` |
| 演示产物 | `UDP.h` / `UDP.c` 生成成功 | `demo/` |

确定性旁证：`generated/cases.csv` 与 `ubsan/cases.csv` 的用例 ID、期望值与实测值逐行相同（仅编译参数不同），说明用例合成与代码生成不依赖随机性。

## 3. 本目录结构

| 路径 | 含义 |
|---|---|
| `unittest.log` | `python -m unittest discover -v` 原始输出 |
| `handwritten/` | 仅 12 条手写样例的 smoke 运行 |
| `generated/` | 手写 + 自动生成共 33 条；`inputs.json` 是逐例输入（hex）与期望 |
| `ubsan/` | 同一 33 条，加 UBSan 编译运行 |
| `feedback/` | 三轮候选的请求、候选规约、逐轮诊断轨迹；`trace.json` 是汇总 |
| `ablation.csv` | `check_structure_only` 与 `validate` 对 4 份规约的接受/拒绝判定 |
| `demo/UDP.{h,c}` | 由 `examples/udp.binspec` 生成的 C99 解析器，可作为演示材料 |
| `asan-env-error.txt` | ASan 探针失败的原始输出（第 5 节） |

每个运行子目录里的三个文件：`manifest.json`（环境、编译参数、源码哈希）、`inputs.json`（逐例输入与期望）、`cases.csv`（逐例期望 vs 实测、通过与否）。`manifest.json` 的源码哈希覆盖 `safebingen/*.py`、`examples/*.binspec`、`experiments/*.py`、`requirements.txt` 与 `tests/golden/cases.json`；**修改其中任一文件后，本记录不再对应当前工作区**。

## 4. 怎样复核

在仓库根目录、检出的 `29bb8e2` 上执行：

```sh
make setup                       # 仅在缺少 .venv 时需要
.venv/bin/python -m unittest discover -v
.venv/bin/python -m experiments.smoke --out /tmp/sbg-handwritten
.venv/bin/python -m experiments.smoke --generated --out /tmp/sbg-generated
.venv/bin/python -m experiments.smoke --ubsan --generated --out /tmp/sbg-ubsan
.venv/bin/python -m experiments.feedback --out /tmp/sbg-feedback
.venv/bin/python -m experiments.ablation
```

`--out` 目录必须不存在（脚本用 `exist_ok=False` 防止覆盖旧记录）。期望：`6/6`、`12/12`、`33/33`、`33/33`，反馈 3 轮后 `PASS`。

**自动生成用例的构成**（`experiments/boundaries.py`）：每个规约一条最小合法帧及其截断版；每条 `where` 谓词取 `右式 + delta`（delta ∈ {-1,0,+1}）的正例，其中被约束排除或与最小帧重复的值按 `(status, 字节串)` 去重，所以 `cases.csv` 里通常只剩 `+1` 变体；再加一条"翻转该谓词"的违规帧。因此 21 条 = 3 份规约 ×（最小帧 + 截断）+ 各谓词的组合，**不是 21 条互不相同的覆盖**，统计时请按来源分开。

## 5. 已知限制——必须照抄进后续报告

1. **ASan 未取得有效结果。** `make sanitize` 先编译并运行一个空程序探针，本机上该探针在 ASan 初始化阶段 5 秒超时，脚本报 `ENV_ERROR` 并退出（退出码 2），**未测试任何解析器**。原始输出见 `asan-env-error.txt`。这是工具链/环境问题，不是解析器缺陷；不得把 UBSan 的 33/33 写成 ASan 通过，也不得把"12 次超时"写成 12 个漏洞。换一个空程序探针能通过的机器（或 Linux 容器）再补 ASan。**后续（2026-12-18）：** 已在 Linux 服务器（Ubuntu 26.04 + GCC 15.2.0）补齐 ASan+UBSan 33/33，见 [`runs/20261218T081125Z-asan/README.md`](../20261218T081125Z-asan/README.md)；本目录的 macOS 失败记录保留为历史环境说明。
2. **反馈闭环不是模型实验。** 三轮候选是人工准备并放在 `experiments/replay/` 的固件，`mode` 字段明确为 `offline-authored-replay`。`--adapter` 只提供了外部可执行程序接口，仓库内**没有真实模型调用记录**，报告须标"未开展"。
3. **第 1 轮诊断的粒度粗。** 第 1 轮候选的缺陷是字节序写错（`endian = little`），实际表现是 `length` 读成 2816、载荷不足而返回 `TRUNCATED`，不是字段值不符。也就是说当前诊断能指出"哪条样例不符、期望什么、实际什么"，但不能指出"哪个字段的语义错了"。写实现报告时不要声称反馈能定位字段级语义错误。
4. **Ablation 统计上不成立。** `ablation.csv` 只有 4 份规约、其中 1 份标注为应拒绝：结构检查（`check_structure_only`）对 4 份全部接受，完整检查拒绝那 1 份。这能演示"去掉 Z3 会放过缺失长度约束"，但样本量是 1，**不足以支撑 RQ2 的误拒/漏检统计**；正式实验需第 3 位同学补充标注规约集。
5. **驱动层的固定缓冲。** `experiments/smoke.py` 的测试驱动用 `uint8_t buf[65536]` 读标准输入，这是冒烟夹具的限制，不是 BinSpec 的限制；超过 64 KiB 的用例会走 `EXEC_ERROR` 路径。
6. **协议子集边界。** UDP/IPv4/TPKT 只解析各自文档约定的头部与原始载荷，不校验校验和、不做重组、不递归解码。详见 `docs/binspec-v0.md` 第 18–24 行。

## 6. 给下一位同学

- 在本目录的 `cases.csv` 里新增一行无法体现"如何加样例"；正确做法是改 `tests/golden/cases.json` 后重跑 `--generated`，新 run 目录会带上你的样例 ID。
- 要做正式实验，请另建 `runs/<你自己的 run-id>/`，**不要覆盖本目录**（脚本的 `exist_ok=False` 也会拦住重名）。
- 反馈用过的 4 条 UDP 样例（`udp-data`、`udp-empty`、`udp-length`、`udp-short`）已被反馈闭环消耗，不能再当作独立留出集。
