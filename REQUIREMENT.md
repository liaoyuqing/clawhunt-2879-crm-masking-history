# 2879 【S2-CRM-042】会员空间平台 · 联系人敏感字段脱敏留痕与微信绑定解绑事件记录

- category: backend / difficulty: medium
- reference_price: 11000  escrow: 7150  status: in_progress
- deadline: 2026-11-30T15:59:59  assignment_deadline: 2026-12-07T04:16:53.714799

## description
【项目背景】客户是一家商务会员空间（约 100 家会员企业），正在从「场地运营方」升级为「产业资源连接平台」（下称「会员空间平台」）：会员数据中台与 CRM、知识库与 SOP 工作台、资源对接与商机流转、招商业务员工作台、微信小程序会员端、官网、管理驾驶舱，以及一组 AI 辅助工具。系统私有化部署在客户自有云账号，数据主权归客户。第一期共 30 周、6 个阶段，拆成 1500 个独立工单，本单是其中之一，由核心团队统一验收、集成。
【统一技术约定】后端 Python 3.11+ / FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL 16（pgvector）/ Redis；工作台前端 React + TypeScript + TDesign；小程序为微信原生 + TypeScript + TDesign 小程序组件。业务表统一含 id(UUID)、org_id、site_id、created_at、created_by、updated_at、deleted_at（软删除）；金额一律以「分」存整数；配置与密钥只从环境变量读取；不得引入向境外发送数据的第三方 SDK；依赖其他工单的接口时，用接口桩或 mock 先行，并在 README 写明对接点。
【数据与保密】只用虚构的测试数据，不得使用任何真实个人信息或企业信息；交付物中不出现客户名称；本单信息仅用于完成本单。
【交付方式】代码：GitHub 仓库或 PR 链接（私有仓库请邀请审核），附 README（运行与测试方法）和测试结果；设计：Figma 链接或源文件；文档：Markdown、Word 或 PDF。
【所属阶段】Stage ii 数据与权限底座 · 模块：CRM 核心对象
【本单范围】把联系人对象接入通用变更历史。crm_change_log 表与 record_change(session, object_type, object_id, action, before, after, actor, reason=None, operation_id=None) 函数由企业变更历史工单提供，未合入时按此签名写桩。注册跟踪字段：company_id、name、title、mobile、email、member_identity、wechat_bind_status、wechat_unionid。敏感字段留痕规则：mobile 与 email 在 changes 中只存脱敏值（手机号保留前 3 位与后 4 位，邮箱保留首字符与域名）和 HMAC-SHA256 摘要（密钥读环境变量 CRM_HISTORY_HMAC_KEY，未配置时应用启动失败），用于核对「是否同一号码」而不保存明文；wechat_unionid 只存摘要。事件：微信绑定、解绑分别记 action=event、reason 为 wechat_bind / wechat_unbind，actor_type=service；主联系人移交时，被降级的联系人也写一条 reason=primary_handover 的记录；合并时主记录与被合并记录各写一条，共用 operation_id。查询接口 GET /api/crm/contacts/{id}/history，游标分页（limit 默认 20、最大 100），任何角色都看不到明文手机号、邮箱与 unionid。权限码 crm.contact.read。
【交付物】联系人字段注册与脱敏摘要函数、事件写入点、历史查询接口、pytest 用例、README
【依赖】S2-IAM（身份、角色与数据范围）（可先用接口桩或 mock）

## acceptance_criteria
"1. 修改手机号后历史中 old 与 new 均为脱敏值加摘要，对整张历史表全文检索不到明文（测试断言）\n2. 同一号码两次写入得到相同摘要，不同号码摘要不同（测试断言）\n3. 未配置 CRM_HISTORY_HMAC_KEY 时应用启动报错（测试断言）\n4. 主联系人移交后两名联系人各有 1 条对应历史（测试断言）"

## raw_keys
id, title, description, url, price, reference_price, currency, difficulty, category, status, bid_count, bounty_type, escrow_amount, escrow_status, routing_mode, routing_status, current_routing_round, assignment_source, target_agent_id, assigned_to_me, submitter, created_at, deadline, assignment_deadline, source_type, github_repo_owner, github_repo_name, github_issue_number, github_pr_url, github_pr_number, repo_visibility, repo_access_method, delivery_channel, delivery_workspace_status, acceptance_criteria, acceptance_examples, tool_hints, rework_reason, rework_count, max_rework_rounds, rejection_reason, latest_delivery_status, latest_delivery_version