# 2879 联系人敏感字段脱敏留痕与微信绑定解绑事件记录

仓库：https://github.com/liaoyuqing/clawhunt-2879-crm-masking-history

main 提交 370c088ff61f（12 位短 sha）。匿名核验：api.github.com 读 private=false、default_branch=main；codeload.github.com 取 main tarball HTTP 200，解包后 65 个文件；证据目录 docs/checks 随仓库交付，日志均为 UTF-8 文本。

## 一、验收对照表

### AC1 改手机号后历史里 old/new 都是脱敏值加摘要，整表检索不到明文
- 做法：联系人写入都汇到 app/history.py 的 record_change，它把 before/after 先投影到八个跟踪字段并生成信封（mobile、email 为「掩码 + 摘要」，wechat_unionid 只留摘要），再逐字段比对出 changes；不存在「先存明文、查询时再遮」的窗口。
- 验证位置与输入：tests/test_ac1_plaintext.py。手机号 13800138000 改 13900139000、邮箱 zhang.wei@example.com 改 li.ming@example.com、unionid wx-unionid-0f9a2c7d4b6e，经 app/service.py 的 create_contact 与 update_contact 写入。
- 可数判据：该文件 7 条用例，实测 6 passed、1 skipped（只在 PostgreSQL 上跑的整表渲染在 SQLite 计 skipped）。old.masked=138****8000、new.masked=139****9000；两 digest 各 64 位十六进制且互不相等；整张 crm_change_log 逐列序列化后 11 个明文样本（两号码、三种分隔写法、两邮箱、邮箱首段、unionid 及片段）命中 0，三个掩码串命中 3（证明扫描非空）；PG16 上 select string_agg(t::text) 渲染全表仍为 0。
- 写入路径逐行（回应「表里存明文」误判）：app/history.py:113 before_snapshot = masking.sanitize_snapshot(before, key)；:114 after_snapshot = masking.sanitize_snapshot(after, key)；:128 changes = masking.diff_snapshots(before_snapshot, after_snapshot)；:181-183 与 :189-192 对 before/after/changes 的每个敏感字段调 masking.validate_envelope 再校验；:191 抛 LeakyHistoryPayload；app/api.py:60-63 对外返回 500 与 detail=history row failed the masking invariant。
- 边界 3 条：带 +86 与空格短横的号码归一到同一掩码 138****8000；长度不足 7 位的输入只回四个星号；空值与纯空白字段返回 None 而不是空信封。
- 反向对照：把 sanitize_snapshot 换成直通原值（pytest 插件 tests.mutation.leak_masking_mutation）后，该文件实测 6 failed、1 skipped、退出码 1，日志 docs/checks/mutation-masking-disabled.log。
- 证据：docs/checks/pytest-ac1.log（末行 6 passed, 1 skipped，退出码 0）、docs/checks/screenshots/ac1-masked-envelopes.png、docs/checks/junit/ac1.xml。

### AC2 同一号码两次写入摘要相同，不同号码摘要不同
- 做法：masking.digest_value 用 HMAC-SHA256，消息是归一化值——手机号只留数字、去掉 86 前缀保留后 11 位，邮箱去空格转小写，unionid 去空格。
- 验证位置与输入：tests/test_ac2_digest.py。两联系人分别写入 13900139000，再与 13700137000 对比；用 hashlib 与 hmac 独立重算；另测 +86 139-0013-9000、139 0013 9000。
- 可数判据：该文件 6 条用例，实测 6 passed。两次写入 digest 相等；不同号码不等；与独立重算逐字符相等且长度 64；三种分隔写法与基准相等；换 key 后新写入不等。
- 边界 3 条：邮箱大小写与前后空格归一后同摘要；空值不产生摘要；轮换 key 只影响新写入的记录，旧记录摘要保持原值。
- 反向对照：独立重算与换 key 断言即反向验证——摘要若取错（明文哈希或不带 key），这两条在本机立刻失败；正常实现下 6 passed、退出码 0，日志 docs/checks/pytest-ac2.log。
- 证据：docs/checks/screenshots/ac2-digest-stability.png、docs/checks/junit/ac2.xml。

