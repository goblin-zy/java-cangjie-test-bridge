# thumbnail4cj

[English](#english) | [中文](#中文)

## Demo / 演示

▶ **[Bilibili：仓颉语言第三方高质量缩略图开源库 thumbnail4cj](https://www.bilibili.com/video/BV1f5pM65Etj/)**

107s terminal walkthrough: build → 36 tests → one-shot thumbnail conversion (resize + rotate +
flip + watermark).
107 秒终端实录：编译 → 36 项测试 → 一条命令完成缩略图转换（缩放 + 旋转 + 翻转 + 水印）。

**Reproduce the video / 复现演示视频**（fresh clone → same commands as recorded）:

```bash
git clone https://gitcode.com/wangeek/thumbnail4cj && cd thumbnail4cj
cjpm build                            # 1. build the library / 构建库（static）
cd tools\cli && cjpm build            # 2. build the CLI / 构建命令行工具
cd ..\..
tools\cli\target\release\bin\main.exe goldendata\test_input.jpg demo_out.jpg --size 200x200 --rotate 90 --flip h --watermark goldendata\test_input.jpg,BR,0.8 --quality 0.85
# expect: in 400x300 → out 150x200, watermark bottom-right / 预期：输出 150x200，右下角水印
```

The library is `output-type = "static"` (central-repo requirement, published as
[thumbnail4cj 0.1.0](https://pkg.cangjie-lang.cn/package/thumbnail4cj)); the command-line tool
lives in the `tools\cli` sub-project. 库为中心仓发布形态（static 包）；命令行工具在 `tools\cli`
子工程中构建。

<a id="english"></a>

## English

**thumbnail4cj** is a high-quality thumbnail generation library for Cangjie, ported from
[coobird/Thumbnailator](https://github.com/coobird/thumbnailator) v0.4.21 (MIT) — the de-facto
standard thumbnail library of the Java ecosystem.

It fills a gap in the Cangjie ecosystem: pixel-level image transformation (resize / rotate /
flip / watermark / canvas / tint) with a battle-tested fluent API, verified against the upstream
implementation pixel-by-pixel.

> Requires **STS Cangjie 1.1.3**. Image codecs are provided by
> [image4cj](https://gitcode.com/Cangjie-SIG/image4cj) (pure-Cangjie JPEG/PNG/GIF), mirroring how
> upstream delegates I/O to JDK ImageIO.

### Features

- **Fluent builder** — `Thumbnails.of(src).size(200, 200).rotate(90).watermark(...).asBitmap()`
- **Three resize strategies** — Bilinear, Bicubic, ProgressiveBilinear (downscale-first, the
  anti-aliasing quality core), with `DefaultResizerFactory` auto-selection (>2x down → progressive,
  ≤2x → bilinear, upscale → bicubic)
- **Nine-point positioning** — watermark/canvas placement via the `Position` system with insets
- **Filters** — Flip, Rotation (arbitrary angle), Watermark (SRC_OVER alpha blend), Transparency,
  Colorize, CanvasFilter, SwapDimensions, Pipeline composition
- **Batch rename** — upstream `Rename` semantics (prefix/suffix/no-change)

### Quick start

```cangjie
import thumbnail4cj.*

let thumb = Thumbnails.of(srcBitmap)
    .size(200, 200)            // fit within, keep aspect ratio
    .rotate(90.0)              // clockwise degrees
    .watermark(BottomRight(), wmBitmap, 0.8)
    .outputQuality(0.85)
    .asBitmap()
```

End-to-end CLI (JPEG decode via image4cj → pipeline → JPEG encode), built from the `tools/cli`
sub-project:

```bash
cjpm build                      # library (static) — this is what central-repo consumers get
cd tools/cli && cjpm build      # CLI tool → tools/cli/target/release/bin/main.exe
main.exe in.jpg out.jpg --size 200x200 --rotate 90 --watermark logo.png,BR,0.8
main.exe golden bilinear 8 6 4 3 goldendata/golden_bilinear_8x6_to_4x3.csv 1   # pixel-compare vs upstream
main.exe bench bilinear 800 600 200 150 300                                    # benchmark
```

### Architecture

Upstream performs no codecs — I/O belongs to JDK ImageIO. This port performs no codecs either —
I/O belongs to image4cj. The core pipeline maps 1:1 to upstream modules
(`resizers/`, `geometry/`, `filters/`, builder, pipeline); see `PORTING.md` for the full
file-by-file mapping and the porting discipline.

### Porting correctness (golden verification)

Deterministic gradient sources are fed to the upstream Java build (Temurin 21) to produce golden
outputs; the Cangjie port is compared pixel-by-pixel. **5 scenarios, 100% match, maxDiff=0**
(includes the ProgressiveBilinear recursion skeleton with upstream's truncation semantics and
`max(1, …)` guards). Golden data and generators are in `goldendata/`.

### Performance

Windows 11 x64 · Cangjie 1.1.3 (-O2, 16 logical cores) vs Temurin JDK 21 (JIT warm).
Deterministic source, same params (the CLI `bench` command / `goldendata/Bench.java`).

| 800x600 → 200x150 | upstream Java | thumbnail4cj | vs upstream |
|---|---|---|---|
| bilinear (300 iters) | 0.34 ms/op | 0.46 ms/op | ~74% |
| progressive (50 iters) | 1.56 ms/op | 3.84 ms/op | ~41% |

Three reproducible optimization rounds (each re-verified against golden + full test suite):
1. Row buffering — precomputed per-column mapping + cached source rows
2. Fixed-point kernels + opaque fast path — integer-only inner loop, skip alpha on opaque rows
3. Row-parallel — `spawn` chunked by logical cores, `Future` join (bit-identical output)

Note on the comparison: upstream's bilinear/bicubic delegate to the JDK's natively implemented
Graphics2D pipeline; the numbers above compare our kernels against that native pipeline.
A pluggable `ResizerFactory` is in place for future platform-native backends.

### Tests

`cjpm test` — **36/36 passed** (UT): ARGB round-trip, geometry incl. Java int-division edge cases,
golden fixtures, resizer invariants & factory selection rules, builder validation & filters,
rename rules, effects filters. Plus CLI golden full-image comparisons and end-to-end demo.

### Compatibility

| Item | Value |
|---|---|
| Cangjie | STS 1.1.3 (locked) |
| image4cj | 0.0.6 (demo/integration only; core is dependency-free) |
| Platforms | Windows x64 (verified), OpenHarmony aarch64/x86_64 (cjpm cross targets) |

### Roadmap

Platform-native resize backend (libyuv / OHOS graphics stack) via the pluggable factory ·
Caption filter (pre-rendered text bitmap API) · OHOS PixelMap bridge · Central registry publishing.

### Dedup statement

As of submission, Cangjie-TPC (213+ repos), cj-awesome and the central registry contain no image
transformation library (image domain: avif-ffi decode, droplet network loading/caching — no
pixel-level transformation). This project has no substantial overlap with existing projects.

### License

MIT — portions Copyright (c) coobird (Thumbnailator); see `LICENSE`.

---

<a id="中文"></a>

## 中文

**thumbnail4cj** 是面向仓颉语言的高质量缩略图生成库，移植自 Java 生态事实标准
[coobird/Thumbnailator](https://github.com/coobird/thumbnailator) v0.4.21（MIT），
填补仓颉生态像素级图像变换（缩放/旋转/翻转/水印/画布/染色）的空白，
并以 golden 逐像素对照验证与上游实现行为一致。

> 需要 **STS Cangjie 1.1.3**。图像编解码由
> [image4cj](https://gitcode.com/Cangjie-SIG/image4cj)（纯仓颉 JPEG/PNG/GIF）提供——
> 与上游将 I/O 委托给 JDK ImageIO 的架构同构。

### 特性

- **流式 Builder**：`Thumbnails.of(src).size(200, 200).rotate(90).watermark(...).asBitmap()`
- **三级重采样策略**：Bilinear / Bicubic / ProgressiveBilinear（先降采样再插值，缩略图不糊），
  `DefaultResizerFactory` 按倍率自动选择（>2x 缩小→progressive，≤2x→bilinear，放大→bicubic）
- **九宫格定位**：水印/画布通过 `Position` 体系 + insets 精确摆放
- **滤镜**：翻转、任意角旋转、水印（SRC_OVER alpha 合成）、透明度、色调染色、画布、
  宽高互换、Pipeline 组合
- **批量重命名**：上游 `Rename` 语义（前缀/后缀/不变）

### 快速开始

```cangjie
import thumbnail4cj.*

let thumb = Thumbnails.of(srcBitmap)
    .size(200, 200)            // 保持宽高比缩放到 200x200 以内
    .rotate(90.0)              // 顺时针 90 度
    .watermark(BottomRight(), wmBitmap, 0.8)
    .outputQuality(0.85)
    .asBitmap()
```

端到端命令行工具（image4cj 解码 JPG → 管线处理 → 编码 JPG），由 `tools/cli` 子工程构建：

```bash
cjpm build                      # 库（static）——中心仓消费者拿到的就是这个
cd tools/cli && cjpm build      # 命令行工具 → tools/cli/target/release/bin/main.exe
main.exe in.jpg out.jpg --size 200x200 --rotate 90 --watermark logo.png,BR,0.8
main.exe golden bilinear 8 6 4 3 goldendata/golden_bilinear_8x6_to_4x3.csv 1   # 与上游逐像素比对
main.exe bench bilinear 800 600 200 150 300                                    # 基准测试
```

### 架构

上游不做编解码——I/O 属于 JDK ImageIO；本库同样不做编解码——I/O 属于 image4cj。
核心管线与上游模块一比一对应（`resizers/`、`geometry/`、`filters/`、Builder、Pipeline），
完整文件级映射与移植纪律见 `PORTING.md`。

### 移植正确性（golden 验证）

确定性渐变源输入上游 Java 版（Temurin 21 实跑）生成 golden 输出，仓颉版逐像素比对：
**5 组场景 100% 一致，maxDiff=0**（含 ProgressiveBilinear 递归骨架——
保留上游两处 FIXME 的整除截断语义与 `max(1, …)` 防零）。
golden 数据与生成器全部入库（`goldendata/`），可复现。

### 性能

Windows 11 x64 · Cangjie 1.1.3（-O2，16 逻辑核）对照 Temurin JDK 21（JIT 热身）。
确定性渐变源、同图同参（CLI bench 命令 / `goldendata/Bench.java`）。

| 800x600 → 200x150 | 上游 Java | thumbnail4cj | 达成率 |
|---|---|---|---|
| bilinear（300 次迭代） | 0.34 ms/op | 0.46 ms/op | ~74% |
| progressive（50 次迭代） | 1.56 ms/op | 3.84 ms/op | ~41% |

三轮可复现优化（每轮均通过 golden 复验 + 全量单测回归）：
1. 行缓冲——预计算列映射 + 源行缓存
2. 定点化 + 不透明快路径——内层循环纯整数，不透明行跳过 alpha 插值
3. 行级并行——`spawn` 按逻辑核分块 + `Future` 汇合（输出逐像素一致）

对比口径说明：上游 bilinear/bicubic 实际执行在 JDK native 实现的 Graphics2D 管线上，
上表为手写仓颉核与该 native 管线的对比。`ResizerFactory` 可插拔架构已为
平台级 native 后端（libyuv / 鸿蒙图形栈）预留接口。

### 测试

`cjpm test` —— **36/36 通过**：ARGB 打包往返、几何（含 Java int 除法边界）、
golden fixture、重采样不变式与工厂选择规则、Builder 校验与滤镜、Rename 规则、效果滤镜；
另有 CLI golden 全图对比与端到端 demo。

### 兼容性

| 项目 | 版本/说明 |
|---|---|
| 仓颉 | STS 1.1.3（锁定） |
| image4cj | 0.0.6（仅 demo/集成测试使用，库核心零依赖） |
| 平台 | Windows x64（验证通过），OpenHarmony aarch64/x86_64（cjpm 交叉目标） |

### Roadmap

平台 native 重采样后端（libyuv / 鸿蒙图形栈，经可插拔工厂）· Caption 滤镜
（预渲染文字位图 API）· OHOS PixelMap 桥接 · 中心仓上架。

### 查重声明

截至提交日，Cangjie-TPC（213+ 仓库）、cj-awesome 与中心仓均无图像变换类库
（图像域仅有 avif-ffi 解码与 droplet 网络加载缓存，不含像素级变换）。
本项目与现有项目无实质性重复。

### 许可

MIT —— 部分版权属于 coobird（Thumbnailator），详见 `LICENSE`。
