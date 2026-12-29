# Ego Lite 商品、评价与流序试片

安装在原 Windows 环境。选一条入口即可。批量草稿不会打开网页，成片工作台会重新读取一款商品的图库、描述和可见正文。单纯批采或草拟脚本无需启动渲染。只使用本次任务明确选定的批次，保留原始采集时间。实时请求不得回填旧数据。

## 采集和批量草稿

在 PowerShell 设置路径。采集前按 ego-browser 的本机指南核对访问与账号。任务文件放在私有目录，每个 JSON 是 1–12 个公开商品详情链接组成的数组。只取当前可见页面，登录、验证或地区限制转人工。

~~~powershell
$py = "$HOME/.codex/tools/live-cases/venv/Scripts/python.exe"
$flow = "$HOME/.codex/skills/video-commerce/scripts/flow.py"
$build = "D:/codex/git/build"
& $py -B -X utf8 "$build/ego-lite-check/retail.py" .\targets.json
~~~

已有 [三站商品批次](http://127.0.0.1:15693/#product) 或 retail.py 结果可直接传批次号。需要评论和买家媒体时，对本次合格商品中的美国 Amazon、墨西哥与巴西美客多链接执行一次 job.py。以下示例按 retail.py 的输出目录生成输入，已有评价批次就跳过这步。保留原有 [采集说明](../../local-workflow-optimizer/references/live-cases.md)。

~~~powershell
$productBatch = '替换为实际的ego-批次号'
$data = "$HOME/.codex/live-product-data"
$items = Get-Content "$data/$productBatch/products.json" -Raw -Encoding utf8 | ConvertFrom-Json
$urls = @($items | Where-Object site_id -In 'US','MLM','MLB' | ForEach-Object permalink)
if ($urls.Count) {
    $inputFile = Join-Path $env:TEMP ("meli-" + [guid]::NewGuid() + ".json")
    ConvertTo-Json -InputObject $urls | Set-Content $inputFile -Encoding utf8
    & $py -B -X utf8 "$build/ego-reviews/job.py" $inputFile
}
~~~

商品批次号取 retail.py 的 run 或流序 # 后的 24 位编号。评价批次号取 job.py 输出 path 的末级目录。按实际需求二选一。

~~~powershell
& $py -B -X utf8 $flow draft $productBatch
& $py -B -X utf8 $flow draft $productBatch --reviews '替换为实际的32位评价批次号'
~~~

- `draft` 只读本地 DuckDB。用同一任务中先采商品、再采评论的两个批次。来源链接、站点、目录或用户商品标识、归属表须一致。按本机日期拦截跨日和早于商品的评价，仍需确认同日批次对应关系。单独回顾历史时按原批次标注日期。无评价时只使用商品事实。
- 结果在 `~/.codex/workflow-bench/flow-unified/handoffs/商品批次/评价批次或facts/drafts.json`。跳过项见 skipped。每款包含商品和币种、去重主题、卖点来源、候选口播、低星复核项和可选素材。只回传摘要。分值是脚本规则优先级，不代表成交效果。批采不含完整图库和详情，草稿可能比成片流程少卖点。
- 正文按规范化文本去重，R 编号只在本次单款分析内有效。用 review_ids 回查原评价库。共享组的贴合好评不自动写入批量口播。星级不代替正文，缺失正文不等于零评价。candidate_media 的文件路径相对评价批次目录，使用前再核准授权、款式和实际画面。原评论和个人信息不进公开仓库。
- `flow.py` 返回 0 表示技术检查完成，1 表示校验或运行失败，2 表示有未入库项、媒体失败、缺失语种或命令参数错误。即使返回 0 也要看 flagged、review、正文覆盖及素材授权。原采集器的退出码与 verified、cleanup 一起核对。

## Amazon US 买家正文、照片和视频

需要复核已有结果时，在同一链接框输入 `batch:` 加本机 32 位评价批次号。该模式检查批次和 ZIP 内表格，生成标明离线回读的工作台任务，不会重新访问商品页。在线任务提示登录时，在交接页完成操作并返回原商品页，确认后仅重跑第 2 步即可接回该任务空间。

安装 amazon/extend.py 的适配后，在 [流序买家评价与质检](http://127.0.0.1:15693/#review) 提交一条 www.amazon.com/dp/ 后跟十位 ASIN 的 HTTPS 商品链接。批量用上文 job.py。上传文件仍按原流程离线质检。换商品时新建任务，单节点重跑沿用原链接。登录或验证由本人在 Ego Lite 完成，未授权不得取凭据。已交接的页面不自动关闭，检查批次 check-tabs.txt 中的任务空间，完成后只补缺项。未读到正文不代表没有评价。TikTok Shop 尚未接入。

采集商品页顶部评价和买家媒体轮播，最多尝试 10 个缺正文的媒体弹窗，按原生评价 ID 绑定。样本可能跨变体，不代表全部评价。商品主图、商家视频、星级摘要、AI 总结均不计入。视频只接受同一评价下有页面时长的公开完整点播，逐段下载、核对时长、音视频解码和 SHA256。略过可选字幕轨，受保护或分离音轨的流不处理。失败记在 media_links 中，不能用封面代替。

下载 reviews.zip 或读本机 ~/.codex/live-product-data/reviews/评价批次。reviews.csv 保留正文，membership.csv 对应来源，media_links.csv 对应照片与视频，数据库为 reviews.duckdb。检查 verified、failed、cleanup、各商品 cards 与 texts，以实际回读为准。素材只用于内部选材，商用前核实权利与变体。

## 一款商品的实图配音

在 [商品一键成片](http://127.0.0.1:15693/#sell) 粘贴一条详情链接。依次读取商品与图库、分析评论、整理卖点、生成脚本、分镜配音、合成验收。第 5 步保留分镜、WAV 和 SRT，第 6 步输出视频、接触表与 ZIP。仅需静音分镜用 [原预览](http://127.0.0.1:15693/#video)。服务离线时检查原 start.ps1，避免重复启动。工作台每次重跑单节点会让后续结果过期，确认上游后点继续。

~~~powershell
& $py -B -X utf8 $flow audit '替换为实际的24位成片批次号'
~~~

脚本调用 audit_sell 与 business，核对六步状态、文件哈希、语种、商品和评论引用、配音样本数、字幕时间码、总帧、全片解码和压缩包。每种语言生成 `handoffs/成片批次/第六步版本/shots-语种.json`，可交 business.py shots。opening 表示镜头覆盖前 3 秒，按帧号除以 30 得到秒数，右端不含。原商品图在第 1 步，脚本版本在第 4 步，合成结果按 source 目录取用。

选图可在本机私有 `~/.codex/workflow-bench/flow-unified/photo-choices.json` 按刊登号、规格原文、镜头 focus 三层映射到商品图 SHA256。只填逐张核过的图，如 `{"刊登号":{"规格":{"stand":"商品图的64位哈希"}}}`。缺图时停止，核实映射后只重跑第 5、6 步。未指定镜头沿用原规则。静音检查前三秒能否看清使用情境和结果，再看听全片。商品图剪辑不能证明性能，所有图权和配件差异待人工确认。输出仅供审片，未自动发布。

本机规则优先支持平板保护壳，巴西特定 A9 套装有中文和巴葡，其余模板默认中文。墨西哥中文试片保留原图中的西语。未验证的站点、语种或类目不得按完整能力承诺。