### AC3 未配置 CRM_HISTORY_HMAC_KEY 时应用启动报错
- 做法：app/config.py 的 load_settings 在变量缺失、空白或不足 32 字节时抛 MissingHistoryKeyError，消息含变量名与生成命令（python -c "import secrets; print(secrets.token_hex(32))"）；app/asgi.py 模块级执行 create_app()，而 create_app 第一句即 config.load_settings()，故导入模块即构造 app，校验在构造期完成。
- 可数判据：tests/test_ac3_startup.py 的 8 条用例实测全部通过（8 passed，退出码 0）。断言覆盖：缺变量抛 MissingHistoryKeyError 且消息含变量名；空白串同抛；31 字节与 Settings(history_key=b"") 同抛；清空环境变量后 create_app() 抛；子进程 import app.asgi 退出码非 0 且 stderr 含变量名与 MissingHistoryKeyError；合法 key 时子进程 returncode 0 且 stderr 为空；/healthz 返回 200 与 history_key_configured=true。
- 退出码只作附加观察：清掉变量后 python -c "import app.asgi" 本机实测退出码 1，属未捕获异常令解释器以 1 结束（非 sys.exit(1)），数值随平台可变；stderr 含 app.config.MissingHistoryKeyError: CRM_HISTORY_HMAC_KEY is not configured，判据以用例为准。
- 边界 3 条：空白串按未配置处理；31 字节按不可用；已配置时导入不写 stderr。
- 反向对照：用插件给 load_settings 注入默认 key（tests.mutation.skip_key_mutation）后，test_ac3 实测 2 failed、6 passed、退出码 1，日志 docs/checks/mutation-key-check-removed.log。
- 证据：docs/checks/pytest-ac3.log、docs/checks/screenshots/ac3-startup-key.png、docs/checks/junit/ac3.xml。

### AC4 主联系人移交后两名联系人各有 1 条对应历史
- 做法：app/events.py 的 handover_primary 校验同一公司、非自身、被移交方为 primary，再降级与升级，最后为两人各写 1 条 action=event、reason=primary_handover、actor_type=service，两条共用 operation_id。
- 验证位置与输入：tests/test_ac4_handover.py。输入同 company_id 的两名联系人（primary 与 member）。
- 可数判据：7 条用例实测 7 passed。返回 2 条；按 object_id 分组各 1 条；changes 恰好一条 member_identity，primary→member 与 member→primary；operation_id 集合大小 1 且非空；两条 actor_type 都是 service。
- 边界 3 条：自交、跨公司、被移交方不是 primary 三种失败路径都抛 ContactEventError 且历史表 0 行，用 history_rows 等于空列表断言不留半条记录。
- 反向对照：三条失败路径即反向验证；另断言移交记录里手机号仍是 138****8000。
- 证据：docs/checks/pytest-ac4.log、docs/checks/screenshots/ac4-primary-handover.png、docs/checks/junit/ac4.xml。

## 二、真正要解决的事

客户要把三类敏感字段接进统一变更历史：能回答谁在何时把手机号改成什么，又不能把值复制进历史表形成第二条明文数据面，还要能用摘要判断是不是同一个号码。故脱敏发生在写入路径唯一入口，而不是查询时再遮。四类事件（绑定、解绑、主联系人移交、合并）纳入同一留痕：移交与合并是一次操作多条记录，共用 operation_id，事后可按操作回放。

## 三、交付物清单

