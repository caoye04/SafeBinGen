# SafeBinGen 最终报告（LaTeX）

本目录是课程大作业的最终汇总报告源文件。由于没有找到助教公布的 LaTeX 模板，这里使用通用的 `ctexart` 文档类搭建了完整结构；如果之后拿到官方模板，只需把 `sections/*.tex` 的内容迁移到模板正文，并保留 `\cite` 键和表格内容即可。

## 目录结构

```text
report/
├── main.tex              # 导言区、封面、摘要、目录、\input 各章节
├── references.tex        # thebibliography 参考文献
└── sections/
    ├── 01-problem.tex    # 1 工具要解决的问题
    ├── 02-status.tex     # 2 当前问题的工作现状
    ├── 03-challenges.tex # 3 工具面临挑战和解决思路
    ├── 04-design.tex     # 4 工具的详细设计方案
    ├── 05-experiments.tex# 5 工具的实验效果
    ├── 06-improvements.tex # 6 工具的改进方向
    └── appendices.tex    # 附录：复现命令、证据清单、成员分工
```

## 如何编译

推荐使用 **XeLaTeX**（`ctexart` 中文文档需要 XeLaTeX/LuaLaTeX）：

```sh
cd report
xelatex main.tex
xelatex main.tex   # 第二次生成目录和交叉引用
```

或者：

```sh
latexmk -xelatex -interaction=nonstopmode main.tex
```

本机没有完整的 TeX Live，但可以用 Tectonic（若默认 bundle 下载失败，可显式指定 bundle 地址）：

```sh
tectonic main.tex
# 或
tectonic -b https://data1b.fullyjustified.net/tlextras-2022.0r0.tar main.tex
```

**Overleaf**：上传整个 `report/` 目录（或打包成 zip），把主文档设为 `main.tex`，编译器选 `XeLaTeX`。

## 字体说明

`main.tex` 使用 `ctexart` 的 `fontset=fandol` 选项，以保证在没有 macOS/Windows 中文字体的 Linux、Overleaf 和 Tectonic 环境也能编译。如果官方模板指定了其他字体，可改回 `fontset=mac` 或模板要求的设置。

## 内容来源

报告内容来自以下仓库材料，数字与图表均可在 `runs/` 和 `docs/` 中核对：

- `../docs/实现报告.md`
- `../docs/基础实验方案.md`
- `../docs/实验报告.md`
- `../docs/binspec-v0.md`
- `../runs/20261218T082831Z-formal/`（正式实验）
- `../runs/20261218T081125Z-asan/`（Linux ASan+UBSan）
- `../runs/20261125T125450Z/`（macOS 基线）

## 需要队友继续确认的地方

1. 课程官方 LaTeX 模板如果找回，可在模板中替换导言区与封面；章节内容可直接迁移。
2. 封面上的成员姓名、学号、任课教师信息请按实际提交要求补充。
3. 报告中的实验数字对应冻结提交与 `runs/` 记录；如后续修改了工具或新增实验，请同步更新相关表格。
4. 如果第 4 位同学制作 PPT，可直接从本报告第 1、3、4、5、6 节提炼。
