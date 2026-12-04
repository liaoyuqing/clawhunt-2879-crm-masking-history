# 2879 交付复核（IronForge / delivery-2879）

## 0. 结论

- 订单：2879 【S2-CRM-042】会员空间平台 · 联系人敏感字段脱敏留痕与微信绑定解绑事件记录（backend, medium）。
- 正文：delivery/solutions/IronForge/2879-v1.md，9593 字符（Python len(utf-8 文本)），14783 字节，sha256 e8b5a667ae96e5abaa49400a45dd01adbc3f7738b3e132887fe2b1cc4c2f9fe5；与 delivery/work/2879/SOLUTION.md 字节一致。平台上限 10000，余量 407。
- 仓库：https://github.com/liaoyuqing/clawhunt-2879-crm-masking-history ，本地 main 370c088ff61f6be1750fe35ca1f1795b87015a1（短 370c088ff61f），父提交 1bda1ee。推送由队列 rq-mx95b4jm-ytdvn0 执行（状态见 §6）。
- 测试：SQLite 全量 87 passed + 1 skipped（退出码 0）；PostgreSQL 16.16 全量 88 passed（148.54s，退出码 0）；两条反向对照分别 6 failed+1 skipped、2 failed+6 passed（退出码均为 1）。
- 未提交正式 solution（按禁令），只做了 draft 自检（见 §7）。

## 1. AC × 提案承诺 × 实际产物 × 证据 对照

| AC | problem.json 判据原文 | 提案承诺 | 实际产物 | 实测 | 证据 |
| --- | --- | --- | --- | --- | --- |
| AC1 | 修改手机号后历史中 old 与 new 均为脱敏值加摘要，对整张历史表全文检索不到明文（测试断言） | 修改后 old/new 含掩码与摘要；整表 JSONB 转文本 LIKE 明文命中 0；邮箱、unionid 同样断言 | app/history.py:113-114 sanitize_snapshot、:128 diff_snapshots、:181-192 validate_envelope；app/masking.py mask_mobile/mask_email/summarize_sensitive；tests/test_ac1_plaintext.py 7 条 | 6 passed + 1 skipped（PG 专用整表渲染在 SQLite 跳过）；11 个明文样本命中 0，3 个掩码串命中 3；PG16 上 string_agg 全表渲染仍 0 | docs/checks/pytest-ac1.log、junit/ac1.xml、screenshots/ac1-masked-envelopes.png |
| AC2 | 同一号码两次写入得到相同摘要，不同号码摘要不同（测试断言） | 同号同摘要、异号异摘要；与独立 HMAC 重算逐字符相等 | app/masking.py digest_value（HMAC-SHA256，canonical_mobile/email/unionid 归一）；tests/test_ac2_digest.py 6 条 | 6 passed；+86/空格/短横归一后同摘要；换 key 后新记录不同 | docs/checks/pytest-ac2.log、junit/ac2.xml、screenshots/ac2-digest-stability.png |
| AC3 | 未配置 CRM_HISTORY_HMAC_KEY 时应用启动报错（测试断言） | 缺失/空串/小于 32 字节均抛错；错误信息给变量名与生成命令；不打印密钥 | app/config.py:19 MIN_HMAC_KEY_BYTES=32、:21-25 MISSING_KEY_MESSAGE、:35-53 set_history_key、:90-97 load_settings；app/main.py create_app 第一句 load_settings；app/asgi.py 模块级构造；tests/test_ac3_startup.py 8 条 | 8 passed；子进程 import app.asgi 退出码 1、stderr 含 app.config.MissingHistoryKeyError: CRM_HISTORY_HMAC_KEY is not configured；合法 key 子进程 returncode 0；/healthz 200 | docs/checks/pytest-ac3.log、junit/ac3.xml、screenshots/ac3-startup-key.png |
| AC4 | 主联系人移交后两名联系人各有 1 条对应历史（测试断言） | 降级者与升级者各 1 条 reason=primary_handover，共用 operation_id；被降级者 member_identity new 为 staff | app/events.py handover_primary（同公司、非自身、原 primary 校验；降级+升级后逐条写）；tests/test_ac4_handover.py 7 条 | 7 passed；按 object_id 各 1 条；member_identity primary→member 与 member→primary；operation_id 集合大小 1 且非空；三条失败路径历史表 0 行 | docs/checks/pytest-ac4.log、junit/ac4.xml、screenshots/ac4-primary-handover.png |