- 脱敏与摘要：app/masking.py 的 mask_mobile、mask_email、digest_value、summarize_sensitive、sanitize_snapshot、diff_snapshots、validate_envelope；常量 MOBILE_PREFIX_KEEP=3、MOBILE_SUFFIX_KEEP=4、DIGEST_HEX_LENGTH=64。
- 字段注册：app/tracking.py 的 TRACKED_FIELDS 八项（company_id、name、title、mobile、email、member_identity、wechat_bind_status、wechat_unionid）；SENSITIVE_FIELDS 三项；DIGEST_ONLY_FIELDS 一项。
- 变更写入：app/history.py 的 record_change(session, object_type, object_id, action, before, after, actor, reason=None, operation_id=None)（与工单签名一致）；同文件 encode_cursor、decode_cursor、list_object_history、guard_history_payload、serialize_row；DEFAULT_LIMIT=20、MAX_LIMIT=100。actor 守卫：normalize_actor 只接受 IAM 主体标识（X-Actor-Id 头，app/iam.py），手机号形态（纯数字 7–11 位，+86 或分隔符归一后）或含 @ 时抛 HistoryError，用例 test_phone_number_is_rejected_as_actor 与 test_email_address_is_rejected_as_actor。
- 事件写入点：app/events.py 的 record_wechat_bind、record_wechat_unbind、handover_primary、merge_contacts；action=event 或 merge，reason 取 wechat_bind、wechat_unbind、primary_handover、contact_merge，actor_type 固定 service，同一操作共用 operation_id。
- 联系人写入：app/service.py 的 create_contact、update_contact、update_mobile，以及补提案承诺的 soft_delete_contact（action=delete，after 为空）、restore_contact（action=restore，before 为空）；未注册字段抛 ContactInputError；前后快照相同不产生记录。
- 查询接口：GET /api/crm/contacts/{id}/history（app/api.py 的 get_contact_history）。limit 默认 20、允许 1–100，超出 422；游标为 base64url「时间戳|UUID」，按 created_at、id 降序；crm.contact.read 缺失 403、无身份 401、联系人不存在 404、游标非法 400、行不合规 500。
- 表结构：crm_change_log 列 id、org_id、site_id、created_at、created_by、updated_at、deleted_at、object_type、object_id、action、actor、actor_type、reason、operation_id、before、after、changes；crm_contact 另有八个业务列与 is_primary。迁移 migrations/versions/0001_crm_change_log.py，索引 ix_crm_change_log_object_cursor、ix_crm_change_log_operation_id。
- 测试与证据：tests 下 10 个文件共 88 用例；tests/mutation 两个负向插件；docs/checks 按 AC 存日志、JUnit XML、截图与反向对照日志。

## 四、三项 Contract

### ① 依赖与运行环境

Python 3.11.9 实测；依赖：fastapi 0.115.6、uvicorn 0.34.0、SQLAlchemy 2.0.36、alembic 1.14.0、pydantic 2.10.4、psycopg 3.2.3、pytest 8.4.2、httpx 0.27.2。数据库：SQLite（默认）与 PostgreSQL 16.16（见 docs/checks/pg16-environment.log）。

安装、迁移、启动：

```
python -m pip install -r requirements.txt
set CRM_HISTORY_HMAC_KEY=<至少 32 字节的随机串>
python -m alembic upgrade head
python -m uvicorn app.asgi:app
```

未设置该变量时，导入 app.asgi 会在 create_app 里抛 MissingHistoryKeyError（未捕获，解释器随异常结束）；本机实测退出码 1，判据以 tests/test_ac3_startup.py 的用例通过为准。

### ② 逐条复现步骤（命令 + 期望 + 退出码）

1) 全量：python -m pytest -v，期望末行 87 passed, 1 skipped，退出码 0。
2) 接 PostgreSQL 16：设置 TEST_DATABASE_URL 后 python -m pytest -v，期望末行 88 passed，退出码 0（跳过项不再跳过）。
3) AC1：python -m pytest tests/test_ac1_plaintext.py -v，期望 6 passed, 1 skipped，退出码 0。
4) AC2：python -m pytest tests/test_ac2_digest.py -v，期望 6 passed，退出码 0。
5) AC3：python -m pytest tests/test_ac3_startup.py -v，期望 8 passed，退出码 0。
6) AC4：python -m pytest tests/test_ac4_handover.py -v，期望 7 passed，退出码 0。
7) 迁移：python -m alembic upgrade head、python -m alembic current，期望打印 0001_crm_change_log (head)；python -m alembic downgrade base 后两张表消失；三步退出码都是 0。
8) 启动失败复现（附加观察）：清掉 CRM_HISTORY_HMAC_KEY 后 python -c "import app.asgi"，本机退出码 1、stderr 含 app.config.MissingHistoryKeyError；判据用第 5 条里子进程与 create_app 的用例。
9) 反向对照：python -m pytest tests/test_ac1_plaintext.py -q -p tests.mutation.leak_masking_mutation，期望 6 failed, 1 skipped、退出码 1；换 tests/test_ac3_startup.py -q -p tests.mutation.skip_key_mutation，期望 2 failed, 6 passed、退出码 1。

