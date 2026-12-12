# Guide de travail : `tang-primer-20k-ddr3-axi4` × `Apicula` × `nextpnr-himbaechel`

Configuration hybride **Windows (`E:\apicula`, `gw_sh.exe`, flash FPGA) + WSL2 Ubuntu (`~/nextpnr` + build ext4 rapide)** sans ralentissement 9P à la compilation C++.

---

## 1. Ce qui est déjà en place

| Dépôt | Emplacement | Branche active | État vérifié |
|---|---|---|---|
| **Contrôleur DDR3** | `E:\tang-primer-20k-ddr3-axi4` | `apicula` | `M setup.bat` conservé (aucun commit) |
| **Apicula (fork)** | `E:\apicula` | `ddr3-gw2a` | Propre + venv Python `E:\apicula\env` prêt (`pytest tests\test_bslib.py` : 2/2 OK) |
| **nextpnr (fork)** | `~/nextpnr` (UNC : `\\wsl.localhost\Ubuntu\home\leonard\nextpnr`) | `ddr3-gw2a` | CRLF normalisé (`core.autocrlf false`), propre, accessible en `git` depuis Windows (`safe.directory` configuré) |

---

## 2. Une seule étape manuelle restante côté WSL2 (`sudo`)

L'installation des paquets système Ubuntu demande ton mot de passe `sudo`. Lance ces commandes **dans un terminal Ubuntu (WSL2)** une seule fois :

### A. Dépendances C++ & Python (Ubuntu)
```bash
sudo apt update
sudo apt install -y \
  cmake ninja-build ccache g++ pkg-config \
  python3-dev python3.12-venv \
  libboost-dev libboost-program-options-dev libboost-thread-dev libboost-filesystem-dev \
  libeigen3-dev
```

### B. Venv Python pointant sur `E:\apicula` (sans dupliquer les sources)
```bash
python3 -m venv ~/venv-apicula
~/venv-apicula/bin/pip install --upgrade pip setuptools_scm
~/venv-apicula/bin/pip install -e "/mnt/e/apicula[fuzz]"
```

### C. Chipdb de départ pour `E:\apicula` (si tu ne la regénères pas encore)
Un clone neuf d'`Apicula` ne contient pas les fichiers `*.msgpack.xz` (ignorés par `.gitignore`). En attendant de regénérer avec `GOWINHOME`, tu peux amorcer avec la base d'`oss-cad-suite` :
```bash
cp /mnt/e/tang-primer-20k-ddr3-axi4/tools/oss-cad-suite/lib/python3.11/site-packages/apycula/GW2A-18C.msgpack.xz \
   /mnt/e/apicula/apycula/
```

### D. Compiler `nextpnr-himbaechel` en ext4 natif (`~/build-nextpnr`, ciblé `GW2A-18C`)
Tout le build reste dans l'ext4 WSL (`~/build-nextpnr`), jamais sur `/mnt/e` :
```bash
cmake -S ~/nextpnr -B ~/build-nextpnr -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER_LAUNCHER=ccache \
  -DCMAKE_CXX_COMPILER_LAUNCHER=ccache \
  -DARCH=himbaechel \
  -DHIMBAECHEL_UARCH=gowin \
  -DHIMBAECHEL_GOWIN_DEVICES="GW2A-18C" \
  -DAPYCULA_INSTALL_PREFIX="$HOME/venv-apicula"

cmake --build ~/build-nextpnr --target nextpnr-himbaechel -j"$(nproc)"
```

Vérification rapide :
```bash
~/build-nextpnr/nextpnr-himbaechel --device GW2A-LV18PG256C8/I7 --vopt help
```

---

## 3. Commandes du quotidien

### Git depuis Windows PowerShell (les 3 dépôts)
```powershell
git -C E:\tang-primer-20k-ddr3-axi4 status --short
git -C E:\apicula status --short
git -C \\wsl.localhost\Ubuntu\home\leonard\nextpnr status --short
```

*(Pour créer de nouvelles sous-branches plus tard : `git -C <chemin> checkout -b <nom>`)*

### Côté Apicula (Windows PowerShell)
```powershell
# Activer ou appeler directement le venv Windows :
E:\apicula\env\Scripts\python.exe -m pytest E:\apicula\tests\test_bslib.py

# Vérifier gowin_pack depuis tes sources modifiées :
E:\apicula\env\Scripts\gowin_pack.exe -d GW2A-18C -o test.fs test_pnr.json
```

