# Sunward Modern Town · 独立 GLB 材质与视觉 QA

日期：2026-10-19。本独立审查未保存、修改原生源文件，也未直接修改正式 exports；修复工作副本由主线程统一采用。本文中的原生产路径是审查溯源信息，交付文件位置见下文。

## 最终结论：通过（限本项交换 QA）

- 结构、贴图、主 PBR 参数及 12 个代表样本视觉交换一致性通过。
- 发现并修复了 6 个文件的非默认 IOR 丢失；原始失败证据保留，不以低视觉误差掩盖参数缺口。
- 主线程已统一采用 6 份修复，并重封稳定 v2 manifest。最终 175/175 文件 SHA/JSON/材质检查通过，416 个材质对照零失败。
- 最终 manifest SHA256：253949dd4d131352ac74c25dcca09601f9a79ac303f9dd90d255c3b262efd4c2。6 份原生 blend SHA 全部未变。
- 这是一项 Blender 原生 → GLB → Blender 的交换检查；不替代引擎导入、运行时渲染、碰撞朝向、性能或完整交付验收。

## 覆盖范围与方法

正式 manifest：175 个文件，分别为 72 LOD0、38 LOD1、65 Collision。独立资产数仍为 72；LOD 和碰撞不额外计数。

1. 对 6 份原生 blend 只读打开，独立按 candidate_catalog 定位资产，不借用正式导出器的几何/材质判断。
2. 对全部 72 LOD0 独立求 evaluated geometry 的三角数和米制包围盒，和 manifest 对比。
3. 解析全部 175 个 GLB 的 header、JSON/BIN、manifest SHA256、材质、图像与 UV 引用；实际解码所有嵌入图像。
4. 对 416 个材质实例检查基础色、金属度、粗糙度、alpha、双面性、normal strength、emission、transmission 和 IOR；对源与导出图像逐像素比较。roughness 专门比较 GLB packed G 通道与原始灰度源图。
5. 12 个代表样本，分别从真正原生和真正 GLB 回导几何先生成 24 张图；修复后仅对 vending_machine 和 bus_shelter 两项定点复渲 4 张，最终对照页更新为修复后的版本。其余 10 项 GLB 哈希未变，复用既有图。使用同一个独立场景、同机位、同光源、同 AgX 色彩管理、同分辨率、同 Cycles 随机种子，无降噪。
6. 已直接查看全部 3 张高分辨率并排对照页，以及最终两项 IOR 修复定点对照页。棋盘底显示 alpha，另外保留每资产 x5 差分热图。

渲染：Blender 4.3.2 / Cycles CPU / 固定 2 线程 / 448×448 / 32 samples / seed 17 / 无 OIDN。

代表样本：roof_hvac、shop_awning、wall_window、car_compact、vending_machine、shop_crate（空箱）、tree_broadleaf、grass_upright、grass_arching、plaza_paving、bus_shelter、bench。

## 已证实通过项

- 175/175 最终稳定 v2 文件 header、SHA256、JSON 和内嵌图像可读。
- 596 个嵌入图像引用，未发现外链纹理/外链 buffer、坏图、缺 UV0、遗漏 normal 或 PBR 纹理。
- 33 组去重后的纹理语义对照中，基础色 RGB、normal RGB、roughness G 通道最大误差均为 **0/255**，尺寸一致。
- 72/72 LOD0 独立原生几何与正式 manifest 的 bounds 误差为 0 m，三角数差为 0。
- 12/12 渲染样本的轮廓 IoU 为 **1.0**，回导尺寸误差为 0 m，三角数差为 0。
- 最终 12 项 RGB 前景平均绝对误差最高为 **0.09232/255**（roof_hvac）；alpha 前景平均绝对误差全部为 **0/255**。IOR 修复后 vending_machine 的 RGB MAE 为 **0.0001952/255**（修复前 0.1055/255），bus_shelter 为 **0.00001769/255**（修复前 0.00404/255）。固定种子并不保证更换 tessellation 后各条路径完全相同，因此低幅差分中仍含采样因素。
- 直接看图：墙窗/车窗的既定不透明外观一致；售货机内部货物、候车亭玻璃的 alpha 显示一致；树叶与草叶颜色/细节、空箱把手和内部、长凳木材、遮阳篷条纹、空调格栅未出现肉眼可见结构或材质丢失。
- Collision 文件未夹带渲染材质/图像。本项没有审核碰撞法线方向或物理构造。

## 已修复的原始失败：非默认 IOR 被导出器省略

