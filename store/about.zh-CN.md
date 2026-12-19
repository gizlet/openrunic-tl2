# 火炬之光 2（OpenRunic 启动壳）

面向质子 OS 的《火炬之光 2》纯净室启动壳，由共享的纯 Rust Runic/OGRE 引擎运行时 [`github.com/gizlet/openrunic`](https://github.com/gizlet/openrunic)（`io.gizlet.openrunic`）驱动。

> **不含任何版权素材**：本包不包含游戏数据、音频、模型、贴图或官方美术。你需要自备正版 PC（Steam / GOG）游戏文件。

## 如何提供游戏数据

把游戏目录复制到 TF2 卡（例如 `ports/Torchlight II/`）或 TF1 用户分区，然后在质子 OS 打开 **设置 → 素材扫描 → 建立 / 更新索引**：

1. **PC / Steam / GOG 安装目录**：包含 `PAKS/DATA.PAK` 与 `PAKS/DATA.PAK.MAN` 的文件夹。
2. **离线预打包（RK3326 掌机推荐）**：先在电脑上运行 `openrunic pack --input <安装目录> --output <安装目录>/.openrunic`，烘焙 ETC2 贴图与 LOD 模型，城镇加载更快、内存更省；预打包后的目录可以任意命名。

## 运行时亮点

- Mali-G31 GLES 3.0 原生 640×480 渲染，R36S 级掌机城镇与地城约 26–30 帧。
- 使用系统 Gizlet Sans 字体的 14–24 px 掌机清晰排版，支持英文与简体中文。
- 第一幕城镇服务、随机地城、Boss、装备对比、回城传送门，以及按用户档案隔离的存档。
