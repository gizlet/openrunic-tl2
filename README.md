# openrunic-tl2

Gizlet OS Schema 5 zero-binary launcher shell (`io.gizlet.openrunic-tl2`) for running **Torchlight II** on the shared [`github.com/gizlet/openrunic`](https://github.com/gizlet/openrunic) (`io.gizlet.openrunic`) engine runtime.

- **Zero binaries**: delegates execution to `runner = "github.com/gizlet/openrunic"`, which starts `openrunic run --dir=<app> --entry=Data/PAKS/DATA.PAK --save=<saves>`.
- **Zero copyrighted assets**: mounts user-supplied local game data (`[[assets]]` `kind = "dir"`, `mount = "Data"`, `download = false`) read-only from TF2/TF1 storage.
- **Supported local data layouts**:
  - PC / Steam / GOG installation folder (`Torchlight II/PAKS/DATA.PAK` + `DATA.PAK.MAN`)
  - The same folder pre-packed with `openrunic pack` (adds `.openrunic/`, any folder name; recommended on RK3326 handhelds)

## Build & Verify Locally

```sh
./scripts/ci.sh
```
