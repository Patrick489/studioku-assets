# Sunward Town portable GLB exchange / 小镇可搬移 GLB 交换副本

此目录保留全部 54 个 GLB 的相对路径。只为满足普通 ZIP 文件小于 20,000,000 字节的交付限制，对实测压缩后超限的 14 个分区 LOD1 GLB 外置贴图；另外 40 个 GLB 完全逐字节复制。碰撞 GLB 全部逐字节复制。便携转换流程不改写 canonical GLB 或 Blender 源；本目录采用当前已完成审计的最终 canonical 基线。

## 必须一起保存的文件夹

- glb/world/：连续地面与道路默认层
- glb/districts/：16 个默认 LOD1 分区
- glb/lod/：建筑替换 LOD0 / LOD2
- glb/collision/：17 个原样复制的独立碰撞候选
- textures/：30 个按 SHA256 命名的原始 PNG，供外置贴图的 GLB 共享
- export_manifest.json：全部 54 个 GLB 的当前大小、SHA256、角色和外部依赖
- portable_manifest.json：转换清单、逐段几何 SHA256、共享贴图与 ZIP 压缩大小
- qa/：真实搬移后 Blender 回导与无损比较报告

解压所有交付 ZIP 到同一个位置，合并 Sunward_Town 文件夹。必须保留 glb/ 与 textures/ 的相对结构。不要只移动某个外置贴图 GLB；相应贴图由合法相对 URI（例如 ../../textures/<sha256>.png）定位。整个 Sunward_Town 文件夹可以一起移动、复制或交给引擎导入。40 个 canonical_byte_copy 文件保持内嵌图像（如该 GLB 含贴图）；14 个 external_images_lossless 文件使用共享原始 PNG。

Each standard ZIP is a separate ordinary archive, not a split-volume archive. Extract all delivered archives into the same destination and merge the Sunward_Town folder. Keep glb/ and textures/ in this exact relative layout. The external-texture GLBs are portable together with their shared folder dependencies, not as isolated single files.

## 无损要求与核验

- PNG 从 GLB image bufferView 中逐字节提取，无重新编码、缩放、色彩空间变换或像素修改；按完整 SHA256 去重。
- 只移除外置图像对应的 bufferView 与二进制区段，保留每个几何 bufferView 的全部原始字节，更新索引、偏移、buffers.byteLength 与 4 字节对齐。
- 节点名、节点变换、层级、网格、primitive、材质 PBR / IOR、sampler 和 texture 绑定均保持相同。Accessor 只改变其 bufferView 索引；UV、顶点、法线、索引不变。
- 保留 13,706 个非图像 bufferView 的前后 SHA256 证明。40 个无需转换的 GLB 有完整文件 SHA256 相等证明。
- 逐文件压缩实测使用普通 ZIP_DEFLATED、compresslevel=6，包含 ZIP 头与中央目录。所有 GLB 和 PNG 单独成 ZIP 均小于 20,000,000 字节。最终交付的组合 ZIP 应再次测量，不能只把逐文件压缩大小相加当作最终大小。
- 最大单 GLB ZIP：B4_LOD1.glb，16,510,274 字节。最大单 PNG ZIP：8,183,119 字节。没有拆分几何，也没有减面。

## Blender 检查范围

全部 54 个 GLB 已从全新搬移目录真实导入 Blender 4.3.2 空场景并通过，显式 merge_vertices=False；共享贴图只能在搬移目录内解析。验证三角数、节点层级、米制 bounds、UV、材质常量（含 IOR）、纹理连接、打包原始图像字节和解码像素，并与原始通过报告逐文件比较。最终结果见 qa/portable_glb/relocation_validation.json 与 qa/portable_glb/roundtrip_validation.json。这里不声称完成 Unity / Unreal 验证、引擎 draw-call 或 FPS 实测。

说明：LOD0 / LOD2 是建筑替换，不能与 LOD1 建筑同时叠加统计。碰撞候选的具体引擎行为另见引擎验证报告。未重新渲染与原始 GLB 完全等价的重复预览。

最终 QA：54 / 54 通过；4,290 个源 / GLB / 回导材质常量比较、636 个贴图角色比较、692 个源 / 回导 UV 统计比较通过。334 个外部 URI 均在搬移后的共享 textures/ 中成功解析。全部 canonical 文件 SHA256 均与最终清单一致；WORLD 碰撞的授权增量修订见下文。

source/portable_glb/ 中的脚本记录本次构建和验证方法，复现原始对照实验需要原始完整工作目录及 canonical 基线；游戏引擎使用 glb/ 与 textures/ 不依赖这些脚本或原始工作目录。

## WORLD collision 最终增量修订

canonical WORLD_Collision.glb 已移除两类纯视觉标线代理（1,600 个组件、19,200 三角），最终为 8 个 mesh / 127,036 三角；道路、步道、平台与坡板支撑保留。便携副本逐字节复制这个最终文件，SHA256 为 7d9df54206f5b65d323c8e31eba1ada86b0b5cc570973db17b97c3ab9aa50efb。该文件在搬移目录重新真实回导通过；另外 53 份 GLB 的 SHA256 未变，沿用本次早先实际回导证据。最终 54 / 54 通过。
