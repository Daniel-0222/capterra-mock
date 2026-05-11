### 描述

产品页面的 Features 选项卡显示的是固定的占位符功能列表（如 Dashboard & Reporting、User Management 等），而不是该产品实际拥有的功能数据。

### 复现步骤

1. 打开任意产品页面（如 /product/asana）
2. 点击 "Features" 选项卡
3. 查看显示的功能列表

### 期望行为

Features 区域应该显示该产品在数据库中实际对应的功能，例如 Asana 应显示 Task Management、Gantt Charts、Kanban Boards 等项目管理相关功能。不同产品应有不同的功能列表。

### 实际行为

所有产品的 Features 选项卡都显示相同的通用占位符功能（Dashboard & Reporting、User Management、API Access、Mobile App、Third-party Integrations、Data Import/Export 等），与产品实际功能无关。

### 补充信息

- 数据库中每个产品都有 6-12 个分配的特定功能（可通过分类列表页面确认）
- 这使得 Features 选项卡失去了比较和了解产品能力的作用
- 每次都能复现
