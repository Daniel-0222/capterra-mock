### 描述

注册表单的字段名称与后端不匹配，导致注册功能无法正常工作。表单缺少必填的 username 字段，且 Full Name 字段的 name 属性与后端期望的参数名不一致。

### 复现步骤

1. 打开注册页面（/register）
2. 填写所有字段（Full Name、Email、Password、Confirm Password）
3. 勾选 Terms 复选框
4. 点击 "Create Account" 按钮

### 期望行为

填写完所有信息后成功创建账户并跳转到首页。

### 实际行为

注册失败或创建的账户数据不完整。表单发送 `name` 字段但后端期望 `username` 字段（且要求至少3个字符），导致用户名为空无法通过验证。

### 补充信息

- 表单也缺少 Company 和 Role 等可选字段，而原始 Capterra 注册流程中有这些字段
- 每次都能复现
