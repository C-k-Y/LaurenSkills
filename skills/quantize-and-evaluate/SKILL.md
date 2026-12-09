---
name: quantize-and-evaluate
description: 兼容已有的 $quantize-and-evaluate 调用，在旧技能目录中独立复算配对记录。
---

# 旧版量化测评入口

在本技能目录运行 `python scripts/compare_pair.py examples/pair.json` 即可离线复算，也可以将示例路径替换为已有的配对记录。只复制本目录即可使用，旧记录按原先配置的门槛判定。

需要制定首版方案、诊断退化或调优下一轮候选时，请按[仓库安装说明](https://github.com/llauren48/LaurenSkills#模型量化与-autoeval-调优)使用 `quantize-autoeval`。
