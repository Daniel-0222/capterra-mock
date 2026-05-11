### 描述

在产品详情页点击 Features、Pricing、Reviews、Alternatives 选项卡时，选项卡的高亮颜色会改变，但页面内容不会切换——始终显示 Overview（About）部分的内容。

### 复现步骤

1. 打开任意产品页面（如 /product/asana）
2. 点击 "Features" 选项卡
3. 观察页面内容是否切换

### 期望行为

点击不同选项卡后，页面应该显示对应的内容面板（Features 列表、Pricing 信息、Reviews 列表、Alternatives 产品列表），同时隐藏其他面板。

### 实际行为

选项卡文字变为橙色表示被选中，但下方内容区域始终显示 "About [产品名]" 的 Overview 内容，Features/Pricing/Reviews/Alternatives 的内容从未出现。

### 补充信息

- 通过 URL hash 直接访问（如 /product/asana#reviews）也无法显示对应的选项卡内容
- 每次都能复现
