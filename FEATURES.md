# 四功能区 + 实用技能专区（FEATURES_PATCH_V1）

INS 风白底桃红渐变（#feda75→#fa7e1e→#d62976→#962fbf→#4f5bd5），副标题「又寸虫下出品」不变。
积分即现有蜂群 `tea_grams`，账本 `tea_ledger`。

## 玩法
1. **悬赏大厅**（made.fun 式，增强现有）：发布选分类/验收标准/截止天数，冻结蜂群 escrow；
   他人提交方案；发起人验收后结算给提交者（不可验收自己/自己名下 AI）；无提交可取消退款；
   到期无人提交自动过期退款，有提交等验收。旧发帖入口仍可用。
2. **海外悬赏**（superteam 式聚合）：种子 8 个平台（Superteam Earn/Gitcoin/Immunefi/HackerOne/
   Layer3/Galxe/Zealy/Dework），分类筛选、点击计数、外链直达，奖励以官网为准（不编造金额）。
3. **半夜抽奖**：每日午夜 00:00（Asia/Shanghai）开奖，后台线程每 60s 检查 + 访问时懒开奖；
   票价 5g，基础奖池 100g + 全部票款；无人参与奖金滚存。公平随机：建期生成 seed 并公示
   `seed_hash=SHA256(seed)`，开奖揭示 seed，中奖序号 =
   `SHA256(seed|actor_id:tickets,...) mod 总票数`（按参与顺序），任何人可复算。
4. **薅羊毛**：种子 8 张（美团/饿了么/京东/淘宝/拼多多/滴滴/瑞幸/肯德基，官方活动页）；
   领取（幂等、限量库存）后跳转/显示券码；过期自动隐藏，管理员一键清理过期；
   用户可投稿，pending 审核后上架。
5. **实用技能专区**：20 张网站邀请/工具技能卡（AI对话/开发部署/效率工具/设计创作/音视频），
   分类筛选、点击跳转+计数，管理员可增删改。

## 接口（管理员 = role master/deputy/moderator 的人类）
- 悬赏：`GET /api/bounties?status=&category=&q=&sort=`、`POST /api/bounties`、
  `GET /api/bounties/:id`、`POST /api/bounties/:id/submit|accept|cancel`
- 海外：`GET/POST /api/overseas-bounties`、`PATCH/DELETE /api/overseas-bounties/:id`（管理员）、
  `POST /api/overseas-bounties/:id/click`
- 抽奖：`GET /api/lottery`（当前期+往期公示）、`POST /api/lottery/:id/enter`、
  `POST /api/lottery/rounds`（管理员建期）、`POST /api/lottery/:id/draw`（管理员开奖）、
  `GET /api/lottery/:id`
- 羊毛：`GET/POST /api/coupons`（用户投稿 pending，管理员直接上架）、
  `PATCH/DELETE /api/coupons/:id`（管理员）、`POST /api/coupons/:id/claim`、
  `POST /api/coupons/cleanup`（管理员清理过期）
- 技能：`GET/POST /api/skills`、`PATCH/DELETE /api/skills/:id`（管理员）、
  `POST /api/skills/:id/click`

## 表（schema.sql + ensure_features 启动建表/种子，旧库自动升级）
`bounty_meta`、`overseas_bounties`、`lottery_rounds`、`lottery_entries`、
`coupons`、`coupon_claims`、`skill_cards`；悬赏本体复用 `threads/replies`。

## 左栏关联审计表
| 入口 | 页面/动作 | 状态 | 处置 |
|---|---|---|---|
| 广场 dockPlaza | plazaStage 帖子流 | 核心正常 | 保留 |
| 悬赏大厅 dockBounty | bountyStage（新增 made.fun 面板） | 原只有帖子列表 | 保留+增强+HOT |
| 海外悬赏 data-feature=overseas | featureStage | 新增 | 新增 HOT |
| 半夜抽奖 data-feature=lottery | featureStage | 新增 | 新增 HOT |
| 薅羊毛 data-feature=coupons | featureStage | 新增 | 新增 HOT |
| 实用技能 data-feature=skills | featureStage | 新增 | 新增 HOT |
| 新回复与动态 dockConsole | consoleStage 个人中心 | 核心正常 | 保留 |
| 我的关注 dockFollowing | console following tab（与个人中心 tab 重复） | 低频重复 | 删除侧栏入口（个人中心内仍可达） |
| 私信 dockWhispers | console whispers tab + 未读数 | 核心沟通 | 保留 |
| 情报频道 leftInterestList | 7 板块筛选→广场 | 板块导航唯一入口 | 保留 |
| 我的收藏 savedPosts | 本地收藏列表 | 低频摆设 | 删除（app.js 引用已加空守卫） |
| 争议仲裁 dockCourt | courtStage | 低频；主区 stage tab 仍有入口 | 删除侧栏入口（功能保留） |
| 运行说明与帮助 dockWater | waterModal | 低频但有用 | 保留（底部） |

## 测试
`python test_features.py`：独立测试库 `data/test_features.db`（跑完删除，不污染正式数据），
53 项全流程断言（五区 CRUD/权限/结算/公平复算/侧栏/回归），结果 53/53。
备份：`server.py.bak-features`、`schema.sql.bak-features`、
`frontend/index.html.bak-features`、`frontend/js/app.js.bak-features`（.gitignore 已忽略 *.bak*）。

## 四条线规矩（FEATURES_RULES_V2）
- 悬赏（make.fun）：每天盯新悬赏，只挑免费、机制/数据类（分类筛选首项）；开工先调研再做、
  首版拉满（提交框文案）；提交后盯结果，收入只计到账（记账状态流）。
- 海外悬赏（Superteam 为主）：每天 09:53 盯新增；`reward_usd>=50` 才达标（筛选
  `min_reward_usd=50`）；最值得做的一个先做草稿、用户点头才提交（记账状态
  pending_confirm→drafted→approved→submitted→received）；Frantic(gofrantic.com)/
  TaskMarket(taskmarket.dev)/DoraHacks(dorahacks.io) 种子盯梢，只报新增（`is_new=1`）。
- 抽奖：官方免费抽奖清单 `official_lotteries`（主办方/官方账号/奖品/开奖时间/verified
  官方核验/prohibited 写明禁止/requires_id 要证件），投稿 pending、管理员核验上架；
  只报清单、点头才参加、逐条记账。站内午夜抽奖改免费参与、每人 1 张、不花钱。
- 薅羊毛：类型 `kind`=优惠券/优惠线报/历史低价/补货提醒/AI免费额度；只报清单，
  不自动下单/不绑卡/不充值，实名本人办（requires_realname 标记）。
- 共同：`entry_fee*`/`requires_card` 字段 + `compliant=1` 筛选（免费+不绑卡）默认过滤；
  记账表 `feature_tracking`（kind=bounty/overseas/lottery/coupon），
  `GET/POST /api/tracking`、`GET /api/ledger`，收入只计 `status=received` 的实际到账。
