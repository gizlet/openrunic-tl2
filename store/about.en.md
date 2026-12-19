# Torchlight II (OpenRunic Shell)

Clean-room Gizlet OS launcher shell for **Torchlight II**, powered by the shared [`github.com/gizlet/openrunic`](https://github.com/gizlet/openrunic) pure-Rust Runic/OGRE engine runtime (`io.gizlet.openrunic`).

> **Zero Copyrighted Assets**: This package contains no game data, audio, meshes, textures, or official artwork. You must supply your own legally owned PC (Steam / GOG) game files.

## How to Provide Game Data

Copy your game folder onto your TF2 card (for example `ports/Torchlight II/`) or the TF1 user partition, then open **Settings → Asset Scan → Build / Update Index** on Gizlet OS:

1. **PC / Steam / GOG install**: the folder containing `PAKS/DATA.PAK` and `PAKS/DATA.PAK.MAN`.
2. **Pre-packed (recommended for RK3326 handhelds)**: run `openrunic pack --input <install> --output <install>/.openrunic` on a computer first. It bakes ETC2 textures and LOD meshes so towns load faster and use less memory; the folder may then have any name.

## Runtime Highlights

- Native 640×480 rendering on Mali-G31 with GLES 3.0, around 26–30 FPS in towns and dungeons on R36S-class handhelds.
- Crisp 14–24 px handheld typography using the system Gizlet Sans font, English and Simplified Chinese.
- Act 1 town services, procedural dungeons, bosses, loot comparison, Town Portal, and per-profile saves.