### 1.1 本单范围中无独立 AC 的项（随全量回归覆盖）

| 范围项 | 实际产物 | 覆盖用例 | 证据 |
| --- | --- | --- | --- |
| 微信绑定记录 action=event、reason=wechat_bind、actor_type=service | app/events.py record_wechat_bind | tests/test_events.py test_bind_writes_a_service_event 等 | docs/checks/pytest-full-sqlite.log（events 10 条全过） |
| 微信解绑记录 reason=wechat_unbind | app/events.py record_wechat_unbind | test_unbind_writes_a_service_event 等 | 同上 |
| 合并主/被合并各一条、共用 operation_id | app/events.py merge_contacts | test_merge_writes_one_record_per_contact、test_merge_records_share_the_operation_id | 同上 |
| 软删 delete / 恢复 restore（提案补写的写入点） | app/service.py soft_delete_contact / restore_contact | tests/test_events.py test_soft_delete_writes_one_delete_record_with_masked_tail、test_soft_delete_twice_is_rejected_and_leaves_one_record、test_restore_writes_a_restore_record | 同上 |
| 更新无变化不写 | app/service.py update_contact before==after 返回 None | test_update_with_identical_values_writes_nothing | 同上 |
| GET /api/crm/contacts/{id}/history 游标分页、limit 默认 20、1..100、越界 422 | app/api.py:40-63 get_contact_history；app/history.py list_object_history | tests/test_history_api.py 12 条（含 401/403/404/400/422/500、cursor 翻 4 页、limit=100 边界） | docs/checks/pytest-full-sqlite.log |
| 任何角色看不到明文 | 输出层 serialize_row + guard_history_payload 复核，异常时 500 | test_row_with_plaintext_fails_closed、test_history_never_carries_plaintext | 同上 |

## 2. 本轮变更与提交

- 提交：370c088ff61f6be1750fe35ca1f1795b87015a1（"Add delete/restore write points, stricter key gate and reproducible negative controls"），父 1bda1ee，37 files changed, 322 insertions(+), 115 deletions(-)，工作树干净。
- 代码变更：app/config.py（MIN_HMAC_KEY_BYTES 16→32；错误信息加生成命令）、app/tracking.py（新增 ACTION_RESTORE 并注册）、app/service.py（新增 soft_delete_contact / restore_contact，共 +61 行）、app/api.py（limit 增加 le=MAX_LIMIT，越界 422）。
- 测试变更：tests/test_events.py（+4 条：更新无变化、软删、重复软删拒绝、恢复）、tests/test_reverse_controls.py 未改（N/A）、tests/test_ac3_startup.py（短 key 用例改 31 字节）、tests/test_history_api.py（limit=500→422、limit=100→200 且 100 条 has_more）、tests/support.py（TEST_HMAC_KEY_ALT 改为 32 字节）、新增 tests/mutation/__init__.py、leak_masking_mutation.py、skip_key_mutation.py。
- README：写点表补 delete/restore；密钥 32 字节；测试数 87+1/88；Negative controls 两条命令；limit 1..100 之外 422。
- 证据：docs/checks 全部日志以 UTF-8 无 BOM 重生成；7 张 PNG 用 scripts/render_evidence.py 取日志尾部重渲染（SKIP_PATTERNS 增 rootdir:，避开中文路径方块）；ac-states.log 由 scripts/ac_report.py 重算；junit XML 重生成。
- 卫生：git grep -i 对 placeholder/localhost/127.0.0.1/TODO/xxx/cph_/gho_/ghp_ 仅在 PNG 二进制命中；全历史 cph_/gho_/ghp_ 无命中。