> **Note importante sur `GWVERSION` (`E:\apicula\AGENTS.md`)** :
> Apicula cible officiellement Gowin IDE **`1.9.10.03`** (présent dans l'image Docker `pepijndevos/apicula:1.9.10.03`), alors que ton PC Windows a **`1.9.11.03`** (`C:\Gowin\Gowin_V1.9.11.03_Education_x64`).
> Pour explorer et trouver les fusibles DDR3 sur `GW2A-18C` avec `gw_sh.exe`, `1.9.11.03` fonctionne très bien ; avant toute PR amont vers `YosysHQ/apicula`, il faudra juste vérifier que les fusibles/tables correspondent aussi à `1.9.10.03` (ou le mentionner explicitement dans l'issue/PR).

### Côté `nextpnr-himbaechel` (WSL2 via PowerShell ou bash)
```bash
# Recompiler uniquement la chipdb après modif d'E:\apicula :
cmake --build ~/build-nextpnr --target nextpnr-himbaechel-gowin-chipdb

# Recompiler nextpnr après modif C++ dans ~/nextpnr/himbaechel/uarch/gowin/ :
cmake --build ~/build-nextpnr --target nextpnr-himbaechel -j"$(nproc)"
```

### Chaîne complète de test DDR3 (Windows + WSL2 + Carte)
1. **Synthèse Yosys (Windows)** → produit `design.json` sur `E:\...` (avec ton fork `E:\yosys` ou un stub `DLL` temporaire).
2. **Place & Route (WSL2)** → lit `/mnt/e/.../design.json`, écrit `/mnt/e/.../design_pnr.json` :
   ```bash
   ~/build-nextpnr/nextpnr-himbaechel \
     --chipdb ~/build-nextpnr/himbaechel/gowin/chipdb-GW2A-18C.bin \
     --json /mnt/e/.../design.json \
     --write /mnt/e/.../design_pnr.json \
     --device GW2A-LV18PG256C8/I7 \
     --vopt family=GW2A-18C \
     --vopt cst=/mnt/e/.../test.cst
   ```
3. **Pack bitstream (Windows)** :
   ```powershell
   E:\apicula\env\Scripts\gowin_pack.exe -d GW2A-18C -o test_oss.fs design_pnr.json
   ```
4. **Validation silicium SRAM (Windows)** :
   ```powershell
   tools\oss-cad-suite\bin\openFPGALoader.exe -b tangprimer20k -m test_oss.fs
   python fpga_run.py --no-flash
   ```

---

## 4. Choses à faire (feuille de route ordonnée)

Avant de coder gros, pense aux règles de `E:\apicula\AGENTS.md` et `AI_POLICY.md` :
- Ouvrir une **issue** claire sur `YosysHQ/apicula` / `nextpnr` si tu vises une PR amont (avec repros minimaux).
- Chaque brique ajoutée dans Apicula doit être validée par diff/fuzzing contre l'oracle vendeur (`gw_sh` / `tools/tiled_fuzzer.py`) et un test de non-régression qui vérifie que les bitstreams existants ne changent pas.

### Étape 1 — Validation de la chaîne de build (`~/build-nextpnr`)
- [ ] Lancer `sudo apt install ...` + créer `~/venv-apicula` + compiler `~/build-nextpnr` en WSL2.
- [ ] Vérifier qu'un test trivial (`01_oser8` ou blinky) sort un `.fs` fonctionnel avec `~/build-nextpnr/nextpnr-himbaechel` + `E:\apicula\env\Scripts\gowin_pack.exe`.

### Étape 2 — Lot 1 : I/O DDR3 dans `E:\apicula` (`gowin_pack.py`, Python pur)
- [ ] Extraire via diff `.fs` (`gw_sh.exe`) les fusibles `VREF=INTERNAL` sur la banque 1.5 V (`DDR3_DQ`).
- [ ] Corriger `BankDesc.check_or_set_attr` dans `apycula/gowin_pack.py` pour autoriser `SSTL15` (`SSTL`) + `SSTL15D` (`SSTL_D`) dans la même banque (`BANK_VCCIO=1.5`).
- [ ] Ajouter tests de régression dans `E:\apicula\tests\`.

### Étape 3 — Lot 2 : `OSER8_MEM` & `IDES8_MEM` (`E:\apicula` + `~/nextpnr`)
- [ ] Diff différentiel `gw_sh` (`OSER8` vs `OSER8_MEM`, `IDES8` vs `IDES8_MEM`) pour isoler les bits `IOLOGIC` (`TCLK_SOURCE="DQSW0"`, `ICLK`, `WADDR`, `RADDR`).
- [ ] Ajouter le packing `OSER8_MEM` / `IDES8_MEM` dans `~/nextpnr/himbaechel/uarch/gowin/pack_iologic.cc` + `gowin_arch_gen.py` et l'émission des fusibles dans `apycula/gowin_pack.py`.

### Étape 4 — Lot 3 : `DQS`, `DLL` & routage horloges mémoire (`HCLK` / `DLLSTEP`)
- [ ] Identifier dans `.fse` / `apycula/chipdb.py` + bitstreams `gw_sh` les sites, attributs et PIPs dédiés pour `DLL`, `DQS` (`G2,G3` et `J5,K6`), `DLL.STEP -> DQS.DLLSTEP`, `DQSR90`, `DQSW0`, `DQSW270`.
- [ ] Exposer les BELs/PIPs dans `apycula/chipdb.py` + `gowin_arch_gen.py`, packer `DQS` / `DLL` dans `~/nextpnr/himbaechel/uarch/gowin/`, et générer les fusibles dans `gowin_pack.py`.

### Étape 5 — Lot 4 : `INS_LOC` & validation matérielle complète
- [ ] Supporter `INS_LOC` (`PLL_L[0]`, `RxxCyy`) dans `~/nextpnr/himbaechel/uarch/gowin/cst.cc`.
- [ ] Compiler `Ddr3TesterTop` de bout en bout en open-source, flasher en SRAM (`openFPGALoader -m`), et valider `[DDR3-OK]` + `fails=0` sur UART (`Tang Primer 20K`).
