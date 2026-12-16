# Sunward Town：先读这里 / Start here

约 400 × 400 米的现代卡通小镇，16 区、128 栋组合建筑、20 种配方。72 件独立模型库另行交付；128 栋是场景实例，不是新增 128 件独立资产。
本次完成通用交换格式和下列技术检查。场景仍有可见组合重复；不宣称售卖品质视觉终验、可直接运行的游戏或帧率保证。

## 1. 解压与选择

共 24 个普通 ZIP，每个小于 20,000,000 字节；可独立解压，不是二进制分卷。
请新建空目录，把所需 ZIP 全部解压到同一处，合并同名 Sunward_Town 文件夹。不要自动改名为 Sunward_Town 2，不要漏掉共享贴图。
这套根目录与此前 72 件独立资产包分开，不覆盖它们的 Blender/ 或 Textures/。

- 查看/编辑原始场景：Editable_Authoring_01 + Shared_Textures_01–03 + 本 Readme_QA 包，共 5 包。
- 打开合并 runtime 原生场景：Runtime_Libraries_01–09 + Shared_Textures_01–03 + 本包，共 13 包。
- 默认全镇 GLB：Default_GLB_01–07 + Shared_Textures_01–03 + 本包，共 11 包。
- 完整交换与 Godot 复验：默认 GLB 组合再加 Optional_LOD_GLB_01–02、Collision_GLB_01，共 14 包。
- 完整保留全部内容：24 包全部解压。逐包大小、SHA256、内部路径见 DATA_PACKAGE_INDEX.json。

## 2. Blender 入口

实测 Blender 4.3.2；建议此版本或兼容更新版本。

原始可编辑场景：native_authoring/Sunward_Authoring_Editable.blend
保留全部 13,959 对象、1,132 个网格数据块、共享模块、隐藏 LOD 与原相机。只把贴图无损外置，几何/UV/对象变换指纹与冻结源一致；打开无需运行脚本。
此文件保留原始 authoring 编辑结构及旧辅助碰撞。最终修正并通过引擎验证的碰撞在 runtime / Collision GLB 中，不能把原 authoring 辅助碰撞直接视为相同的正式结果。

合并版入口：native_runtime/Sunward_Town_Open_Me.blend
默认显示 WORLD + 16 区，通过 //districts/ 相对路径链接 54 个分区文件。编辑某区可直接打开 districts/RT_*.blend，或自行建立 Library Override；原始 authoring 更适合继续修改独立模块。
每个分区含自身可编辑网格与本地材质图，共享外部 PNG。跨库存在等价材质数据块重复，不声称其内存与单文件版完全相同。
两套入口均从实际交付 ZIP 解压至新目录并真实重开：库/图像只在新目录内解析，无 missing datablock；runtime 默认计数和 17 区位置一致。

## 3. 默认 GLB 与 LOD

export_manifest.json 是入口清单。加载 recommended_default=true 的 17 项：glb/world/World_LOD1.glb 和 glb/districts/ 下 16 个 *_LOD1.glb。
文件已在全镇米制世界坐标定位，不要逐文件重新居中、排列或缩放。Blender Z-up 转 glTF Y-up：[x,y,z] → [x,z,-y]。

LOD 手动互斥：
- 默认区文件含 ARCH_<区>_LOD1 与 STATIC_<区>。
- 使用该区 LOD2 或 A3/B2/B3/C3 的 LOD0 时，只关闭 ARCH_<区>_LOD1，再加载替换建筑；保留 STATIC 和 WORLD。
- 不要叠加同区建筑层。LOD2 仅供远景轮廓；静态道具没有随建筑 LOD2 自动减面。
- 4 个 LOD0 文件只覆盖 26 栋代表建筑，其余 102 栋没有同等级高细节。
- 未提供自动距离切换、分区流送或导航。

14 个超限 GLB 无损外置图像，其余 40 个与 canonical 文件逐字节一致。glb/ 和 textures/ 必须保持相对结构。外部 PNG 共 32 个：30 个供 GLB 使用，另 2 个供原生源；没有缩图或有损重编码。详见 GLB_EXCHANGE.md。

## 4. 实测预算与结果

默认 runtime：538 个网格对象，5,358,342 三角；3,097,603 个 Blender runtime 源顶点、14,019,225 个 glTF POSITION 元素（含 UV/法线/材质缝分裂），2,563 个序列化 primitive、73 种使用中的材质图。
默认几何 bufferView 为 490,919,244 字节，是磁盘序列化数据量；30 个唯一源图像按 RGBA8/无 mip 估计 154,140,672 字节。两者都不是引擎 RAM/VRAM、draw call 或 FPS 实测。合批减少对象，也会展开共享几何，仍需按目标设备优化。
建筑替换 LOD0 合计 1,730,056 三角，LOD2 合计 61,716 三角，不能与默认建筑重复相加。最终碰撞 136 个源网格、129,640 三角。

