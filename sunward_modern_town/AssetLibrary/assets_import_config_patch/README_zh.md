# Godot 导入设置与零面积检查补丁 v1

适用：已交付的同一批 175 个 GLB（72 个 LOD0、38 个 LOD1、65 个碰撞代理），Godot 4.6.3.stable.official.7d41c59c4。

## 为什么追加这份补丁

原报告只覆盖结构导入与静态碰撞：175 项结构检查、282 个闭合外向碰撞形状、846 个外侧采样均通过。当时没有检查导入后的零面积三角，原 PASS 范围不会被重写。

后续对原缓存只读补审，发现 LOD0/bicycle 的 MT_bicycle_001、surface 5（从 0 编号）含 24 个精确零面积三角。相同 SHA-256 的自行车 GLB 在独立新工程中仅关闭 Godot 网格压缩，24 个降为 0，17,352 个总三角保持不变。history/ 保留失败样例与单件对照证据。

本补丁不替换、不修改任何 GLB。它修正 Godot 导入设置，并加入真实导入缓存的逐三角检查。

## 完整新版实测结果

2026-10-19 在全新工程中，从已交付 Assets 分类/文件名布局重新复制并校验全部 175 个 GLB，没有复用旧 .godot 导入缓存：

- 导入、原结构/静态物理验证、零面积扫描三个阶段全部退出 0，无 ERROR。
- 175/175 结构检查通过；65 个碰撞文件、282/282 闭合外向形状、846/846 外侧采样通过。
- 1,857 个 MeshInstance3D、2,009 个 surface，共 395,326 个基础三角，退化三角为 0。
- 175 个实际导入设置均为 meshes/force_disable_compression=true；2,009 个 surface 的压缩标志均关闭。
- 全部源 GLB、复制件 SHA-256 校验通过；原工程和已交付旧证据没有更改。
- 对比全部 175 个实际 .import 参数，唯一变化是 force_disable_compression 由 false 改为 true。

汇总见 reproduction_summary.json；逐资源扫描见 imported_triangle_scan.json；完整结构/物理数据见 godot_validation_report.json；实际三个阶段日志均随附。只有三阶段和全部覆盖门槛都通过，脚本才输出新版 PASS。

## 在自己的 Godot 工程中应用

1. 在 FileSystem 面板选择导入的 GLB。
2. 打开 Import 面板，在 Meshes 分组启用 Force Disable Compression（强制禁用压缩）。不同界面语言显示文字可能不同，底层参数名是 meshes/force_disable_compression。
3. 点击 Reimport（重新导入）。要复现本次完整配置，对这批 GLB 均应用该设置。

官方 Godot 4.6 文档说明 true 会禁用网格压缩：
https://docs.godotengine.org/en/4.6/classes/class_resourceimporterscene.html#class-resourceimporterscene-property-meshes-force-disable-compression

这是导入配置修正；原 GLB 本体不需要重新下载或重新导出。手动改设置不等于已完成上述全部验证，完整复现请运行下一节脚本。

## 用脚本新建完整验证工程

需要 Python 3.10+ 和已安装的上述 Godot 编辑器版本。先将之前交付的所有模型分包解压到同一个 Assets 分类树；此补丁不重复附带约 250 MB 模型或 .godot 缓存。

在本补丁目录运行，替换示例路径：

```sh
python reproduce_assets.py --assets-root /path/to/Assets --check-inputs
python reproduce_assets.py --assets-root /path/to/Assets --godot /path/to/godot --output /path/to/new_verification_directory
```

Windows 可为 --godot 指定 Godot 编辑器 .exe 的完整路径。--output 必须是尚不存在的新目录。脚本递归查找分类树，严格匹配每个 GLB 的 SHA-256，复制后预置 scene importer 与禁用压缩参数，再真实导入、执行原静态 trimesh 验证、扫描导入后的数组。它不会编辑原 Assets 或旧报告。默认 XDG 数据/缓存/配置保存在新目录的 .local 下；可选 --xdg-root 指定 data/cache/config 的共同父目录。

project.godot 只是验证工具配置；直接在本证据目录打开它不会重建缺失的模型。这里不是演示游戏或完整小镇场景。

## 检查范围与限制

零面积判据为 (b-a).cross(c-a).length_squared() <= 1e-20。扫描 MeshInstance3D 每个基础三角 surface 的实际 Mesh.ARRAY_VERTEX/INDEX；未检查引擎自动生成的内部 LOD 索引和 shadow mesh。小而非零三角另行统计，不自动判定为拓扑错误。

物理仍使用原静态凹三角网格适配器与射线、扫掠球、重叠样点；没有换用小镇适配器。保留六个 GLB 的 KHR_materials_ior 兼容限制：本 Godot 导入器不应用源玻璃 IOR。未声明视觉/材质光学验收、截图、GPU/FPS 性能、动态刚体、完整镇导航、自动 LOD 切换或 Unity/Unreal 认证。

checksums.sha256 覆盖本补丁所有其他交付文件。history/old_compressed_scan_failure.json 保留旧失败范围，historical_files_integrity.json 证明旧文件未被覆盖。
