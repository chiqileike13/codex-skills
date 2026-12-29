# 将 Ego Lite 采集和流序试片接到现有技能

## Amazon 美国站增量

在下方基础安装完成后，使用同一 Python 环境运行 `amazon/extend.py` 查看改动，运行 `amazon/extend.py --apply` 部署并生成独立回退点。入口为流序 #review 的商品链接框，单次一条，批量请用 job.py。保留原文件质检与美客多入口。工作台使用原节点子进程，不用重新启动工作台。使用前核对现有版本、备份和空闲状态。回退时先恢复增量，再按需恢复基础包。

reader.js 按评价 ID 合并顶部正文和买家媒体，modal.js 从前台可访问的轮播弹窗补正文。extend.py 将二者接入原 reviews.mjs、capture.py、assets.py 和 job.py，更新原技能入口和工作台。node.py 部署为 buyer_node.py，执行单商品采集和文件回读。适配仅覆盖已测试的美国站详情页结构。TikTok Shop 仍受限。

本目录是 Windows 本机的增量安装包。保留既有工具、模型和工作台，给五个已安装技能补充入口。操作示例见 [FLOW.md](FLOW.md)。安装器不启动服务、创建计划任务、登录、发信或发布。

## 原程序如何分工

| 原入口与依据 | 复用的程序 | 新接入位置 |
| --- | --- | --- |
| ego-browser 的本机指南和 live-cases.md | retail.py 验证刊登、币种与规格，job.py 按评价组去重并下载媒体 | mercado-libre 引导批采。flow.py 从只读库核对两批来源、时间、评价归属与媒体哈希 |
| 流序 READ-ME.md 的前三步 | sources.py 读图库与评论，chain.py 提取主题和卖点 | video-commerce 复用 analyze、evaluate、script 批量形成候选文案，不为草稿重新访问网页 |
| 买家媒体与评价表 | job.py 的 membership 和 media_links | video-benchmark-kit 通过 review_ids 找回原件，区分照片、预览和完整视频 |
| 流序后半程 | chain.py 分镜，voiceover.py 合成语音，spot.py 渲染，audit_sell.py 检查文件和 ZIP | video-local-production 复用 business.py 的 media、shots 检查，补逐句字幕、来源、镜头和配音长度校验 |
| studio.py 的状态与版本 | 原工作台的单步重跑与继续 | local-workflow-optimizer 按单节点版本恢复，未完成或过期版本不能验收 |

五个 Markdown 片段在 sections。安装时只补说明与对应触发词，共用 video-commerce/scripts/flow.py 和 references/FLOW.md。原 #video 是静音预览，#sell 才包含配音和实图成片。原始采集程序、浏览器配置和数据都不随包分发。

## 规则变化

- 黑色或 TPU 单项证据可生成对应文案。对缺陷、绑带缺失、贴合反馈与西语赞语分别处理。规则结果只用于初筛，低星、矛盾与配件问题仍须复核。
- 商品说明明确支持桌面支撑才添加对应卖点。候选图可按刊登、规格和 SHA256 绑定，图集重排仍可复用，选中图片消失会报错。仅凭评价不承诺支撑能力。
- 批量草稿与技术验收均为本机读写，输出与原批次分离。原始证据和个人数据留在私有目录。没有通过检查的商品不进入草稿。

## 安装、复测与恢复

使用现有 D:/codex/git/build/flow-unified、同级 ego-lite-check、ego-reviews、实际安装的五项技能、live-cases 环境、FFmpeg 及 ffprobe。配音和渲染沿用原 mov2rig 与 Piper 环境。仅适配已核对的 chain.py 基线与本补丁，其他版本先核对差异。服务空闲时在本目录执行。

~~~powershell
$py = "$HOME/.codex/tools/live-cases/venv/Scripts/python.exe"
& $py -B -X utf8 install.py --check
& $py -B -X utf8 install.py
& $py -B -X utf8 -m unittest discover -s . -v
& $py -B -X utf8 install.py --check
~~~

最后一条返回空数组表示无需再安装。用 FLOW.md 的 draft 和 audit 复测真实出口。单测不联网。每次发生改动都在 ~/.codex/workflow-bench/flow-unified/skill-backups 下保留独立备份。恢复时按最近到最早执行下列命令，仅使用安装时返回的目标备份目录。检测到安装之后的其他编辑会停止，避免覆盖。回退代码不会删除业务批次或重写历史成片。

~~~powershell
& $py -B -X utf8 install.py --rollback '替换为备份目录的完整路径'
~~~