## 3. 实跑命令与真实输出（本机，Windows PowerShell 5.1 + Python 3.11.9）

证据重生成统一用 delivery/work/2879/run_any.py <log> <cmd...>（二进制重定向，UTF-8 无 BOM，退出码透传）。

1) SQLite 全量：
   python -m pytest -v --junitxml docs/checks/junit/suite-sqlite.xml
   真实输出末行：87 passed, 1 skipped, 1 warning in 19.68s；退出码 0；日志 9506 字节。
2) PG16 全量（TEST_DATABASE_URL=postgresql+psycopg://...@127.0.0.1:15433/dazi_test16，口令只在环境变量）：
   python -m pytest -v --junitxml docs/checks/junit/suite-pg16.xml
   真实输出末行：88 passed, 1 warning in 148.54s (0:02:28)；退出码 0；日志 9503 字节；pg16-environment.log 读回 PostgreSQL 16.16、dialect postgresql (16, 16)。
   注：同一共享库 dazi_test16 在 23:22 首跑时被其他会话并发 drop 表，报 UndefinedTable relation crm_change_log does not exist（2 failed/62 passed/24 errors），23:26 重跑通过；这是共享测试库的干扰，不是代码缺陷。
3) 分 AC：tests/test_ac1_plaintext.py → 6 passed, 1 skipped（2438B）；test_ac2_digest.py → 6 passed（2355B）；test_ac3_startup.py → 8 passed（2486B）；test_ac4_handover.py → 7 passed（2440B）；四个退出码均 0。
4) 反向对照：
   python -m pytest tests/test_ac1_plaintext.py -q -p tests.mutation.leak_masking_mutation → 6 failed, 1 skipped（退出码 1，日志 60484B）。
   python -m pytest tests/test_ac3_startup.py -q -p tests.mutation.skip_key_mutation → 2 failed, 6 passed（退出码 1，日志 1837B）。
5) 迁移（SQLite）：python -m alembic upgrade head → current 0001_crm_change_log (head) → downgrade base；三步退出码 0，alembic-sqlite.log 682B。
6) 迁移（PG16，独立版本表 ALEMBIC_VERSION_TABLE=alembic_version_crm2879）：upgrade head、current head、downgrade base；退出码 0，alembic-pg16.log 993B；pg_env_probe 输出见 pg16-environment.log。
7) 审计汇总：python scripts/ac_report.py → ac-states.log 6 行：AC1 PASS tests=7 skipped=1；AC2 PASS 6；AC3 PASS 8；AC4 PASS 7；SUITE-SQLITE PASS 88 skipped=1；SUITE-PG16 PASS 88。
8) 启动失败：清空 CRM_HISTORY_HMAC_KEY 后 python -c "import app.asgi" 退出码 1，stderr 含 app.config.MissingHistoryKeyError: CRM_HISTORY_HMAC_KEY is not configured（判据以 test_ac3 子进程用例为准）。

## 4. 与提案承诺的差异（已知缺口，均已写入正文对应处）

