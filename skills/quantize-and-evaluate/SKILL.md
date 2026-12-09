---
name: quantize-and-evaluate
description: 兼容已有的 $quantize-and-evaluate 调用，将旧版配对记录或离线命令交给 quantize-autoeval 执行。
---

# 旧版量化测评入口

使用 [quantize-autoeval](../quantize-autoeval/SKILL.md) 完成已有请求。首版方案、基线与候选对照、退化诊断和下一轮调优均由该 skill 维护。只安装了本目录时，请从[仓库安装说明](https://github.com/llauren48/LaurenSkills#模型量化与-autoeval-调优)取得完整的主技能包。

在完整仓库中，原命令 `python scripts/compare_pair.py examples/pair.json` 继续支持旧版配对记录和原有两项门槛。新集成请直接使用主技能入口。