| 文件 | 材质 | 原生 IOR | 未修复 GLB 回导 IOR |
|---|---|---:|---:|
| LOD0/vending_machine | MT_Life_displayglass | 1.0599999428 | 1.5 |
| LOD0/bus_shelter | M_MT_blue_glass | 1.4500000477 | 1.5 |
| LOD1/bus_shelter | M_MT_blue_glass | 1.4500000477 | 1.5 |
| LOD0/bus_stop_sign | M_MT_blue_glass | 1.4500000477 | 1.5 |
| LOD0/notice_board | M_MT_blue_glass | 1.4500000477 | 1.5 |
| LOD1/notice_board | M_MT_blue_glass | 1.4500000477 | 1.5 |

这些材质使用 alpha BLEND，而不是 transmission。低 alpha 使当前渲染中全资产平均误差较小，但不能据此忽略非默认参数丢失。

根因：本机 Blender 官方 glTF 插件 `blender/exp/material/extensions/ior.py` 中，只有同材质已经导出 transmission、volume 或 specular 扩展时才允许导出 IOR。本项目这些材质不触发该条件。已读实际安装代码，不是对失败原因的猜测。

规范依据：[Khronos KHR_materials_ior 规范](https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Khronos/KHR_materials_ior)。标准 metallic-roughness 默认 IOR 是 1.5；该扩展允许在材质上独立指定 IOR。本项目相关材质不使用被排斥的 unlit / specularGlossiness 扩展，故可直接添加。

## 最小修复与实证

历史生产脚本 patch_ior_working_copies.py（未随包附送）曾生成 `ior_corrected_working_copies/{LOD0,LOD1}` 中的 6 份 GLB：

- 只在对应 material.extensions 增加 KHR_materials_ior.ior 的原生值。
- 顶层 extensionsUsed 增加 KHR_materials_ior。
- 重新编码、4-byte 对齐 JSON chunk，重新计算 GLB 总长；BIN chunk 原样保留。
- 不改变源资产、几何、纹理、alpha、材质主参数或正式导出。

历史生产脚本 verify_ior_import.py（未随包附送）已分别真实回导原始和修复版本。`ior_import_verification.json` 证明原始六项为 1.5，修复六项全部准确恢复原生值。

`ior_correction_manifest.json` 含原文件路径、工作副本路径、材料变更、原/新 SHA256。已由主线程统一采用与封存；本审查随后核实正式文件 SHA 与已验证工作副本 SHA 一致，并完成最终全量审计。

后续独立 Godot 检查已证实：Godot 4.6.3 导入器不应用 KHR_materials_ior，详见交付包 `QA/Godot/material_compatibility.json`。目标引擎需要等效配置介质 specular 或明确保留该兼容性边界。这些材质使用 alpha 透明而非物理 transmission；本项不构成跨引擎光学外观等价证明。

## 交付包中的证据

以下文件位于 GLB 包的 `QA/Materials/`，其文件名相对于该目录：

- `ASSET_EXCHANGE_REVIEW.md`、`review_status.json`：本报告与最终结论
- `comparison_sheet_01.jpg`、`02.jpg`、`03.jpg`：12 个样本的最终原生/GLB 并排对照
- `render_pixel_metrics.json`：每样本 RGB、alpha、轮廓和尺寸误差
- `render_roundtrip_geometry.json`：渲染样本真实原生与回导几何
- `glb_material_texture_audit.json`：最终 v2 的 175 文件全量审计，零失败
- `ior_import_verification.json`：6 个文件修复前后真实回导 IOR 对照
- `final_visual_evidence_snapshot.json`：最终对照图所用正式 GLB 哈希；10 项未变，2 项已修复后复渲

两项修复后定点渲染的额外像素指标也随包附于此目录，最终具体路径以包内 `SHA256_MANIFEST.json` 为准。

审查过程中还生成了逐张原生/GLB PNG、差分图、源材质快照、源纹理提取件、工作副本、初始失败审计和基线图片。这些是生产过程记录，不在本次精简交付证据清单中；本文出现的原生产文件名不表示它们随包附送。源图像与可编辑分类库在配套 Source_Textures 包中。

生产 manifest 的原始哈希用于锁定本轮验证输入。交付 `Catalog/exchange_manifest.json` 追加了 delivery_path，因此它本身的文件哈希会不同；每个 GLB 的内容哈希保持不变。实际 GLB 文件位置请用 delivery_path，源分类库位置请用 `Catalog/assets.json` 中的 source_blend。

本独立审查未测试：所有72资产逐一多视角视觉、动画、目标引擎实时光照/透明排序、不同GPU和移动端性能。Godot的IOR支持、静态碰撞法线及采样物理检查由独立报告覆盖，见 `QA/Godot/README.md`；未进行Godot图形外观验收。这里没有把未跑的项目标为通过。
