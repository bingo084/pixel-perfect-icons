# Pixel Perfect Icons 项目约定

## 提交

- 一项可独立说明的改动对应一笔提交。用简短的英文标题说明意图，正文按需补充。暂存前核对范围，提交前运行与改动相关的检查。
- 完成仓库改动后创建本地提交，并报告提交哈希和验证结果。提交只包含本次任务涉及的文件。

## 发版

1. 版本采用 `MAJOR.MINOR.PATCH`。修复递增补丁版本，兼容的新功能递增次版本，不兼容变更递增主版本。同步 `build.py` 的 `VERSION`、单调递增的 `VERSION_CODE` 和 README 的版本说明。
2. 将发版范围收进提交，记录主要变化、兼容性和实际验证范围。以干净的发版提交构建，运行 `python build.py`、`python -m unittest discover -s tests -q` 和 `npm test`。涉及 WebUI 或真机行为时，记录相应验证结果或待验证项。
3. 核对 ZIP 内的 `module.prop` 和 `dist/SHA256SUMS`。为构建所用的提交创建带注释的 `vX.Y.Z` 标签，写明安装包文件名和 SHA256。保留该版本的安装包和校验值，后续修复使用新版本和新标签。构建产物、手机扫描缓存和签名密钥均在 Git 跟踪范围之外。
4. 用户授权推送时，将目标分支和发版标签推送至远端，并核对远端标签指向同一提交。创建 GitHub Release 或上传安装包时须有对应授权，发布说明与附件应匹配已校验的标签和安装包。

参考 [Semantic Versioning](https://semver.org/) 和 [Git 标签文档](https://git-scm.com/docs/git-tag)。
