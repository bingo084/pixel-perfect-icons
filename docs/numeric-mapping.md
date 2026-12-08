# 数值 ID 映射

0.4.17 起，所有数值映射都按当前安装的 APK 和实际桌面入口尝试校准。应用版本号、目标资源 ID 和扫描时的 CRC 无需预录到模块。系统先按初始资源名建立 idmap，模块再将该映射指向当前桌面图标。idmap 的 CRC 必须与手机当前的 APK 相符。

| 应用 | 系统建立初始映射的资源 | 校准的图标 |
|---|---|---|
| 拼多多 | `drawable/logo` | 普通桌面入口 |
| 闲鱼 | `drawable/appicon_skin_default_badge` | 拆分包中的普通桌面入口 |
| 招商银行 | `drawable/aboutbank_version_cmb_logo` | 拆分包中的桌面入口 |
| 高德地图 | `drawable/auth_logo` | 拆分包中的桌面入口 |
| 盒马 | `drawable/hm_replacement_small` | 普通桌面入口 |
| 抖音 | `drawable/ic_s_s_douyin` | 普通桌面入口的主题图标 |

招行、高德、盒马和抖音的初始映射使用已核对的主包位图副本 `clean_seed`，保留原图字节和密度。校准后，实际桌面 ID 选中 `clean_icon`，初始资源恢复原有读取路径。抖音另外比较原 APK 和候选图标的彩色前后景渲染，颜色或图案变化时保留原映射。应用改名或删除了初始资源、系统无法生成对应 idmap 时，需要重新检查该应用。

闲鱼的「新朋友」入口 `drawable/appicon_skin_new_friend` 使用独立的按名 RRO。它处于启用状态并实际读到替换图标时，模块直接使用这条映射。高德等应用的启动 Activity 未声明图标时继承 ApplicationInfo 图标。

静态 RRO 先让系统建立一对一的初始映射。`numeric.sh` 调用一次性 `NumericIcons` helper，只校准本模块以下缓存文件中的正反向资源对：

```text
/data/resource-cache/system_ext@overlay@local.pixelperfecticons.com_xunmeng_pinduoduo.apk@idmap
/data/resource-cache/system_ext@overlay@local.pixelperfecticons.com_taobao_idlefish.apk@idmap
/data/resource-cache/system_ext@overlay@local.pixelperfecticons.cmb_pb.apk@idmap
/data/resource-cache/system_ext@overlay@local.pixelperfecticons.com_autonavi_minimap.apk@idmap
/data/resource-cache/system_ext@overlay@local.pixelperfecticons.com_wudaokou_hippo.apk@idmap
/data/resource-cache/system_ext@overlay@local.pixelperfecticons.com_ss_android_ugc_aweme.apk@idmap
```

不修改应用 APK、不重签名、不安装管理应用、不注册新的动态覆盖、不加入常驻服务或 SELinux 策略。资源表、图案和代码仍来自各自的构建输入。

写入前核对当前桌面入口 ID、目标和覆盖 APK 的路径及元数据 CRC、idmap 魔数和版本、策略、条目数量、原目标 ID、正反映射一致性及所有读取边界。仅支持一对一映射；不认识的格式直接停止。先在临时文件中准备，保持原文件的属主、权限及 SELinux 文件上下文；加载成功并确认目标 ID 选中了本模块的自适应图标后，才在同一目录原子替换缓存文件。没有缓存备份；临时文件在退出时移除，下次处理时只清理本模块对应前缀的遗留临时文件。

开机完成后维护映射，重新校准时登记一次图标缓存刷新。WebUI 的手动清理也会在刷新前维护所有数值映射。映射已经正确时直接复用。APK、映射或格式校验失败时保留现有映射。自动刷新要求至少一项覆盖通过校验。停用或卸载模块后重启会恢复应用原资源。

只读检查同时验证当前桌面入口 ID、加载主包及拆分包后的资源实际归属，以及图标可被解析为 `AdaptiveIconDrawable`。Java helper 不调用应用代码，运行时限制 64MB Java 堆及 20 秒；每次执行后退出。

已在手机的专用临时目录用真实 `idmap2`、真实主包及拆分包验证两个普通图标，生产脚本副本的校准、读取和重复执行均通过；真实系统缓存哈希未变。图像与证据见 `build/device-validation/idmap-probe/`，它们不是已部署桌面的截图。正式版本仍需刷入后确认开机阶段和桌面效果。

0.3.9 的独立验证覆盖四项数值映射。招行、高德初始映射的渲染与原图完全一致；校准后实际桌面资源选中补全计划自适应图标，初始资源继续保持原样。高德的启动 Activity 图标为 0 时按 ApplicationInfo 图标检查。生产脚本副本通过重复执行、错误 CRC 保留映射、权限保留及临时文件清理验证；真实系统 idmap 的哈希或缺失状态均未变。证据在 `build/device-validation/numeric-0.3.9/results.json`，尚未安装新模块。

实现依据：[AOSP ResourceMapping](https://github.com/aosp-mirror/platform_frameworks_base/blob/main/cmds/idmap2/libidmap2/ResourceMapping.cpp)、[AOSP AssetManager2](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/libs/androidfw/AssetManager2.cpp)、[ApkAssets](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/content/res/ApkAssets.java)。读取映射使用 `ApkAssets.loadOverlayFromPath` 和独立 `AssetManager.Builder`，不通过会再次按路径查找映射的旧接口。
