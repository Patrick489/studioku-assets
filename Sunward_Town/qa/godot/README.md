# Godot 真实导入与静态物理验证

结论：记录范围内通过。引擎为 Godot 4.6.3.stable.official.7d41c59c4，headless 实际执行，无渲染画面。

## 最终输入和实际结果

- 对应 portable manifest SHA-256：01e0022536a313fe0e4a74b82c8dc36c43606785137e49958aecd3bfd07487ad
- 54/54 GLB 与 30 张包内相对路径 PNG 在新目录重新复制、哈希核对并真实导入。
- 默认 17 个视觉文件与 17 个碰撞文件同时装入，水平范围 400×400m；538 个可见网格。
- 136 个来源碰撞网格转换为 410 个静态组件：239 个严格几何等价 BoxShape3D，171 个 ConcavePolygonShape3D。
- 1230/1230 外侧表面样点通过：射线命中指定面、球体从不重叠起点扫掠被阻挡、接触重叠命中。反方向仅作诊断，不能抵消外侧失败。
- 0.35m 半径角色尺度：410 个组件、560 个支撑/楼体侧墙样点通过；8 条明确道路/步道线段自由扫掠通过且两端有地面支持。
- 基础 surface 索引中的零面积导入三角为 0（检查阈值 cross.length_squared ≤ 1e-20）；节点、网格、材质引用、纹理实际尺寸/解码及坐标范围检查通过。
- 最大组件重建误差：1.078959303e-05m。引擎导入、单文件检查、同场检查三阶段 exit code 均为 0，无 ERROR。

范围补充：退化三角扫描只检查基础 surface，未审查 Godot 自动生成的内部 LOD 或阴影网格。1230 个外侧与 560 个角色接触样点排除其他 body 来准确归因于指定目标；8 条通行路线扫掠则包含全场碰撞。

## 必需导入设置

Godot FileSystem 选中 GLB → Import 面板 → Meshes → Force Disable Compression 打开 → Reimport。
实际参数是 meshes/force_disable_compression=true。本包脚本在首次导入前写入该设置。
默认压缩在同字节 canonical 候选的 17 个文件上造成 4962 个导入退化三角；关闭后消失。这是已实测的必要配置，不应照默认压缩使用。
官方参数说明：https://docs.godotengine.org/en/4.6/classes/class_resourceimporterscene.html#class-resourceimporterscene-property-meshes-force-disable-compression

## 碰撞适配器

GLB 内的代理网格本身不自动产生物理。static_proxy_adapter.gd 逐位置连通体生成独立 StaticBody3D，并将形状顶点移至自身局部中心、以 body 变换补偿原世界位置。
只有八个角点、六面面积和外向体积均证明等价于完整轴对齐盒时，才转换为原生 BoxShape3D；其余保持原三角形的 ConcavePolygonShape3D。没有为通过测试加厚几何或跳过失败面。这里的等价是引擎浮点精度内的几何等价，原导出含微米级近轴误差；Box 资源与原三角表示并非逐位相同，原 GLB 字节始终未改。
完整薄面合并 trimesh 的小球 sweep 曾失败，局部连通体及等价原生盒方案保留了真实几何并通过当前全部测试。诊断历史见 diagnostic_history.json。
另按完整源分类移除了误入物理的两类视觉道路漆/斑马线（1600 组件、19200 三角），所有视觉标线仍保留；实体道路、步道、25 个平台和 80 个坡板保留。见 diagnostics/collision_semantic_correction.json。

## 在其他目录复现

要求已安装 Python 3.10+ 和上述确切 Godot 编辑器版本。解压所有镇包到同一根目录，保留 glb/ 与 textures/ 相对关系。

```sh
python3 reproduce_town.py --package-root /path/to/unpacked-town --godot /path/to/godot --output /path/to/new-empty-check
```

--output 必须尚不存在；脚本不会覆盖现有项目。--check-inputs 可仅检查全部 GLB 和纹理的准确哈希。
该脚本已完整实跑，复制到新项目后实际导入并执行两组 GDScript。validation_manifest.json 中绝对 source_path 只保留来源信息；复现通过包内 basename+SHA 定位，不依赖原云端路径。
这是验证项目，未提供打开即玩的游戏、自动流送或 LOD 切换。默认只装入 recommended_default 的 17 个视觉文件；LOD0/LOD2 是建筑替换件，不得与同区 ARCH_LOD1 重叠加载，STATIC 部分仍需保留。

## 材质与验收边界

Godot 4.6.3 不支持 KHR_materials_ior；13 个文件的源玻璃 IOR 被忽略，源 GLB 保留该值。详见 material_compatibility.json。没有宣称玻璃渲染外观一致。
碰撞范围为楼体封闭外壳/体量和世界地面支持；不覆盖街具、树干、室内、所有细障碍，也没有完整角色控制器、全图导航、动态刚体、流送或自动 LOD 测试。8 条路线是明确样本，不是全镇可通行认证。
云端显示条件不可用，因此没有 Godot 图形截图、GPU/FPS 性能或视觉验收，也没有 Unity/Unreal 认证。记录的阶段耗时只是本机流程耗时。

## 证据

RESULTS.json 为简表；godot_validation_report.json、godot_assembly_report.json 为真实逐项结果；reproduction_summary.json 和三份日志记录命令、退出码与耗时；verified_import_configuration.json 核对实际导入配置及依赖 SHA。源码和 portable 输入 manifest 同包保留，checksums.sha256 可检查证据完整性。
