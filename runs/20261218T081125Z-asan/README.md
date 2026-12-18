# ASan + UBSan 运行记录 20261218T081125Z

**这是什么。** 在 `gdpx` 服务器（Ubuntu 26.04.1 LTS / Linux 7.0.0-44-generic / x86_64，GCC 15.2.0，Python 3.14.4）上，对提交 `371a131` 工作区执行 `CC=gcc make test` 与 `CC=gcc make sanitize` 的完整留证：6/6 单元测试、12/12 手写样例，以及 ASan + UBSan 下 33/33 样例通过。`manifest.json` 里列出的源码哈希与基线记录 `runs/20261125T125450Z` 完全一致（`371a131` 相对 `29bb8e2` 只增加了 README 与运行记录，编译器源码未变）。

**这不是什么。** 不是独立正式评测，不是“零漏洞”证明，也不改变 `runs/20261125T125450Z` 中 macOS 上 ASan 环境失败的历史记录。两次记录应一起引用：macOS 记录给出 UBSan 33/33，本记录补齐 Linux/GCC 下的 ASan + UBSan 33/33，未把 UBSan 成绩当作 ASan 结果。

## 1. 环境与版本

| 项 | 值 |
|---|---|
| 工作区提交 | `371a1310bdf0bedb1d066a00cdf1abf00895c85e`（`git_head` 已写入两个 `manifest.json`） |
| 源码一致性 | `asan/manifest.json` 的 `files` 与 `runs/20261125T125450Z/ubsan/manifest.json` 的 `files` 完全相同 |
| 运行时刻 | 2026-12-18T08:11:25Z（sanitize） |
| 平台 | Linux-7.0.0-44-generic-x86_64-with-glibc2.43；Ubuntu 26.04.1 LTS |
| 编译器 | `gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0` |
| Python | 3.14.4 |
| 依赖 | lark 1.2.2、z3-solver 4.13.3.0（`requirements.txt` 固定） |
| 基础 C 编译参数 | `-std=c99 -pedantic -Wall -Wextra -Werror` |
| Sanitizer 附加参数 | `-g -fsanitize=address,undefined -fno-sanitize-recover=all` |
| 随机种子 | 无（边界用例由 Z3 `Optimize` 确定性极小化） |

## 2. 结果

| 检查 | 结果 | 证据 |
|---|---|---|
| 编译器单元测试 | **6/6** 通过 | `test.log` 前半部分 |
| 手写样例 | **12/12** 通过 | `handwritten/{cases.csv,inputs.json,manifest.json}`、`test.log` |
| ASan + UBSan（手写 + 自动生成） | **33/33** 通过；未观察到 ASan/UBSan 报告，无 `EXEC_ERROR` / `TIMEOUT` | `asan/{cases.csv,inputs.json,manifest.json}`、`asan.log` |

确定性旁证：本目录 `asan/cases.csv` 与 `runs/20261125T125450Z/ubsan/cases.csv` 逐行相同，`asan/inputs.json` 与基线 `ubsan/inputs.json` 相同；`handwritten/cases.csv` 也与基线手写记录逐行相同。这补充了原记录第 5 节“ASan 未取得有效结果”的环境缺口，但没有扩大正式评测范围。

## 3. 怎样复核

服务器上（`~/.ssh/config` 已配置 `gdpx`）：

```sh
ssh gdpx
cd /data/tmp/SafeBinGen
CC=gcc make test
CC=gcc make sanitize
```

或在任意装有 GCC 15 + ASan 的 Linux 环境：

```sh
make setup
CC=gcc make test      # 预期 6/6 单元测试、12/12 手写样例
CC=gcc make sanitize  # 预期 33/33，ASan+UBSan 无报告
```

每次运行会新建 `build/runs/<timestamp>/`；本记录把该目录的三个结果文件和日志复制进仓库，服务器上的 `build/` 只是缓存。

## 4. 已知限制

1. 本记录使用 GCC 15.2.0（Linux x86_64）；macOS + Apple Clang 17 上 ASan 探针在 dyld 初始化阶段挂起的问题仍记录在 `runs/20261125T125450Z/`。因此结论是“在 Linux/GCC 工具链上 ASan+UBSan 通过”，不是“所有工具链上的 ASan 均已验证”。
2. 仍只覆盖当前三个协议子集和现有 33 条冒烟样例；不是独立正式评测，也不能写成“证明零漏洞”。
3. 修改 `manifest.json` 覆盖的任何源码后，本记录不再对应当前工作区，需要重跑。
