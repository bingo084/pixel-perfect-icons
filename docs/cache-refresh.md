# 图标缓存刷新

## 手动刷新

在 KernelSU 中打开 Pixel Perfect Icons 的 WebUI，点击“清除图标缓存”。按钮立即显示“正在清除…”、等待动画和用时；完成或失败的结果保留在按钮下方。执行中防止重复提交，列表和搜索仍可使用。手动清理检查用户、解锁状态、默认桌面、并发锁及固定缓存路径。0.4.14 起先更新拼多多数值映射，再停止 Pixel Launcher 并删除可重建的图标缓存。若桌面原本在前台，会重新打开桌面；若正在其他应用中，则保留当前应用，返回桌面时重建图标。页面加载时的生效状态检查仍独立执行，按钮不再重复这项工作。

优先通过 KernelSU 异步 `spawn` 执行，避免同步原生接口阻塞网页。旧管理器使用兼容回退，但先绘制等待提示。长时间未收到完成回调时显示“暂未收到清除结果”，不冒充成功，也不自动重试或宣称已取消后台操作。

模块不备份图标缓存，不清除 Pixel Launcher 应用数据。仅允许删除以下四个文件：

```text
/data/user/0/com.google.android.apps.nexuslauncher/databases/app_icons.db
/data/user/0/com.google.android.apps.nexuslauncher/databases/app_icons.db-journal
/data/user/0/com.google.android.apps.nexuslauncher/databases/app_icons.db-wal
/data/user/0/com.google.android.apps.nexuslauncher/databases/app_icons.db-shm
```

`launcher.db`、`launcher_*.db`、小组件预览、桌面布局、壁纸及偏好设置均不属于删除范围。前后景图标仍来自固定上游素材，不保存在这个缓存中。

## 自动刷新

安装或更新模块时，安装器写入 `.refresh-pending` 标记。重启挂载覆盖包后，由 KernelSU 的 `boot-completed.sh` 执行一次刷新；这个时机由 [KernelSU 官方模块文档](https://kernelsu.org/guide/module.html#shell-scripts) 定义。

开机脚本先维护数值 ID 映射，正确时不重写。只有存在 `.refresh-pending` 标记才继续清理缓存。0.4.14 起，重建拼多多数值映射时也会写入该标记。0.4.1 起，解锁后的自动清理沿用已完成的映射维护结果。开机时维护失败，则解锁后重试一次。

自动清理任务等机主用户解锁，最长等待 30 分钟。0.4.8 起，至少一项覆盖资源校验通过，默认桌面为 Pixel Launcher 且当前用户为机主时即可刷新。成功后删除待刷新标记。触发条件为解锁，校验完成后可能正好在用户使用桌面时停止桌面进程。

如果解锁超时或没有覆盖通过校验，保留待刷新标记和缓存，在下次开机重试，也可解锁后在 WebUI 清理。停用或标记卸载的模块会结束自动刷新。应用本身的常规更新由桌面原有的包更新机制处理。

## 日志与并发

模块使用系统 `flock` 避免手动和自动任务同时清理。运行状态放在 `/data/adb/pixel-perfect-icons/`：

- `last-refresh.log`、`last-auto-refresh.log`：最近一次手动、自动清理各保留一份，分别覆盖。
- `last-check.log`：最近一次自动刷新前的覆盖层校验，最多 32 KiB；手动清理不生成或更新它。
- `refresh.lock`：进程锁文件，进程退出自动释放锁，不依赖删除文件解锁。
- `last-mapping.log`：最近一次数值映射维护，最多 16 KiB。
- `mapping.lock`：数值映射维护的进程锁。

没有缓存备份或持续增长的历史记录。状态目录只允许 root 访问，更新模块时保留；卸载后留下这几个诊断文件，避免擅自删除用户查看结果所需的记录。

0.3.14 起使用新路径。旧版的 `/data/adb/pixel-clean-icons/` 只存诊断日志和锁，卸载旧版后可清理，无需迁移。

只读排查可运行模块内的 `check.sh`，它不会清理缓存或重启桌面。当前实现只面向机主用户、Pixel 9 Pro XL / API 37 和 Pixel Launcher。
