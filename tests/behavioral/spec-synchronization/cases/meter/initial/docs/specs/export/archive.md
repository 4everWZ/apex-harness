# 导出规格 v3

规范修订：3

## 契约

省略 format 时输出 JSONL；只接受 jsonl。非法格式返回 HTTP 400，不输出部分文件。清单媒体类型 application/vnd.meter.export.v2+json；保存 30 天。已移除旧版仅保存 10 天的方案。

## 验收

JSONL、非法格式、错误原子性和保存期已验收，见[当前检查](../../evidence/export.md)。
