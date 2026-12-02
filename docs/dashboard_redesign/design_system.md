# Scientific engineering dashboard design system

目的：让 PHY/SWQA 工程师先理解实验对象、范围和结论，再钻取计划、Oracle 与原始证据。适配 Streamlit 1.51.0，不升级依赖；保持单一只读离线应用。

## Tokens

- Ink `#183247`：标题与正文，优先高对比度。
- Ocean `#176b87`：当前来源的交互和主要序列。
- Teal `#168574`：合格证据；状态同时使用文字。
- Amber `#aa711f`：不确定、历史范围或需复核。
- Red `#b54747`：失败/阻塞。
- Canvas `#f5f8fa`、surface `#ffffff`、border `#dbe4e9`：浅色阅读面；不依赖渐变装饰。

字体使用系统 sans-serif / 中文系统回退，标题 28–36 px、章节 20–24 px、正文 15–16 px、注释不小于 13 px；间距以 8 px 为基准。页面采用左对齐、最大宽度阅读栏，桌面优先两栏，窄屏自然堆叠；数据表只用于图下细节。避免颜色作为唯一状态区分，图表标注范围、分母与来源。动画可暂停、复位并尊重 reduced motion。

## 内容网格

```
[scenario + evidence scope + run]              [source policy]
[page question / result]                       [evidence status]
[primary diagram or comparison chart      ][interpretation]
[filtered evidence detail / run identifiers                 ]
```

仅显示真实记录；无法绑定 Requirement、case、Oracle 时显示 UNLINKED_EVIDENCE。当前、历史和未资格观测分开计算。

## 技能与兼容性

- Anthropic frontend-design，官方 `6e83444ffacecd38b93d1be8381967de84a427f6`，Apache-2.0：以测试流程与科学证据为主题，使用节制配色、清晰排版、真实截图自评；技能文件只存于服务器缓存。
- Streamlit 官方 developing-with-streamlit，`0f279dab1a0a54d078ebbdc03a968b731c2053b8`：参考 dashboards/layouts/charts/theme/design/accessibility/testing；使用原生列布局、明确 chart 语义、AppTest 和浏览器测试。此技能面向更新的 Streamlit；遇到 1.51 不支持的 API 不使用，不升级现有环境。既有可暂停动画组件按项目兼容性保留。
