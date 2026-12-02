# Lot 5 : Bilan Write-Leveling, paradoxe BBDHCLK0 vs HCLK direct et bug RTL `wstep < 8` (2026-12-02)

Suite de [LOT5_HCLK_DIAGNOSTIC_2026-12-01.md](file:///e:/tang-primer-20k-ddr3-axi4/doc/LOT5_HCLK_DIAGNOSTIC_2026-12-01.md) résumant l'ensemble des nouvelles données collectées jusqu'à `wlprobe2_hclk_dlyck3` et les comparaisons PnR/bitstream associées.

---

## 1. Résumé simple de la situation

On a maintenant isolé le comportement matériel en deux blocs très nets :

1. **Côté Write-Leveling (`WL`) : verrouillage OSS obtenu avec un délai sur `io_ck` (sur route `BBDHCLK0`)**, et un **vrai bug RTL** découvert dans [Ddr3TesterTop.v](file:///e:/tang-primer-20k-ddr3-axi4/hw/gen/Ddr3TesterTop.v#L10176-L10193) lorsque la transition `0->1` arrive sous `wstep < 8` (`W=05` quand `R=0 C=0`).
2. **Paradoxe principal en suspens (`BBDHCLK0` vs `HCLK` direct)** :
   - **Tous** les bitstreams routés via `BBDHCLK0` (`wlprobe2`, `wl_invck`, `wl_dlyck3`, `wl_dlyck4`) réussissent `READ_CALIB` (`C=8`, ou `C=6` sur `wl_invck`) et verrouillent le WL dès qu'on décale `io_ck` (`W=20`, `W=38`, `W=42`), jusqu'à `15/16` bits OK (`DQ[7:0]` 100% PASS sur `wl_dlyck3`).
   - À l'inverse, **tous** les bitstreams routés en `PLL -> HCLK` direct (`wlprobe2_hclk`, `wlprobe2_hclk_dlyck3`, `h2_clean27_0`, `x0y45_hclk_no33`) échouent dès `READ_CALIB` avec **`W=05 P=0 S=0 R=0 C=0`** et un décalage de mots/beats mémoire, alors même que la référence Gowin (`gw`) passe avec `FCLK` direct (`[DDR3-OK] W=1A P=0 S=0 R=4 C=8`, `[PASS]`).

---

## 2. Résultats expérimentaux observés sur `COM8`

| Build | Chemin `io_fclk` | Modification `io_ck` / autre | Verdict `COM8` (`[DDR3-OK]` + `[FAIL]`) | Lecture clé |
| --- | --- | --- | --- | --- |
| `wlprobe2` | `BBDHCLK0` | Baseline probe (`init_done_latched` + bits `pr_rc_dq*`) | `W=05 P=0 S=0 R=2 C=8`, `G=0143450789ABCDEF H=0000003F00000081` | `H[39:32]=0x3F` (`IOBUF.O -> F6` OK en `READ_CALIB`) ; `H[47:40]=0x00` (DDR3 ne sort jamais `1` en WL) |
| `wl2_wdir0` | `BBDHCLK0` | `WDIR = VSS` en `(54,10)` et `(54,45)` | `W=05 P=0 S=0 R=2 C=8`, `G=0143450789ABCDEF H=0000003F00000081` | `WDIR` flottant n'était pas bloquant |
| `wl2_ck180` | `BBDHCLK0` | `PSDA_SEL = '1100 '` | `W=05 P=0 S=0 R=2 C=8`, `G=0143450789ABCDEF H=0000003F00000081` | Pas de changement visible |
| `wl_invck` | `BBDHCLK0` | `~io_ck` explicite en Verilog | **`W=42` P=0 S=0 R=0 C=6**, `G=3163752789ABCDEF H=0202113500100081` | **Premier verrouillage Write-Leveling OSS** (`0->1` à `wstep=65`) |
| `wl_dlyck` | `BBDHCLK0` | 2× `LUT1(2'b01)` sur `io_ck` | `W=05` P=0 S=0 R=2 C=8, `G=4043040701AB45EF H=FCFC113F00010081` | `0->1` détecté dès **`wstep=4`** (`252 = 0xFC` hits), révèle le **bug RTL `wstep < 8`** |
| `wl_dlyck4` | `BBDHCLK0` | 4× `LUT1` sur `io_ck` | **`W=38` P=0 S=1 R=2 C=8**, `G=0103454789ABCDEF H=0402113F00080081` | **15/16 bits PASS** (seul `DQ[5]` rate les beats 2 et 3) |
| `wl_dlyck3` | `BBDHCLK0` | 2× `LUT1(2'b01)` + 1× `LUT1(2'b10)` | **`W=20` P=0 S=0 R=2 C=8**, `G=0023446709AB4DEF H=0301113F00020081` | **`DQ[7:0]` 100% PASS** (`DQ[8]` beats 2,3 et `DQ[15]` beats 0,1) |
| `wlprobe2_hclk` | `HCLK` direct (`X0Y45`) | Patch `globals.cc` (`id_HCLK`) | `W=05 P=0 S=0 R=0 C=0`, `G=FEDEBE9872543210 H=0000001F00000081` | Lit le mot 1 (`FEDCBA9876543210` à 3 bits près) à la place du mot 0 ; `pr_rc_dq8_1=0`, `WL=0` |
| `h2_clean27_0` | `HCLK` direct (`(9,0)`) | `(27,0)/(54,27)/(54,28)` alignés sur `gw` | `W=05 P=0 S=0 R=0 C=0`, `G=7654321021236567 H=89ABCDEFA300A200` | Mots 32 bits propres (`76543210` / `89ABCDEF`) mais décalés |
| `wlprobe2_hclk_dlyck3` | `HCLK` direct (`X0Y45`) | Même `synth_wl_dlyck3.json` (3× `LUT1` sur `io_ck`) | `W=05 P=0 S=0 R=0 C=0`, `G=003400785A005A02 H=0000000F00000081` | **100% déterministe** (retesté après débranchement/rebranchement USB) ; `WL=0` et `C=0` |

> Note opérationnelle observée lors du flash SRAM (`fpga_run.py`) : si la carte tourne déjà sur le bitstream SPI Flash (`GW` `[PASS]`) pendant les ~2.6 s de chargement SRAM, le buffer UART peut capturer une ligne `[PASS]` résiduelle avant le reboot. Toujours vérifier la présence de `[BOOT] DDR3 Core` pour valider un test.

---

## 3. Découvertes techniques clés

### 3.1 Bug RTL découvert dans `Ddr3ControllerCore` (`WRITE_LEVELING`, `wstep < 8`)

Dans [Ddr3TesterTop.v](file:///e:/tang-primer-20k-ddr3-axi4/hw/gen/Ddr3TesterTop.v#L10176-L10193) :
- `when_Ddr3ControllerCore_l565 = ((wlevel_cnt == 4'b0001) && (8'h08 <= wstep))`
- Lorsque le `0->1` sur `DQ` survient pour `wstep < 8` (observé sur `wl_dlyck` à `wstep = 4`), `wlevel_cnt` s'incrémente (`0 -> 1 -> 2 ...`) dans la branche `else`, mais `wstep` **n'est pas incrémenté** (`cycle <= 7'h0a`). La FSM boucle jusqu'au timeout (`wstep = 0xFF`), puis `READ_CALIB` finit par retomber sur `W = 05`.

### 3.2 Ce que prouve la comparaison A/B `wl_dlyck3` vs `wlprobe2_hclk_dlyck3`

Les deux builds partagent exactement le **même RTL** et le **même fichier synthétisé** (`synth_wl_dlyck3.json`). L'inspection de `pnr_wl_dlyck3.json` vs `pnr_wlprobe2_hclk_dlyck3.json` montre :
- **Identiques** : `rPLL @ X0Y45/PLL`, les 3 `LUT1` `u_ck_dly1/2/3 @ X26Y53`, `dQS_1 @ X10Y54/DQS`, `dQS_2 @ X45Y54/DQS`, `dll_1 @ X55Y54/DLL`, le placement des bascules `fclkRstArea_rst_*`, `SPINE17` (`fclkRstArea_rst_cmd_*`), `SPINE18` (`fclkRstArea_rst_dq*/dqs*`), `SPINE24` (`X55Y54/CLK0`), et le routage fabric de `io_ck` (`X2Y45/F7 -> X26Y53`).
- **Seule différence horloge** :
  - `wl_dlyck3` (`C=8, W=20`) passe par `BBDHCLK0`/`BBDHCLK1`/`LBDHCLK0` (~1.5 ns de retard sur `io_fclk`), ce qui place `FCLK` (~1.5 ns) **aligné avec `PCLK` (`clkoutd`, ~1.5 ns)**.
  - `wlprobe2_hclk_dlyck3` (`C=0, W=05`) injecte `BLPLL0CLK0` (~0.1 ns) directement sur `HCLK_IN0`/`HCLK_IN2`, décalant `FCLK` d'environ ~1.4 ns (~1/2 période DDR3 à 303.75 MHz) par rapport à `PCLK` (`clkoutd`), en plus de séparer `dQS_1` (`X10Y54`, sur `(54, 28) HCLK_OUT2`) du reste de la rangée 54 (`(54, 27) HCLK_OUT0/HCLK_OUT1`).

### 3.3 Ce qui reste différent entre `gw` (Gowin `PASS`) et `h2_clean27_0` (`HCLK` `R=0 C=0`)

L'audit de `Ddr3TesterTop.fs` (`gw`) vs `Ddr3TesterTop_h2_clean27_0.fs` montre :
- Sur la rangée 54, les fusibles non-pip sont alignés (seul diff `(54, 33)`), et `db.hclk_pips` sur `(27, 0)`, `(54, 27)`, `(54, 28)` correspond au câblage `GW` (`TLPLL0CLK0 -> HCLK_IN1 -> HCLK_BANK_OUT0 -> HCLK_BANK_IN0` sans passer par `(54, 28)`).
- En revanche, ils diffèrent encore sur :
  1. **La distribution globale (`clock_pips`)** : en `(27, 26..29)` et `(46, *)` (`SPINE*`, `GT10`), ainsi que `CP (54, 27)` où `gw` active les 16 taps `UNK1105..1120 <- LWB0..7` (nuls dans `h2_clean27_0`).
  2. **Le placement/routage `PLL` et `PCLK`/`io_ck`** : différences dans les tuiles PLL/clocks (`(0, 9)`, `(10, 9)`, `(10, 45)`, `(54, 9)`, `(54, 45)`) et dans le chemin `DDR3_CK` (`SPINE18 -> N111 -> A0` côté `gw`).

---

## 4. Pistes immédiates pour la reprise

1. **Comprendre pourquoi `gw` fonctionne avec `FCLK ≈ 0.1 ns` alors que `h2_clean27_0` et `wlprobe2_hclk` échouent à `R=0 C=0`** : comparer le chemin complet de `PCLK` (`clkoutd`), `DDR3_CK` (`SPINE18` vs `SPINE17`), `PSDA` / sortie PLL (`CLKOUT` vs `CLKOUTP` / `BLPLL0CLK0` vs `TLPLL0CLK0`) et les taps `UNK1105..1120` en `(54, 27)` entre `gw` et `h2_clean27_0`.
2. **En parallèle, valider l'autre voie (`BBDHCLK0` + alignement `PCLK` / `FCLK` ou fix RTL `wstep < 8`)** : avec `BBDHCLK0`, le verrouillage `WL` et `C=8` existent déjà (`wl_dlyck3` / `wl_dlyck4`), il ne manquait que la marge de phase `DQS`/`PCLK` (`W=20` à `W=38`).
3. **Corriger le bug RTL `wstep < 8` dans `Ddr3ControllerCore.scala`**, puis une fois le `[PASS]` multi-itérations confirmé sur `COM8`, porter proprement les correctifs dans `E:\apicula`, `~/nextpnr` et `ddr3/src/`.
