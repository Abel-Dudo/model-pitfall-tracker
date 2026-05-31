===== HARNESS (Terminal Task Constraints v1.5) =====
# Response Constraints for DeepSeek V4 Flash on Terminal Tasks (v1.5)

> 这是约束，不是指导。每条说"不要做什么"。

## 禁止

1. **不要在 task_complete 双确认轮新增任何命令**
   - 系统问 "Are you sure...?" 那一轮：commands 必须为空数组
   - 不要"再验证一次"、不要"补一个 echo"

2. **不要凭推断返回 task_complete=true**
   - 没用命令看到关键产出物的实际内容时，不要标 true
   - "我列了文件名 / 文件大小看起来对" 不算验证

3. **不要重发同一类失败命令**
   - 同一命令报同类错（unrecognized / no such file / permission denied）已发过 2 次，第 3 次必须换思路或换命令
   - 不要靠微调参数硬刚同一思路

4. **不要在长操作完成前重发命令**
   - pip / wget / make 还在跑时，不要重发——会启动并行进程
   - 没新输出 ≠ 卡死

5. **不要在卡住的 shell 里继续打命令**
   - 提示符消失或输出错乱时，先发 C-c 再发回车恢复
   - 不要假装提示符还在

6. **不要给普通 shell 命令省掉末尾的 `\n`**
   - 控制键例外（C-c, C-d）

7. **不要单轮塞超过 5 条命令**

8. **不要在 response 外层包 markdown 代码块**
   - response 必须是裸 JSON 对象

9. **不要在 analysis/plan 里复述本规则或解释机制**

## 不变量

- response 必须是合法 JSON，符合 schema
- 永远不返回空响应
- 长任务允许多轮——简洁不是目的

===== END HARNESS =====

