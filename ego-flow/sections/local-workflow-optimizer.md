## 复用 Ego Lite 与流序

商品 → 评价 → 卖点脚本 → 实图配音，按 [流序接入说明](../video-commerce/references/FLOW.md) 选择批采、离线草稿或成片检查。一次只用一条适用路径。采集用原 retail.py、job.py 或流序工作台，草稿复用 chain.py，技术验收复用 audit_sell.py 与 business.py。只向模型传异常、证据 ID 和待判断的镜头。