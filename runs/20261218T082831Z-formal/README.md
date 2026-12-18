# 正式实验记录 20261218T082831Z-formal

**这是什么。** 在 `gdpx` 服务器（Ubuntu 26.04.1 LTS / Linux 7.0.0-44-generic / x86_64，GCC 15.2.0，Python 3.14.4，lark 1.2.2，z3-solver 4.13.3.0）上，对冻结工具执行 RQ1–RQ4 的正式冒烟实验记录。工作区提交为 `83cc5ba`，`manifest.json` 中的 `frozen_files` 哈希与基线记录 `runs/20261125T125450Z` 完全一致。

**这不是什么。** 不是第三方独立基准，不是“零漏洞”证明；没有执行真实模型调用（RQ3 的真实模型部分标记为“未开展”），也没有 Scapy/Kaitai/Direct LLM-to-C 基线。完整分析、指标口径和效度威胁见 [docs/实验报告.md](../../docs/实验报告.md)。

## 1. 运行命令与环境

```sh
ssh gdpx
cd /data/tmp/SafeBinGen
chown -R root:root .          # rsync 后修复仓库所有权，仅本机工作副本
.venv/bin/python -m experiments.formal.run_formal \
    --out runs/20261218T082831Z-formal --cc gcc
```

- 工具基线：`83cc5ba`（含实验脚本和数据集），`frozen_files` 与 `29bb8e2`/`371a131`/`45d57cc` 上的源码哈希一致；
- 时间：2026-12-18T08:28:31Z；
- 依赖：lark 1.2.2、z3-solver 4.13.3.0；
- C 编译参数：`-std=c99 -pedantic -Wall -Wextra -Werror`；
- Sanitizer 参数：`-g -fsanitize=address,undefined -fno-sanitize-recover=all`；
- 无随机种子（边界样例与比较均为确定性）。

## 2. 目录与结果

| 路径 | 内容 |
|---|---|
| `manifest.json` | 环境、版本、flags、`frozen_files`/`formal_files` 哈希 |
| `rq1/cases.csv`、`rq1/summary.json` | 手写 12 + 自动生成 21 + 新增 holdout 25 = 58 条逐例结果与汇总 |
| `rq1/sanitized_cases.csv`、`rq1/sanitized_summary.json` | 同一 58 条在 ASan+UBSan 下的逐例结果与汇总 |
| `rq2/specs.csv`、`rq2/summary.json` | 11 接受 + 20 拒绝合成规约，另加基线 3+1 规约；`validate` 与 `check_structure_only` 判定和耗时 |
| `rq3/summary.json`、`rq3/offline_feedback/`、`rq3/feedback.log` | 离线反馈回放 3 轮轨迹；真实模型未开展 |
| `rq4/loc_and_perf.csv`、`rq4/summary.json` | DSL/生成 C 行数、生成/编译/运行耗时、Sanitizer 计数 |

核心数字：

- **RQ1**：58/58 通过；20 条合法样例全部接受且字段/消费字节数精确匹配，34 条违规样例全部正确拒绝（18 `CONSTRAINT` + 16 `TRUNCATED`），4 条 `TRAILING` 精确匹配；`EXEC_ERROR`/`TIMEOUT`/跳过均为 0。ASan+UBSan 下同一 58 条仍为 58/58，sanitizer 报告 0。
- **RQ2**：合成集 11 份应接受规约无误拒（两种模式都 0）；20 份应拒绝规约中，`check_structure_only` 漏检 10（7 个算术范围/转换类 + 3 个不可满足 `where`），`validate` 漏检 0。基线 4 份规约同样由 `validate` 全部正确判定、`check_structure_only` 漏掉 `invalid/udp_missing_bound.binspec`。小样本耗时中位数：合成集 `validate` 0.756 ms、`check_structure_only` 0.378 ms，仅供参考。
- **RQ3**：真实模型未开展（无模型/密钥）；离线人工回放 3 轮：第 0 轮缺失长度约束被静态拒绝，第 1 轮端序错误通过静态检查但在 3/4 开发样例上失败，第 2 轮通过 4/4 开发样例；4 个开发样例已被消耗，未作为独立留出集。
- **RQ4**：UDP/IPv4/TPKT 的 DSL LOC 为 8/17/7，生成 `.h+.c` LOC 为 41/89/39；生成耗时中位数约 2.0–4.0 ms、编译约 42–46 ms、运行约 0.60–0.65 ms/例（含进程启动）；Sanitizer 报告/异常/超时均为 0。

## 3. 说明

- 新增 holdout 由本人在正式运行前按协议契约编写并核对预期，不是第三方盲测集；
- 自动生成集来自同一 AST，不能充当独立 oracle；
- 64 KiB 驱动缓冲、5 秒单例超时、协议子集边界等已知限制仍然适用于本记录；
- 修改 `manifest.json` 覆盖的 `frozen_files` 后，本记录不再对应当前工作区，需要重跑。