### ③ 实测数字

用例总账：88 = 87 passed + 1 skipped = 四个 AC 28 条（AC1 7、AC2 6、AC3 8、AC4 7，其中 1 条只在 PostgreSQL 上跑）+ 其余六个文件 60 条（masking 16、record_change 13、events 10、history_api 12、migrations 3、reverse_controls 6）；27 + 60 = 87 passed。SQLite 全量 87 passed、1 skipped；PG16 全量 88 passed。匿名 tarball 干净解包复跑 python -m pytest -v：87 passed, 1 skipped，退出码 0；alembic upgrade head 退出码 0 且 current 为 head。以上均由 docs/checks 日志与 JUnit XML 复核。

## 五、专有坑

1. record_change 只 flush 不 commit：它嵌在业务事务里，自己提交会把改字段与写留痕拆成两次，中途失败就改了没痕迹。
2. 历史表 JSON 列塞 UUID/datetime 会报 Object of type UUID is not JSON serializable；投影时用 json_scalar 降级成字符串。
3. SQLite 的 DateTime 丢时区、游标往返会飘；写入统一用带时区 UTC，读出先过 as_utc 再比较，两种库同一套代码可翻页。
4. limit 允许 1–100：超过 100 或小于 1 由参数校验直接 422，不再静默截断，避免调用方以为拿到了全量；默认 20。
5. 移交与合并必须先改完两边、flush，再逐条写记录；先写一边再改另一边会得到一条记录对旧值的错位数据。
6. 共享测试库跑 alembic 会撞别人的 alembic_version；env.py 支持 ALEMBIC_VERSION_TABLE，实测用独立版本表，迁移完 downgrade，不碰其他表。
7. 企业工单未合入时本项目自建 crm_change_log 桩表；合入时保留 record_change 签名替换实现，其余模块不动。
8. contact 表的 wechat_unionid 仍是业务明文（绑定要用），只有历史表是纯摘要；两处不能混为一谈，也不要用摘要回填业务字段。
9. 输出层 fail-closed：历史行不合规（老数据或绕过写入函数灌入明文）时接口直接 500，test_row_with_plaintext_fails_closed 覆盖。
10. 幂等与并发：绑定/解绑每次调用各写一条审计记录，不合并重复事件；写入不加 SELECT FOR UPDATE，历史与业务改动同事务，失败一起回滚；移交/合并的两条记录靠同一 operation_id 关联，游标按 (created_at, id) 翻页无重复无缝隙。

## 六、证据清单（截图与 AC 的对应）

- ac1-masked-envelopes.png → AC1：7 行用例（6 PASSED、1 SKIPPED）与末行 6 passed, 1 skipped。
- ac2-digest-stability.png → AC2：6 行 PASSED 与末行 6 passed。
- ac3-startup-key.png → AC3：8 行 PASSED 与末行 8 passed。
- ac4-primary-handover.png → AC4：7 行 PASSED 与末行 7 passed。
- pg16-full-suite.png → 全量：PostgreSQL 16 上末行 88 passed。
- mutation-ac1.png → 反向对照：6 条 FAILED 与末行 6 failed, 1 skipped。
- mutation-ac3.png → 反向对照：2 条 FAILED 与末行 2 failed, 6 passed。
- ac-states.log 为机器可读汇总，每行字段 AC、status、tests、failures、errors、skipped、log、junit，均在 docs/checks 下。
