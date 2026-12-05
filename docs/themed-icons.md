# 主题图标审查

2026-11-17 对当前手机机主用户的全部 97 个桌面应用做了浅色、深色主题图标审查。59 项已有单色层，38 项使用系统自动生成，97 项均成功渲染。2026-11-18 根据用户逐项复核，以下 15 项为本轮清单。

已选 9 项反色。百度网盘、飞书、高德地图、盒马、美团、小米运动健康、建设银行、中国联通、QQ。反转主题图案的透明蒙版后，系统调色关系恢复一致。

| 应用 | 本轮对照 |
| --- | --- |
| 京东 | 已选只调主题底色。保留原图案大小、表情和身体，将圆底调到系统主题的标准底色。 |
| 铁路12306 | 已选原铁路标志，去掉底色渐变和小字。 |
| 闲鱼 | 已选只留原字标。 |
| 招商银行 | 已选去圆徽、去条纹的单色稿。 |
| Dead Cells | 已选 Monocons 实心火焰。 |
| The Day Before | 已选日历和对勾单色稿，边框与底色分开。 |

## 结果

本机 `dist/theme-icons-preview.html` 可直接打开，默认展示用户复核的 15 项，支持切换浅色、深色或同时看两种配色。筛选可以切回全部 97 项。候选和复核清单保存在 `build/themed-audit/user-review/`，其中 `jd-background-comparison.png` 对照京东现状和只调底色版。

原始扫描依据保存在本机 `build/themed-audit/` 下的 `manifest.json` 和 `review/`，包括应用版本、单色层来源、Launcher APK SHA256 和渲染图。

系统现状和反色候选调用手机 Pixel Launcher 的 `BaseIconFactory`、`MonoIconThemeController` 及原生绘制代码。新提取、绘制的单色稿和线稿沿用相同的两套配色离线合成。实机动态时钟、日历和徽标可能存在差异。

## 首版范围

按应用补充标准 `monochrome` 图层，系统生成继续作为兜底。优先保留效果合适的已有单色层；方向不合适时，基于原图生成正确的透明蒙版并逐项检查；插画、背景纹理或细节复杂的图标单独制作。彩色前景、背景及现有缩放比例独立保留。

Android 支持在自适应图标中提供独立单色层；未提供时，Android 16 QPR2 起可自动生成。实现依据见 [Android 自适应图标文档](https://developer.android.com/develop/ui/compose/system/icon_design_adaptive)。

Dead Cells 采用 Monocons 的实心火焰，并按系统主题配色预览。[Monocons 原图](https://github.com/k4ustu3h/monocons-android/blob/main/svgs/dead_cells.svg)

0.4.12 为抖音 41.1.0 加入 Monocons 单色层。WebUI 可比较浅色和深色主题，彩色图层来自原 APK。[Monocons 抖音图案](https://github.com/k4ustu3h/monocons-android/blob/53116adea5f003d76c3b55da86c831861ee06fef/svgs/tiktok.svg)

Monocons 的应用映射与本机扫描的 97 个桌面入口直接匹配 58 项。小米运动健康额外对照国际版 Mi Fitness 素材，当前包名没有直接匹配。这轮明确有问题的 15 项中，只有 QQ 与 Dead Cells 直接匹配。Dead Cells 采用 Monocons，QQ 和小米运动健康沿用已选的反色稿。Google 的图标沿用手机实际显示，导出的谷歌翻译和 Google Fit 样本不用于决定替换。

完整三栏对照在本机 `dist/monocons-comparison.html`，默认展示全部 97 项。原版沿用主题适配前的审查图，含当时启用的彩色修复。当前版由同一 Pixel Launcher 在已安装 0.4.0 的手机上离屏渲染，15 个模块单色层均已确认加载。两次采样间更新过的 15 个应用单独标明版本。可切换浅色与深色，也可按已适配、Monocons 匹配和系统自动生成筛选。素材来自固定的 [Monocons 版本](https://github.com/k4ustu3h/monocons-android/tree/53116adea5f003d76c3b55da86c831861ee06fef)。

当前版图标下方标出来源。应用自带单色层 59 个，系统自动生成 23 个，模块单色层 15 个。来源筛选可与 Monocons 匹配筛选同时使用。系统基于模块彩色图标生成的主题图标会注明彩色来源。后续优先筛选系统自动生成且实际显示有问题的图标，默认保留应用自带的单色层。

0.4.0 打包以上 15 项。9 项在原有彩色覆盖中增加单色层，6 项用已安装 APK 的彩色图案新建主题覆盖。小米运动健康使用原彩色位图配白底包装为自适应图标。京东的单色层保留完整狗身图案，底色由系统填充。

WebUI 的「彩色／主题」切换按当前视图统计适配数量。主题对照随界面的浅色、深色模式使用审查配色，桌面上的实际配色由系统决定。主题列表的「覆盖已生效」表示系统已选中覆盖资源。由系统设置控制主题图标开关。

单色图层和审核对照放在 `artwork/themed/`，对应的版本、来源及校验值记录在 `themed-icons.json`。运行 `python fetch_theme_originals.py` 可从连接的手机提取 6 项所需的彩色资源。构建会校验版本及资源内容。
