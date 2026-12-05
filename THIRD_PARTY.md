# 图标素材来源

多数彩色替换图标来自 [完美图标补全计划](https://github.com/pzcn/Perfect-Icons-Completion-Project)。
固定上游提交及每张图片的 Git blob SHA 记录在 `targets.json`，构建时重新校验。
使用该项目 `icons/<应用包名>/0.png`（背景）及 `1.png`（前景），不修改图案或配色。

0.3.11 通过 XML 资源配置将 BOSS 直聘前景显示为原宽高的 90%、闲鱼前景显示为 85%。两项背景保持原比例，原始 PNG 字节及 Git blob SHA 保持不变。

图标、商标及相关素材的权利归原作者和相应权利人所有；本项目的代码不改变素材授权。
上游包含其他主题作者的独立作品，本构建只使用上述默认分层素材，不导入 `themes/`。

## 闲鱼普通入口

0.3.7 使用该计划的 `icons/com.taobao.idlefish/0.png`（背景）与 `1.png`（前景），两者是正常的普通图标分层素材，没有会员皇冠。
本次固定提交中，两张图片的 Git blob SHA 分别为 `39c2db70bdbd5ee0aa76cda2e57daef10663a17f` 和 `97a1dbde2b9c17d643b63df321c7eed0f65c6616`，打包保持原始 PNG 字节。
运行时仍覆盖普通入口的 `drawable/idlefish_ic_launcher`（`0x7f0807a6`）。0.3.6 使用过 APK 自带普通图案；此前将补全计划素材说成会员图案的描述不准确，已纠正。

拼多多的“原图”对照在安装时从手机已安装的 APK 读取，仅存入模块自身的预览图片，不更改原应用。

## 招行及高德的初始映射

0.3.9 从匹配版本的已安装 APK 只读提取 `aboutbank_version_cmb_logo.webp`（招商银行）和 `auth_logo.png`（高德地图），作为初始映射的原样副本，保持字节和密度配置，避免初始映射误改应用内部图片。校准后最终桌面图标仍使用补全计划默认分层素材。这两张原图的资源、版本和 SHA256 见 `targets.json` 的 `bootstrap_artwork`；素材权利仍归原作者和相应权利人所有。

## QQ 普通图标

0.3.10 使用补全计划 `icons/com.tencent.mobileqq/0.png`、`1.png`，保留经典企鹅和红围巾。固定提交中两张图片的 Git blob SHA 分别为 `36b0a07054311f5608f31e1adb6c1feac1aaf4f5`、`7dcf20ba4bbce56a722808d48312bb1b5e3732e3`，构建保持原始 PNG 字节。前后对照的原图从匹配版本 QQ 的 `r/b/icon.png` 只读提取，不进入公开源码。

## 知乎++

0.4.2 将补全计划 `icons/com.zhihu.android/` 的彩色前后景用于 `com.github.zly2006.zhplus` 的普通和圆形入口。上游包名和素材校验值记录在 `targets.json`。Pixel 从新的彩色图案生成主题图标。WebUI 的原图取自知乎++ 0.31.1 在配对 Pixel 上的离屏渲染。

## 哔哩哔哩普通图标

0.4.3 使用补全计划 `icons/com.bilibili.app.in/` 中的旧国际版白底粉字图层覆盖国内版的普通和圆形入口。0.4.4 从同一图层的粉色像素提取字标蒙版，用作主题单色层。

0.4.9 的小米 17 相机图标使用已安装的 Pixel 相机 10.4.117.936816638.14 的原始彩色前景、背景和单色矢量层。对照中的小米原图来自小米相机 6.7.000480.0。素材文件名、密度和 SHA256 记录在 `targets.json`，原始素材保存在本地构建缓存。

## 主题图标

Dead Cells 的火焰图案取自 [Monocons 的 `dead_cells.svg`](https://github.com/k4ustu3h/monocons-android/blob/53116adea5f003d76c3b55da86c831861ee06fef/svgs/dead_cells.svg)，许可证为 Apache-2.0，正文位于模块的 `webroot/vendor/LICENSE-Apache-2.0.txt`。本项目将原矢量图转为透明蒙版并调整画布。

0.4.3 的 QQ 单色图层取自同一提交的 [Monocons `qq.svg`](https://github.com/k4ustu3h/monocons-android/blob/53116adea5f003d76c3b55da86c831861ee06fef/svgs/qq.svg)，同样按 Apache-2.0 分发。已将图案转为透明蒙版，并按 85% 彩色前景的可见高度调整大小。

0.4.12 的抖音单色图层取自同一提交的 [Monocons `tiktok.svg`](https://github.com/k4ustu3h/monocons-android/blob/53116adea5f003d76c3b55da86c831861ee06fef/svgs/tiktok.svg)，按 Apache-2.0 分发。彩色矢量和初始映射图片取自抖音 41.1.0，文件与校验值见 `themed-icons.json`。

其余单色图案来自对应应用图案或完美图标补全计划素材的单色适配。仅适配主题图标的应用沿用匹配版本的原彩色图案，构建时从本地提取的应用资源读取。

## KernelSU JavaScript SDK

WebUI 使用官方 npm 包 `kernelsu@3.3.0` 的原始 `index.js`，声明的许可证为 Apache-2.0。
版本、下载地址和校验值见 `webui/vendor/README.md`，许可证正文随包分发。
所有脚本和图标均随模块提供，不从 CDN 加载。
