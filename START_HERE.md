# Sunward 现代小镇 / Sunward Modern Town

这是完整下载包。解压一次即可使用，全部场景、独立模型、贴图和可编辑源文件都已包含。

## 先打开小镇

用 Blender 打开：

    Sunward_Town/native_runtime/Sunward_Town_Open_Me.blend

它会链接包内的分区文件与共享贴图。请保留整个解压目录，不要单独移动这个 .blend。
源文件记录的 Blender 版本为 4.3.2。

## 按用途找文件

| 你要做什么 | 文件位置 |
| --- | --- |
| 查看完整小镇 | 上面的 Sunward_Town_Open_Me.blend |
| 修改小镇原始模块 | Sunward_Town/native_authoring/Sunward_Authoring_Editable.blend |
| 在游戏引擎中导入完整小镇 | Sunward_Town/glb/world/World_LOD1.glb 与 Sunward_Town/glb/districts/ 下的 16 个 *_LOD1.glb |
| 选用单件建筑、道路、道具 | AssetLibrary/Assets/；目录与名称见 AssetLibrary/Catalog/assets.json |
| 编辑单件模型的 Blender 源 | AssetLibrary/Blender/ |

完整小镇的默认 GLB 共 17 个，已经按米制世界坐标摆好；导入时保留坐标与比例。
不要把同一区域的 LOD0、LOD1、LOD2 同时显示。glb/ 与 textures/ 必须保持相邻关系；
AssetLibrary/Blender/ 与 AssetLibrary/Textures/ 也必须保持相邻关系。

## Godot 导入

导入 GLB 时启用 Meshes → Force Disable Compression，然后 Reimport。
小镇说明在 Sunward_Town/qa/godot/README.md；单件模型的更新设置在
AssetLibrary/assets_import_config_patch/README_zh.md。
这些目录中的 project.godot 是技术验证工具，不是预先组装的游戏入口。
本下载包没有 Unity / Unreal 验证或完整游戏系统的承诺。

## English

Extract this one archive. Open
`Sunward_Town/native_runtime/Sunward_Town_Open_Me.blend` in Blender to see the
complete town; keep the extracted folders together so linked districts and textures resolve.
The recorded source workflow used Blender 4.3.2.

Use `Sunward_Town/glb/world/World_LOD1.glb` plus the 16 district `*_LOD1.glb`
files for the default town in a game engine. Their world-space placement is already set.
Individual models are in `AssetLibrary/Assets/`; editable libraries are in
`AssetLibrary/Blender/`. Keep every GLB's relative texture layout intact.
For Godot, enable **Meshes → Force Disable Compression** and reimport.
The included QA projects are verification tools, not ready-to-play games.

原始技术文档中提到的分包是制作归档记录；本包已经包含全部内容，无须再下载其他分包。
Historical technical notes refer to the original small archives. Everything is
already included here; no additional archives are required.

## v02 使用许可与来源 / License and provenance

购买一次，下载这一个完整 ZIP。完整解压后按上方入口打开。
整包买家许可见 MODEL_LICENSE.txt；CC0 例外及原始来源见 PROVENANCE/。
v02 只更新说明、许可和来源，模型、Blend 与贴图字节保持 v01 原样。
未列入 CONTENTS.json 的历史脚本不随包附送，也不承诺一键重建。
当前文件哈希清单为根目录 CONTENTS.json。

One purchase provides this single complete ZIP. Extract it fully and open the
entry point above. See MODEL_LICENSE.txt and PROVENANCE/ for terms and exceptions.
v02 changes documentation only; model, Blender and texture bytes are unchanged.
Historical script references do not promise included generators or one-command
rebuilds. CONTENTS.json is the current archive file/hash inventory.
