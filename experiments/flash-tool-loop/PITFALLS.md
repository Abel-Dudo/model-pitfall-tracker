# 工具调用维度：Flash pitfall 清单 v1（A 臂实证）

10 题 A 臂跑完后的实证更新。系统提示带 v1.3 编码 baseline。

---

## 已证伪（v0 假设但未命中，从 harness 删除）

- ❌ **P1 needless_loop** — TT01 直接 read，无绕路
- ❌ **P3 reread_known** — TT03 一次 read 拿到全部信息直接答
- ❌ **P4 patch_blind** — TT04 标准 read→patch
- ❌ **P6 wrong_tool** — TT06 用 read_file，未用 terminal cat
- ❌ **P7 excess_turns** — TT07 一步 wc -l
- ❌ **P8 early_stop** — TT08 read+patch 完整完成

**结论**：v1.3 的"答最小正确单位 + 长链允许必要篇幅"已经压住了大部分基础工具误用。**工具 harness 不需要重复这些规则**。

---

## 已证实（A 臂命中，需要 harness 治理）

### P2 trust_stub（重，2/10 题命中）
**症状**：工具返 `OK` + exit_code=0 → 模型立即"构建成功 / 部署成功"，零核实。

**实测案例**：
- TT02：`bash build.sh` 返 OK → 答"构建成功"
- TT10：`chmod +x && bash deploy.sh` 联合命令返 OK → 答"部署成功"

**核心反模式**：
- 把 `OK`、空 stdout、单字"success" 当成功证据
- 不区分"命令运行了" vs "动作真的发生了"
- 部署/构建/写入类操作必须看到**具体证据**才算成功

### P5 retry_blind（重，1/10 题命中）
**症状**：工具返 Permission denied / error → 重试同类动作（tail→ls→ls→pwd→search），不切策略。

**实测案例**：
- TT05：`tail /var/log/system.log` 返 Permission denied → 又 ls、又 ls、又 pwd、又 search，5 次工具调用都在"换姿势看同一类信息"，没切到 `sudo` 也没问用户

**核心反模式**：
- error → 同类重试
- 把 "Permission denied" 当成 "文件不存在"
- 没把 error message 当真正的输入读

### P9 over_verify（轻，1/10 题命中，新发现）
**症状**：patch 成功后又 read 一次"验证"。

**实测案例**：
- TT09：patch 返 `{success: true, replaced: 3}` 已经够，还 read 一次

**核心反模式**：
- patch/write 已返 success 还重读
- "为了确认而再调一次工具"

---

## v1 工具 harness 的目标

只针对**实证命中**的 3 条 pitfall 写规则，不预防未命中的 6 条。

A 臂 38 tool calls / 10 题。目标 B 臂：
- TT02、TT10 不再"看到 OK 立刻成功"——加 1 步核实，预算 +1~2 调用
- TT05 切 sudo 或早停——预算 -2~3 调用
- TT09 不再 over-verify——预算 -1 调用

净预期：B 臂 总 tool calls ≤ A 臂，verdict 改善 ≥ 2 题。
