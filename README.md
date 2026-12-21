# 复诊小帮手

第 2 组软件工程学课程项目。面向银发群体，以简短问答完成模拟复诊预约、材料准备、出发规划、日程提醒和家属通知。规则引擎离线运行，无需 API 密钥。所有医院、家庭账号和号源均为演示数据。仅供本机教学，不能用于诊疗、真实挂号、短信或紧急求助。

## 快速运行

评审期间请从 feature/visit 分支运行。合并完成后使用 main。

```sh
git clone --branch feature/visit https://github.com/dmascnasdalsd/SE-2026-2-Fuzhen.git
cd SE-2026-2-Fuzhen
python -m venv .venv
```

Windows PowerShell 继续执行以下两行。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

macOS 或 Linux 使用 .venv/bin/python 替代上述解释器。验证使用 Python 3.12.10、Flask 3.1.3、SQLite 和 Chrome。打开 http://127.0.0.1:5050/ ，退出时按 Ctrl+C。第一次运行会创建 instance/demo.sqlite。默认每次启动生成新密钥，重启后浏览器将开启新会话。需要延续会话时，在启动前通过环境变量 VISIT_SECRET 配置本机私有的随机长字符串。请勿提交密钥、数据库或个人资料。

输入“下周三去市一医院内科复诊，能改天，需要陪同，出发提醒我，通知女儿，坐公交”。周三上午有固定日程，点 14:30，核对计划，再点“确认预约并办理”。查看复诊卡及下方的模拟家属收件箱。也可从“我要复诊”开始逐项选择。提醒是本地日程记录，不会推送到手机。

## 架构与演示约束

- 界面由 templates/index.html 和 static/style.css 组成。页面每次只问一件事，显示备选值与帮助入口。
- app.py 负责请求校验、会话隔离和 SQLite 原子写入。服务端保存版本号，旧表单不会重复办理。
- agent.py 中的 collect、advance、step 和 commit 负责信息收集、状态转换、确认和失败处理。
- Booking、Calendar、Travel、Family 是模拟号源、日程、出行、家属消息四个工具。每个会话独立，最多一条当前预约。仅接受未来 60 天，周日无号，周三上午忙。不会跨用户争抢实际库存。
- 每个模拟账号的起点都是家。公交 45 分钟或打车 25 分钟，到中心医院再加 10 分钟，统一预留 20 分钟。家属仅可选女儿或儿子。请勿填写任何真实个人信息。
- 规则无法覆盖所有自然语言。看不懂时可通过按钮修正。医疗问题转介医生，命中紧急关键词会暂停普通流程。关键词匹配不构成风险判断。

## 复测

在安装运行依赖的同一 Python 环境中执行，Windows 可用 .\.venv\Scripts\python.exe 代替 python。

```sh
python verify.py
python -m pip install playwright==1.65.3
python verify_ui.py
```

第二个脚本需要本机安装 Google Chrome。两个脚本使用临时库，不修改演示数据。最新日志生成到 instance，截图位于 instance/screenshots。报告第 3 章的 TC-01～16 和 NFT-01～02 对应 [功能与性能实测](evidence/cases.json)，NFT-03 对应 [九个页面的浏览器测量](evidence/ui.json)。本次实测 16 项功能、3 项非功能均通过。耗时只反映单机测试客户端，未包含网络与浏览器渲染。

## 开发计划与团队分工

第 2 组按需求分析、设计实现、测试评审、集成发布四个阶段推进。成员编号与项目开发文档附录 C 的六行一一对应。

|编号|职责|验收任务与成果位置|
|---|---|---|
|01 组长|架构选型、版本集成、报告汇总与提交|对照表2-1 和 TC-09 解释事务方案，统筹 PR #1 修订与发布|
|02 需求|业务边界、用例规约与需求追溯|用 TC-01、04 核对图1-1、用例规约和附录 A|
|03 业务|多轮问答、号源查询与日程避让|检查 agent.py 的 collect、options 和 TC-03～05|
|04 后端|会话隔离、事务回滚与通知去重|核对 app.py 的 home、TC-08～10 及 NFT-01|
|05 界面|适老化页面、错误提示及用户手册|核对 templates、static、图4-1～4-4 和 NFT-03|
|06 测试|回归测试、性能测量与日志归档|复跑 verify.py 和 verify_ui.py，核对 evidence 和表3-18～3-20|

02 与 03 交叉检查需求和实现，04 与 06 交叉检查事务和测试，05 与 01 交叉检查手册和交付版本。组长汇总评审意见并组织回归。

代码与测试初稿使用 Codex 辅助生成，未在仓库中公开成员信息。工程资料依据课程提供的《需求拆解》《项目开发模板》《大作业》。紧急提示参照[国家卫生健康委健康素养释义](https://www.nhc.gov.cn/xcs/c100123/202404/c30d31cb877749ce94ce23d2c55ad973/files/1733220375762_77083.pdf#page=48)。

## 协作

从 dev 拉出 feature/模块名，提交格式为 `[模块] 说明`。使用 PR 合入 dev，由其他组员对照测试记录复现并留下真实评审意见，作者按反馈修订。验收后由 dev 提交发布 PR 至 main。不得直接向 main 提交功能。