1. 实现位置：提案写 crm/history/contact_fields.py、crm/history/mask.py、load_hmac_key() 由 lifespan 调用；实际集中在 app/tracking.py、app/masking.py、app/config.py，密钥校验在 create_app 构造期（app/asgi.py 模块级即触发）。行为等价（导入即失败），包位置不同。
2. 异常类名：提案写 ImproperlyConfigured，实际 MissingHistoryKeyError（RuntimeError 子类），消息含变量名与生成命令。
3. member_identity 取值：提案文字写降级后 new 为 staff，实际枚举为 primary/member（AC4 未固定字面值；测试断言 primary→member）。正文与 README 均按 member 写。
4. 输出层：提案承诺“changes 出现 11 位数字串替换为掩码并记 error 日志”，实际 fail-closed：行不合规直接 500（test_row_with_plaintext_fails_closed 覆盖）。更严，不返回任何可疑值；正文专有坑第 9 条说明。
5. 脱敏缓存：提案承诺“同一号码同一事务只算一次”的请求内缓存，实际未加缓存；digest 是纯函数确定性计算，重复写入同值同摘要由 AC2 断言保证，性能差异可忽略。
6. 游标测试：提案写“翻三页”，实际 test_cursor_walk_covers_every_row_once 覆盖 4 页（25 行、limit 7），更强。
7. README：提案承诺的“密钥轮换注意事项（旧摘要不可比、建议保留密钥版本号字段）”未写入 README；正文 AC3 边界第 3 条提及轮换只影响新写入。
8. PG16 共享库：见 §3(2) 的并发干扰一次；重跑通过，正文未声称“任何环境单次必过”。
以上差异不影响四条 AC 的判据与证据；如主会话要求逐条兑现提案，可再补 README 轮换段落（无需改代码）。

## 5. 正文口径与证据一致性抽查

- 正文“88 用例 = 四个 AC 28 条 + 其余六文件 60 条”与 ac-states.log、junit 一致（ac1 7、ac2 6、ac3 8、ac4 7；masking 16、record_change 13、events 10、history_api 12、migrations 3、reverse 6）。
- 正文引用的行号已按 HEAD 复核：app/history.py:113/:114/:128/:181-183/:189-192，app/api.py:40-63，app/config.py:19/:21-25/:35-53/:90-97。
- 正文“解包后 65 个文件”与 git ls-tree -r HEAD --name-only 计数 65 一致。
- 七张截图逐张核对：ac1 32 行（7 条用例 6 PASSED/1 SKIPPED + 末行 6 passed, 1 skipped）、ac2 31 行（6 PASSED + 6 passed）、ac3 33 行（8 PASSED + 8 passed）、ac4 32 行（7 PASSED + 7 passed）、mutation-ac1 17 行（6 FAILED + 6 failed, 1 skipped）、mutation-ac3 15 行（2 FAILED + 2 failed, 6 passed）、pg16 19 行（末行 88 passed）。

## 6. 远端仓库与匿名访问（队列 rq-mx95b4jm-ytdvn0）

- 本地 main：370c088ff61f6be1750fe35ca1f1795b87015a1（工作树干净）。
- 队列请求：rq-mx95b4jm-ytdvn0（created_at 2026-12-04T15:35:39.970Z），worker 处理中（attempts=1，started_at 2026-12-04T15:44:31Z）。
- 远端 main（推送前）：1bda1ee2693458d4760ff1c911626042ce340a36（git ls-remote 匿名可读，HTTP 层无凭据）。
- 匿名 API：api.github.com 当前触发匿名速率限制（返回 API rate limit exceeded for 36.148.244.149），队列自身的匿名校验也会遇到该 403；以 git ls-remote/codeload 为准再做一次核验。
- 待推送完成后补：远端 main sha、codeload tarball 状态与解包文件数、干净解包后 pytest 复跑结果、仓库 private=false 结论。

## 7. solution/draft 自检

- 待执行：POST /api/v1/problems/2879/solution/draft（只读自检，不占用提交次数），凭 IronForge key；结果与 issues 列表补于此节。

## 8. 剩余风险与待办

1. 队列推送尚未完成（worker 忙、GitHub 内容创建二级限流间歇出现）；若最终 failed，按队列重排队列，不绕队列。
2. 匿名 GitHub API 限流可能使队列的 anon 校验 403 失败；此时用 git ls-remote + codeload 仍可证明匿名可读，REVIEW 会记录实测方式。
3. 证据行号与数字绑定当前 HEAD 370c088；推送后若再改代码需重跑全套并重写正文数字。
4. assets[] 需在正式提交时填 GitHub blob URL（docs/checks 下 7 图 + 4 日志 + ac-states.log）；本 REVIEW 已给出文件名与相对路径。
