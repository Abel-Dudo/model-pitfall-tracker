# Pitfalls observed for claude-opus-4-7

## 工具使用
- 改文件用 patch，不用 sed/awk

## 任务边界
- 用户要修哪一行就只改那一行，不顺手重写函数或重构周边