Blender：54/54 GLB 实际回导通过，零面积三角为 0；最大源 bounds 误差约 0.000015259 m。材质/IOR、贴图通道、UV 统计与分区位置通过。另对 410 个建筑/LOD/碰撞对象与批准总平面独立交叉验证，避免错误基线自证。
便携副本：54/54 在搬移目录真实回导，334 个外部 URI 解析成功，13,706 个几何二进制区段逐字节保持。
同机位实渲见 renders/B2_matched_roundtrip_comparison.png，咖啡门店近景，CPU Cycles 32 samples、无降噪；仅作局部源/干净 GLB 回导视觉核对。01_overview 与 07_street_walk 为冻结 authoring 实际图。

Godot 4.6.3：54/54 GLB + 30 PNG 真实 headless 导入；17 默认 + 17 碰撞同场 400 × 400 m；410 组件、1,230 外侧接触样点、560 个半径 0.35 m 角色尺度支撑/墙面样点与 8 条明确通行线段通过。完整范围见 qa/godot/README.md。

## 5. 碰撞与探索范围

Collision GLB 是普通代理几何，需引擎适配器产生物理体。覆盖封闭楼体与世界地面支持，不覆盖所有街具、树干、种植池、室内和细障碍。
两类纯视觉道路标线已按完整类别移出碰撞：1,600 组件/19,200 三角。视觉标线仍在，25 个实体抬升平台、80 条坡板及道路/步道支撑保留。
入口有可见闭门，未提供可进室内、门动画、上下楼、驾驶或商店交互。原始外部路线几何审计含实际家具/树干及负例，见 qa/authoring；它不等同于简化碰撞的引擎导航结果。
角色样点和 8 路线不证明全镇所有位置可通行。入口有台阶，未进行法规无障碍或轮椅可达认证。

## 6. Godot 必需设置与复验

必须设 meshes/force_disable_compression=true 并重新导入。该版本默认有损压缩曾把大跨度合并网格细节压成零面积三角，关闭后消失。
qa/godot/static_proxy_adapter.gd 按位置连通体生成碰撞并局部居中。仅严格证明几何等价的盒体改为 BoxShape3D，其余保留原拓扑 trimesh；世界几何不变，避免大坐标薄面的小球 sweep 精度问题。
该 Godot 构建忽略 KHR_materials_ior；GLB 与 Blender 保留 IOR，因此不能声称 Godot 玻璃渲染一致。

已安装 Python 3.10+ 和 Godot 4.6.3 后，在 Sunward_Town 目录运行：

    python3 qa/godot/reproduce_town.py --package-root . --godot /path/to/godot --output /path/to/new-empty-check

输出目录必须不存在。脚本实际复制、导入并检查；加 --check-inputs 可只核对输入哈希。完整复验需要全部 54 GLB 和 30 PNG，即上面的完整交换 14 包组合。
纯文件检查无需 Blender/Godot：

    python3 verify_delivery.py --scope all

scope 可用 authoring、runtime、default_glb、exchange，按已下载组合检查。

## 7. 证据目录与验收边界

- qa/native：真实 ZIP 异地重开和源内容保持。
- qa/blender：canonical 真实回导最终结果。最后 WORLD 修订重新导入；53 个未变文件通过精确 SHA/源基线复用已实际执行的检查。
- qa/portable_glb：当前便携文件实际回导、无损几何和纹理证明。
- qa/godot：引擎结果、配置、适配器、已解决诊断历史和可搬移复验入口。
- qa/exchange：位置、碰撞语义、法线、精度修复、预算与图像证据。
- source：构建/导出/审计方法存档，保留制作目录约定。从零重建还需另行交付的 6 个模型库；打开 native 不需要运行这些脚本。可搬移用户复验入口为 verify_delivery.py 及 Godot reproduce_town.py。

UV 检查为有限值、范围、一二阶矩统计，不是逐角点对应证明。Godot 退化扫描仅基础 surface，不含引擎自动 LOD/shadow mesh。接触样点排除其他 body 以归因到目标；8 条通行路线含全场碰撞。
没有 Godot 图形渲染、Unity/Unreal 测试、完整角色控制器、动态物理、全图导航、自动流送、GPU/帧率或最终视觉验收。技术通过仅在上述证据范围内成立。
