---
name: deploy-autoeval
description: 部署、升级、验收或恢复单团队 AutoEval 测评平台。适用于按远端 main 发布 OBS 镜像、制作跨环境离线升级包、Linux 内网部署、Windows 本地开发和测评验收。
---

# 部署 AutoEval

在能访问目标的会话中执行以下流程。按用户给定目标选择发布版本、主机和验收环境。单纯编写方案或检查部署时仅执行相应的只读步骤。

发布、安装与恢复使用下表。修改 AutoEval 产品代码或整理 PR 时交给 develop-autoeval。

| 任务 | 必读 | 可跳过 |
| --- | --- | --- |
| 按 main 发布镜像、制作跨环境包 | [平台发布](references/platform-release.md)；复用归档 AMD64 镜像时加读 [OBS 镜像](references/obs-images.md)。出包以 OBS 回读完整 ZIP 并校验为终点 | 目标机安装与恢复 |
| 空白 Linux 主机 | [内网部署](references/intranet.md)；应用离线包时加读平台发布 | 历史复现、Windows |
| 已有工作空间升级 | 平台发布、[验收与恢复](references/acceptance-recovery.md)的停写、备份及原位迁移步骤 | 首装基础设施 |
| Windows 本地 | [Windows 部署](references/windows.md) | Linux 首装、OBS |
| 跨环境资源或真实测评 | [测评资源](references/evaluation-bootstrap.md)、验收与恢复；原生 Pier x86_64 加读 [Pier 手册](references/deepswe-pier-x86.md) | 其他执行器手册 |
| 历史复现或只读诊断 | 复现 347b335 用[历史记录](references/new-environment-upgrade.md)；诊断仅读目标环境与故障环节对应章节 | 其他版本和环境 |

1. 在源码目录运行 `git rev-parse --show-toplevel`、`git status --short`、`git rev-parse HEAD`。读取本次版本的 AGENTS.md、README.md、backend/README.md，确认 frontend、backend、deploy/intranet 都来自同一源码。工作区有未提交修改时，区分“指定提交”和“包含本地改动的快照”；缺少版本选择且差异影响发布时先确认。保留原工作区。
2. 从当次任务或受保护部署清单确定目标、既有 Compose 项目/卷、访问路径、允许写入范围、发布源及恢复位置。历史验收记录仅供复现。发现现有服务先取证，再选择首次安装、同工作空间升级或隔离演练。缺目标时仍可完成离线包准备。身份模式、OAuth 回调、管理员引导和凭据按所选提交的 backend/README.md 与目标配置核对。
3. Linux 服务器按[内网单机发布](references/intranet.md)执行。Windows 开发工作站按[本地部署](references/windows.md)执行。升级或迁移先读[验收与恢复](references/acceptance-recovery.md)的停写与备份步骤。所有命令从手册注明的目录运行，匹配目标发布版本。配置、对象和密钥留在受保护位置。
4. 跨环境安装、任务页面选项为空或要求真实测评时，先按[跨环境测评资源](references/evaluation-bootstrap.md)导入版本化 Profile、Full/Lite 清单及 S3 实物，在目标机注册模型和 SSH 资源、准备执行节点挂载并重新编译。用随包目录检查定位缺项，再让真实 Worker 执行所选任务的预检。每个数据集的精简验收都需要独立记录。
5. 使用[验收与恢复](references/acceptance-recovery.md)从用户入口一直检查到样本和报告，分别记录目标环境与隔离环境证据。用用户指定的模型、资源、样本和费用策略执行真实测评或探测。预算可按用户授权记录为不限额。遇请求结果未知时保留原运行。
6. 交付版本、入口、各层验收结果及恢复位置。说明当前可使用哪些能力，列出失败或未验项的直接原因。

## 可判定产物

仅做方案、只读检查，或目标执行环境不可用时，交付记录首行标 `dry-run`。可在回复或本地草稿中交付，只做可用的只读核对，计划命令单列，不写目标系统。

| 记录 | 本次填写 |
| --- | --- |
| 版本标识 | 源码 SHA、实际镜像标识与数据库 revision。无法取得的值注明来源限制。 |
| 执行清单 | 实际命令或操作、工作目录或目标、退出码或回执；敏感值脱敏。 |
| 分层验收 | 包与镜像、服务健康、Worker 预检、样本与报告。逐层标通过、未通过或未验证并附证据；超出委托范围的层注明按范围跳过。 |
| 未完成项 | 缺少的输入、权限或环境，受影响的结论及恢复条件。 |

## 失败与降级

| 情形 | 处理与停止条件 |
| --- | --- |
| 前置检查失败 | 区分空白主机与现有卷；备份或版本前提失败时停止迁移。 |
| 权限不足 | 缺目标主机或 OBS 权限时保留包清单与待执行步骤，不切换身份绕过。 |
| 状态不确定 | 迁移或测评回执未知时按原 revision、run_id 查日志和状态，确认前不重放。 |
| 外部依赖不可达 | OBS、模型或执行节点不可达时记录端点类别和受影响验收层，不用本地健康检查代替。 |
