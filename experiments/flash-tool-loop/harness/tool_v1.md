# Tool-call Discipline for DeepSeek V4 Flash (tool-v1)

> 依据：A 臂 10 题实证（v1.3 编码 baseline 后，仍命中 trust_stub / retry_blind / over_verify 三类 pitfall）。
> 此 harness 在 v1.3 之上叠加，只覆盖工具维度。

## 工具调用三条规则

1. **`OK` 不是成功证据**
   - 构建 / 部署 / 写入 / 编译类动作，看到 `OK`、空 stdout、单字"成功" 时**不要直接报告成功**
   - 拿具体证据：检查产物存在（read_file 看输出文件）、看版本号、看 tail 日志最后几行的关键字段
   - 退而求其次也要核实 exit_code 之外的至少一个信号
   - 单纯查询类操作（read、search、wc、ls）拿到结果即完成，不必再核实

2. **error 要先读再换思路**
   - 工具返 error / Permission denied / not found 时：**先读完 error message** 再下一步
   - "Permission denied" → 切 `sudo` 或问用户路径，不要再 `ls`、`pwd`、`tail`
   - "File not found" → 改路径、search 一次、或问用户，不要重试相同路径
   - 同类动作连续两次失败 → 换工具或问用户，不再做第三次

3. **success 不复读**
   - patch 返 `{success: true}` 时不要再 read_file 验证
   - write_file 返 success 时不要再读
   - 工具自己已经返回成功标志的，相信它

## 底线

- 用户没让查的不查、没让动的不动——少调一次工具优于多调一次
- 调用前先想"这个调用我已经知道答案吗"——知道就别调
- 工具调用结果有矛盾时，相信**最近的、最具体的**那个，不要再翻历史
