SECTIONS {
  .hook_color   0x60518615 : { *(.hook_color) }
  .hook_crg     0x611cb24d : { *(.hook_crg) }   /* crop round 3: the GUI screen spec's ratio byte */
  .hook_rg1     0x611e429e : { *(.hook_rg1) }   /* #220: the full panel's position guide */
  .hook_rg2     0x611eabe5 : { *(.hook_rg2) }   /* #220: the same on the second panel layout */
  .hook_rg3     0x611d5187 : { *(.hook_rg3) }   /* #220: the same on the third panel layout */
  .hook_rc1     0x6122bc2d : { *(.hook_rc1) }   /* #220: sequential shooting's AF target: the screen opens */
  .hook_rc2     0x6122c2ba : { *(.hook_rc2) }   /* #220: its update, first read */
  .hook_rc3     0x6122c348 : { *(.hook_rc3) }   /* #220: its update, second read */
  .hook_crf     0x61042760 : { *(.hook_crf) }   /* subject frames in the crop modes: the drawing's ratio compare */
  .hook_csf     0x610427a0 : { *(.hook_csf) }   /* crop built-in 3: subject frames' clip, after the row pick */
  .hook_cak     0x6129212f : { *(.hook_cak) }   /* crop built-in 5: the AF target's area by key */
  .hook_caq     0x612926ad : { *(.hook_caq) }   /* crop built-in 5: the AF target step's area key */
  .hook_cgw     0x60903ff5 : { *(.hook_cgw) }   /* crop modes: the AF module's point window */
  .hook_cai     0x609b3c2c : { *(.hook_cai) }   /* crop built-in 5, cb7: the AF module's Image Aspect read */
  .hook_crp     0x60046a19 : { *(.hook_crp) }   /* crop built-in 5, cb8: the boxes' screen row picker */
  .hook_crx     0x60455cfa : { *(.hook_crx) }   /* crop built-in 6, cb10: the XMP writer's entry (the photo-info block) */
  .hook_cam     0x61291370 : { *(.hook_cam) }   /* crop built-in 5: the AF target move's area key */
  .hook_crh     0x60dc4bb1 : { *(.hook_crh) }   /* crop round 5: the live histogram's area (Set_Histogram_CalcMode) */
  .hook_crk     0x6111341e : { *(.hook_crk) }   /* crop round 9c: the single frame's info build, after its label code */
  .hook_crl     0x611509c2 : { *(.hook_crl) }   /* crop built-in review: the playback ratio label's choice */
  .hook_crq     0x60c7c18a : { *(.hook_crq) }   /* crop round 10: the play component's record-mode lookup (reads only) */
  .hook_crr     0x611133cd : { *(.hook_crr) }   /* crop round 10: SimplePlayCommon's quality lookup */
  .hook_cz1     0x60c15483 : { *(.hook_cz1) }   /* #97: live view zoom, getZoomArea's ratio read (Magnify) */
  .hook_cz2     0x60c13f97 : { *(.hook_cz2) }   /* #97: the same read in adjustZoomFrameLimitPos */
  .hook_czl     0x60c140a6 : { *(.hook_czl) }   /* crop built-in 2: magnify limits, after the row pick */
  .hook_cz3     0x611f965a : { *(.hook_cz3) }   /* #97: the Image Aspect screen's size record lookup */
  .hook_shutter 0x60415216 : { *(.hook_shutter) }
  .ext1         0x6031e920 : { *(.ext1) }
  .ext4         0x60a8f100 : { *(.ext4) }
  .hook_set     0x60b8798b : { *(.hook_set) }
  .hook_pmod    0x6129ba07 : { *(.hook_pmod) }
  .hook_rsp     0x611c3cb5 : { *(.hook_rsp) }
  .hook_su      0x604b7730 : { *(.hook_su) }
  .hook_sel2    0x60504b5d : { *(.hook_sel2) }
  .hook_tch     0x612a8db3 : { *(.hook_tch) }     /* #75: a touch's idle re-arm, 30 s in Picture Mode */
  .hook_c1e     0x605053cc : { *(.hook_c1e) }
  .hook_wl      0x604b8d91 : { *(.hook_wl) }
  .hook_trs     0x604cf156 : { *(.hook_trs) }
  .hook_trl     0x604cf1a4 : { *(.hook_trl) }
  .hook_dp1     0x6054fffd : { *(.hook_dp1) }     /* #91: the per-photo Detail / Drive Priority choice (development parameters +323) */
  .hook_dp2     0x60558041 : { *(.hook_dp2) }     /* #91: the same choice for capture+7482 */
  .hook_fl      0x6108c7a4 : { *(.hook_fl) }      /* #31 fl1: changeLeverSwitch's end -> fnl_g (notes the flip) */
  .hook_dsk     0x61083040 : { *(.hook_dsk) }     /* Dial Swap: the button dispatcher's key event -> ds_k1 */
  .hook_dsv     0x61083052 : { *(.hook_dsv) }     /* Dial Swap: the button's function code -> ds_val */
  .hook_dsr     0x61083554 : { *(.hook_dsr) }     /* Dial Swap: the dial-job table pick -> ds_res */
  .hook_dss     0x610836d8 : { *(.hook_dss) }     /* Dial Swap: exposure compensation's dial set-up -> ds_sel */
  .hook_dm1     0x6124433d : { *(.hook_dm1) }     /* Dial Swap: the shooting screen's dial marks -> ds_m1 .. ds_m3 */
  .hook_dm2     0x61244ae3 : { *(.hook_dm2) }
  .hook_dm3     0x61245084 : { *(.hook_dm3) }
  .hook_df1     0x6122d5b9 : { *(.hook_df1) }     /* Dial Swap: the screen state's dial jobs, 9 modes -> ds_f1 .. ds_f9 */
  .hook_df2     0x6122d67c : { *(.hook_df2) }
  .hook_df3     0x6122d73f : { *(.hook_df3) }
  .hook_df4     0x6122d802 : { *(.hook_df4) }
  .hook_df5     0x6122d8c5 : { *(.hook_df5) }
  .hook_df6     0x6122d986 : { *(.hook_df6) }
  .hook_df7     0x6122da47 : { *(.hook_df7) }
  .hook_df8     0x6122db08 : { *(.hook_df8) }
  .hook_df9     0x6122db7e : { *(.hook_df9) }
  .hook_msr1    0x6128f5ab : { *(.hook_msr1) }    /* Lowest S/S on a dial: the Dial Function screen's A rings -> ls_rg */
  .hook_msr2    0x6128f5ba : { *(.hook_msr2) }
  .hook_pmp     0x6119a063 : { *(.hook_pmp) }     /* #137 Picture Mode on a button: the camera application's GUI post -> pm_post */
  .hook_xmp     0x60455d39 : { *(.hook_xmp) }     /* #115 the look in the photo: the JPEG XMP writer after its packet copy -> xm_g */
  .hook_hvb     0x61050dcf : { *(.hook_hvb) }     /* hsl-swatches: the wheel drawing after its background -> hv_bg (Balance) */
  .hook_hv      0x61050bbb : { *(.hook_hv) }      /* hsl-swatches: command 13's frame swap -> hv_c13 (the bars' colours) */
  .hook_tone    0x605197d7 : { *(.hook_tone) }
  .hook_fx      0x60555e50 : { *(.hook_fx) }
  .hook_lv      0x6046b8bb : { *(.hook_lv) }
  .hook_wt      0x605048c1 : { *(.hook_wt) }
  .hook_ag      0x610833b3 : { *(.hook_ag) }
  .hook_dl      0x610ba015 : { *(.hook_dl) }
  .hook_dmg     0x6109355f : { *(.hook_dmg) }
  .hook_ex      0x60457578 : { *(.hook_ex) }
  .hook_scw     0x61157d30 : { *(.hook_scw) }
  .hook_stw     0x6128b1d3 : { *(.hook_stw) }
  .hook_nr1     0x603c8038 : { *(.hook_nr1) }
  .hook_nr2     0x603e7891 : { *(.hook_nr2) }
  .hook_sh      0x603e767f : { *(.hook_sh) }
  .hook_cl      0x604955f1 : { *(.hook_cl) }
  .hook_rng     0x611d1041 : { *(.hook_rng) }
  .hook_dot     0x611d10fb : { *(.hook_dot) }
  .hook_lc      0x611d1982 : { *(.hook_lc) }
  .hook_str     0x610f56a6 : { *(.hook_str) }
  .hook_pg      0x611d07a4 : { *(.hook_pg) }
  .hook_pg2     0x611c3709 : { *(.hook_pg2) }
  .hook_arw     0x611d0be0 : { *(.hook_arw) }
  .hook_rev     0x611b21e8 : { *(.hook_rev) }
  .hook_stp     0x611b201b : { *(.hook_stp) }
  .hook_ic      0x610f5611 : { *(.hook_ic) }
  .hook_gx      0x610f6016 : { *(.hook_gx) }
  .hook_pme     0x6125becc : { *(.hook_pme) }
  .hook_sc      0x610cdf05 : { *(.hook_sc) }
  .hook_pu      0x611d04ec : { *(.hook_pu) }
  .hook_pe      0x611d059c : { *(.hook_pe) }   /* the Picture Mode update's end: the bottom bar back off the grid rows */
  .hook_rr      0x611356e6 : { *(.hook_rr) }   /* the row refresh (property 275's handler): the holder's scene swap */
  .hook_inf     0x611c29c2 : { *(.hook_inf) }   /* rgb-curves: INFO goes to the row's panel for 5397 / 5398 / MX_IT */
  .hook_rsi     0x611c296f : { *(.hook_rsi) }   /* rgb-curves: the held-OK reset the same */
  .hook_gs      0x60516c89 : { *(.hook_gs) }    /* #216: the RGB gamma stage's curve copy -> gs_g */
  .hook_mx      0x6051485a : { *(.hook_mx) }    /* colour mix: the matrix function's row-scaling call */
  .hook_bar     0x611d1035 : { *(.hook_bar) }
  .hook_rda     0x611d16b4 : { *(.hook_rda) }
  .hook_rdb     0x611d1725 : { *(.hook_rdb) }
  .hook_si      0x6123043d : { *(.hook_si) }
  .hook_lv2     0x611d33d8 : { *(.hook_lv2) }
  .hook_wbt     0x611d1efd : { *(.hook_wbt) }   /* #208: the WB menu's WB row, its '*' test -> fw_ttl */
  .hook_bga     0x6123825e : { *(.hook_bga) }   /* border preview: the grid builders' grid read -> bl_gv */
  .hook_bgb     0x611cb433 : { *(.hook_bgb) }
  .hook_bgc     0x611e44d7 : { *(.hook_bgc) }
  .hook_bgd     0x611eae1e : { *(.hook_bgd) }
  .hook_blk     0x611c7922 : { *(.hook_blk) }   /* border preview: the line lookup's loop end -> bl_tail */
  .hook_band    0x610f66d3 : { *(.hook_band) }  /* #127: the grid helper's RECT call, before it -> bl_band */
  .hook_evl     0x601f368f : { *(.hook_evl) }   /* #127: the OSD level setter's OSD1 call -> bz_osd1 */
  .hook_evm     0x6020dcaa : { *(.hook_evm) }   /* #127: the other level write's OSD1 call -> bz_osd2 */
  .hook_rt      0x610dabe4 : { *(.hook_rt) }    /* #159: the picture object's draw, its end -> rt_draw (row page titles in the camera's font) */
  .hook_fv      0x6120b698 : { *(.hook_fv) }    /* fwver: the Firmware Version page's build, its end -> fv_add */
  .ext2         0x607187a8 : { *(.ext2) }
  .ext7         0x6164afd0 : { *(.ext7) }
  .ext3         0x6081fe10 : { *(.ext3) }
  .ext8         0x617e45f0 : { *(.ext8) }
  .ext5         0x60adb5b0 : { *(.ext5) }
  .ext10        0x61aa4300 : { *(.ext10) }
  .ext6         0x60f49590 : { *(.ext6) }
  .ext9         0x619a9670 : { *(.ext9) }
  .ext11        0x60f49800 : { *(.ext11) }
  .ext12        0x60f59800 : { *(.ext12) }
  .ext13        0x60f84000 : { *(.ext13) }   /* v0.30 test 10: the debug log, after the built-in files (#124: moved down, see build.py; #115: 4 KiB up) */
  .ext14        0x60f98000 : { *(.ext14) }   /* Halation Radius: its code (16 KiB) */
  .ext15        0x60f9c000 : { *(.ext15) }   /* fix99-4's space, to 0x60fbd000 = section 6's loaded end; scratch RAM (not loaded) from there to 0x6103f000 */
  .ext16        0x60a8f800 : { *(.ext16) }   /* #104 framing-lines-3: section 4's gap, GX5-proven (camera 2026-11-27); build.py raises s4's end word */
}
color_builder = 0x60518381;
PA_START      = 0x6108dcc7;   /* peaking from the menu, "stays on" (peakhooks.s): the GUI's MF Assist start (d0 kind) */
PA_END        = 0x6108dda6;   /* ... its end */
PA_DMODE      = 0x61087e84;   /* ... the display mode read */
PA_B9         = 0x610b9eb7;   /* ... the GUI loop's first handler */
si_get44      = 0x610fd8ef;   /* screen info: the shooting-screen updater's settings getter (d0 id, a0 out) */
si_sv0        = 0x60b8781f;   /* screen info: the facade's stock SetValue (vtable +4) */
si_back       = 0x61230443;   /* screen info: after the hook's replaced mov 0x62ceeb54,a0 */
hz_back2      = 0x611d33dd;   /* #167 lv4: after .hook_lv2 (mov 2664,a2; add d3,a2) */
pm_back       = 0x611bd90f;
stock_sel     = 0x60b86a01;
rng_back      = 0x611d1090;
dot_back      = 0x611d1103;
lc_back       = 0x611d19b4;
cha_back      = 0x611c2446;
chb_back      = 0x611c25a1;
chc_back      = 0x611c2705;
chd_back      = 0x611c2867;
chf_back      = 0x611c2d03;
lch_back      = 0x611d0b72;
HS_CASE       = 0x611d04e5;   /* rgb-curves: the column update's case for H&S (5398) */
LC_PICK       = 0x611c7785;   /* rgb-curves: the left cell's pick from an option list (lch_back's call) */
LC_DONE       = 0x611d0b90;
WH_UPD        = 0x611d1308;   /* its routine (call [d2,d3,a2,a3],56), WH_END after it, WH_STAR the wheel's "changed?" (call [d2,d3,a2,a3],28) */
WH_END        = 0x611d04ec;
WH_STAR       = 0x611d184e;
WH_CASE       = 0x611d04d3;   /* split-tone row: the wheel row's case in the column update switch 0x615510cc */
STAR_END      = 0x611d1acb;
HS_STAR       = 0x611d1ab1;   /* five-point curve: the H&S row's own "changed?" case (sw13) */
INF_GO        = 0x611c29cf;   /* rgb-curves: the row event function (0x611c28xx): INFO to the row's panel */
INF_NO        = 0x611c29fb;   /* ... not */
RSI_GO        = 0x611c298e;   /* its held-OK reset to the row's panel */
RSI_111       = 0x611c29ad;   /* ... item 111's own */
RSI_NO        = 0x611c2a07;   /* ... nothing */   /* rgb-curves: the row-changed function's end (d2 1 -> 1, else 2) */   /* rgb-curves: lch_back after that call */
nf_get        = 0x60063380;
pg_back       = 0x611d07bd;
pgm_back      = 0x611c3710;
rsp_back      = 0x611c3cbd;
sf_stock      = 0x604be2aa;
wl_back       = 0x604b8d99;         /* ft8: after the work-list key read */
xmp_back      = 0x60455d3e;         /* #115 the look in the photo: the XMP writer's `ret [d2],8` after its copy */
su_stock      = 0x604b97db;
prop_set      = 0x610cd5c4;
wb_shift      = 0x611d2941;
sc_back       = 0x610cdf0b;
sc_set        = 0x610cdf05;
sc_ref        = 0x61192d6c;
pu_back       = 0x611d04f2;
pe_back       = 0x611d05a2;
pe_ret        = 0x611d05b2;
rr_back       = 0x611356ec;
gx_back       = 0x610f601c;
pme_back      = 0x6125bed1;
ev_arg        = 0x6129b050;         /* ft1: the still set-up (Grainy Film's texture is made here) */
arw_back      = 0x611d0be8;
rv_469        = 0x611b21f2;
rv_back       = 0x611b2217;
stp_back      = 0x611b2021;
stp_end       = 0x611b2041;
str_lang      = 0x610f56bd;
str_back      = 0x610f56ac;
lc5_back      = 0x611d0a09;
f2c_obj       = 0x611c2ce8;
f2c_none      = 0x611c2d42;
bar_59        = 0x611d1057;
bar_5399      = 0x611d1074;
bar_none      = 0x611d1092;
bar_tail      = 0x611d118e;   /* #127 step 8: the slider builder's tail, after its parts (bz_dot) */
rda_none      = 0x611d16ee;
rda_11        = 0x611d16e6;
rdb_none      = 0x611d175f;
rdb_11        = 0x611d1757;

color_resume  = 0x6051861a;
getter        = 0x60063380;
gui_get       = 0x610fd8ef;   /* border preview: the GUI's setting read (its cache, else the settings interface) */
fv_lab        = 0x611c782f;   /* fwver: a line's label into its record (a0 the viewer, d0 the record, a1 the label) */
fv_back       = 0x6120b69e;   /* fwver: the build's end, ret [d2,d3,a2,a3],84 */
gl_loop       = 0x611c78cc;   /* border preview: the line lookup's record loop */
gl_ret        = 0x611c7927;   /* and its retf */
trig          = 0x60415343;
trig_resume   = 0x6041521b;
get_tid       = 0x6003193e;
malloc        = 0x60024068;
free          = 0x6002409a;
LOCK          = 0x60075f73;   /* v0.28 halation: as the code block's xb_open */
UNLOCK        = 0x60075fbc;
AB_GET        = 0x6041a1f9;   /* #114 abkt.s: a setting's value by index (d0 id, d1 index, a0 store), `call ...,[],4` */
AB_SET        = 0x60063431;   /* #114 abkt.s: the camera's setter (d0 id, d1 index, a0 store, a1 value), `call ...,[d2,d3,a2,a3],40` */
WINMAP        = 0x60071018;
FLUSH         = 0x60070e69;
LV_GET        = 0x6007d59f;   /* #167 level.s: the level getter (PER_SLOPE), a0 = record, `call ...,[d2,d3,a2,a3],20` */
RES_SZ        = 0x601d7546;   /* better grain g1: the grain tile's size (resource 0x8001) */
RES_LD        = 0x604ce6c9;   /* its load into the texture builder's buffer */
TLD_BACK      = 0x604cf1a9;   /* after that call in the builder 0x604cf0b9 */
FD_DEC        = 0x6055aa5c;   /* #91: the camera's per-photo choice, a0 = request -> 1 Detail processing, 0 Drive Priority's */
FL_BACK       = 0x6108c7aa;   /* #31 fl1: changeLeverSwitch after its first store (mov d3,(0x62b7f7d4)) */
FL_BACK2      = 0x6108c7b0;   /* #31 fl1: after its second store */
FNL_FAC       = 0x60b8696a;   /* #31 fl2: the settings facade -> a0 (vtable +40 = selectable: d0 id, d1 value -> d0 1 / 0) */
FNL_MOV       = 0x610b6882;   /* #31 fl2: the lever handler's own movie check (d0 1 = movie) */
PM_VALF       = 0x610833b3;   /* #137 Picture Mode on a button: the dispatcher's value read (hooked: editor.s ar_get) */
PM_OKP        = 0x6109faf7;   /* ... live view's OK press handler (-> state 0x5911) */
PM_OKR        = 0x6109fbec;   /* ... state 0x5911's OK release handler (opens the control panel) */
pm_gc         = 0x6119a06b;   /* ... the table post's call of the GUI event message's builder (Film Rolls' hook site) */
DS_K1F        = 0x610830c9;   /* Dial Swap: the dispatcher's key -> button setting walk */
DS_K1B        = 0x61083046;   /* ... after that call (mov d0,d3) */
DS_FULL       = 0x610831c2;   /* ... the button's full flag */
DS_VB         = 0x61083059;   /* ... after that call (cmp 1,d0) */
DS_VE         = 0x6108306b;   /* ... the dispatcher's end (mov d2,d0; ret) */
DS_RESF       = 0x610835de;   /* ... the dial-job table pick */
DS_RB         = 0x6108355a;   /* ... after it (cmp 0,a2) */
DS_S1         = 0x6108376c;   /* ... 0x6108369f's position-1 tables */
DS_S2         = 0x610836e6;   /* ... its position-2 tables */
DS_LEVO       = 0x60b3351a;   /* the dial marks' lever object (its +236: the lever's position, 0 = position 1) */
DS_MKQ        = 0x61246c97;   /* the dial marks' "lever does nothing here" question (1 = position 1) */
DS_M1A        = 0x61244369;   /* the screen builders' position-1 / position-2 branches (dialswap.s ds_m1..ds_m3) */
DS_M1B        = 0x612443c5;
DS_M2A        = 0x61244b0f;
DS_M2B        = 0x61244b6b;
DS_M3A        = 0x612450b2;
DS_M3B        = 0x6124517f;
DS_F_D604     = 0x6122d604;   /* the state filler's position-1 / position-2 branches (dialswap.s ds_f1..ds_f9) */
DS_F_D65C     = 0x6122d65c;
DS_F_D6C7     = 0x6122d6c7;
DS_F_D71F     = 0x6122d71f;
DS_F_D78A     = 0x6122d78a;
DS_F_D7E2     = 0x6122d7e2;
DS_F_D84D     = 0x6122d84d;
DS_F_D8A5     = 0x6122d8a5;
DS_F_D910     = 0x6122d910;
DS_F_D968     = 0x6122d968;
DS_F_D9D1     = 0x6122d9d1;
DS_F_DA29     = 0x6122da29;
DS_F_DA92     = 0x6122da92;
DS_F_DAEA     = 0x6122daea;
DS_F_DB53     = 0x6122db53;
DS_F_DBC9     = 0x6122dbc9;
DS_F_DC20     = 0x6122dc20;
LS_DJOB       = 0x610834f4;   /* Lowest S/S on a dial (minss.s): a dial event -> its job's code now (lever, Dial Swap and all) */
LS_RGB        = 0x6128f685;   /* ... the Dial Function screen's ring set-up, after the count (mov (16,sp),a0; mov d0,(52,a0)) */
DS_OBJ        = 0x610c86ae;   /* an object's instance (a0 its descriptor), as the lever handler uses it */
FD2_BACK      = 0x60558046;   /* #91: after its call at 0x60558041 */
OS_FOPEN      = 0x608d4d22;
OS_FCLOSE     = 0x608d4d2b;
OS_FSEEK      = 0x608d4fb1;
OS_FTELL      = 0x608d4f47;
OS_FREAD      = 0x608d4eb7;
STATE         = 0x62b4dd16;
HLS_TID       = 0x62b4dd14;
SECBITS       = 0xa32de590;
MS_A          = 0x603692f8;
MS_B          = 0x60369300;
MS_C          = 0x60369308;
POOL          = 0xa2852000;
NEG_POOL      = 0x5d7ae000;
HMAX          = 0xae81;
MAGIC         = 0x42334d4f;
FILE_LEN      = 544;
HDR_LEN       = 32;
PAYLOAD_LEN   = 512;
CRC_TAIL      = 524;
stock_get     = 0x60b86de7;
stock_cnt     = 0x60b86e09;
stock_vbi     = 0x60b87031;
stock_default = 0x60b86e44;
manager       = 0x60bb528f;
sget          = 0x603f0111;
stock_init    = 0x6122393a;
stock_info    = 0x6122661b;
gpi_setpal = 0x610f717b;          /* wheel-hsl-view h3: GPISetPalette (om-emu ports E147 0x510d615b) */
refresh       = 0x611b20ea;
facade        = 0x60b8696a;
cm_stock      = 0x60b8764c;   /* k2: the facade's Assign (entry 18), after cm_asg */
cm_rstock     = 0x60b871f3;   /* k6: the facade's Recall (entry 20), from cm_rcl */
cm_xstock     = 0x60b86aaf;   /* p2: the facade's Assign > Reset (entry 19), after cm_rst */
fwrite        = 0x608d4da9;
EMARK         = 680;
AXIS          = 684;
DIRTY         = 685;
STATUS        = 686;
EDK           = 687;
GLOW          = 688;
EMAGIC        = 0x45334d4f;
aget          = 0x603f039d;
GPTR          = 700;
GMAGIC        = 0x47334d4f;
GHDR          = 0x0b0ae031;
GDESC         = 0xa49ecdf8;
RT_DT         = 0x610e7818;   /* #159 rowtitle.s: the camera's DrawText */
RT_PD         = 0x610eaf3d;   /* #159 rowtitle.s: the camera's picture draw (a1 -> -> descriptor) */
RT_PE         = 0x610e59ef;   /* #159 rowtitle.s: the stock call at .hook_rt */
RT_BACK       = 0x610dabee;   /* #159 rowtitle.s: back after .hook_rt */
RT_FONT       = 0x610f459d;   /* #159 rowtitle.s: GcSetFontById (a0 gc, d0 id -> a0 the font before) */
RT_FMODE      = 0x610f4647;   /* #159 rowtitle.s: a0 gc, d0 2, as the camera's text object */
RT_FREST      = 0x610f50d1;   /* #159 rowtitle.s: a0 the font before: put back */
GSTOCK_P      = 0xa49ebe40;
GSTOCK_S      = 4022;
stock_isdef   = 0x6129bad6;
tone_next     = 0x60518fa4;
GS_COPY       = 0x605169a4;   /* #216: the RGB gamma stage's curve copier */
GS_BACK       = 0x60516c92;   /* #216: after the stage's call of it */
MX_BACK       = 0x6051485f;   /* colour mix: after the matrix function's row-scaling call */
MX_RET        = 0x605196fb;   /* colour mix: the matrix function's return in the development function (split toning's) */
mx_mul        = 0x60514290;   /* colour mix: the camera's 3 x 3 multiply (a0 out = a1 x d0, s16, 256 = 1.0) */
mx_row        = 0x605144ef;   /* colour mix: the camera's row scaling (a0 out <- a1, rows to 128) */
LPTR          = 708;
LIDX          = 712;
BKUP          = 720;
LKMAGIC       = 0x4b334d4f;
PFMAGIC       = 0x50334d4f;
PF_LEN        = 1632;
NMAGIC        = 0x4e334d4f;
NENT          = 720;
NPTR          = 800;
TTAB          = 816;
TORG          = 820;
TBUF          = 836;
stock_up      = 0x61223ef7;
stock_down    = 0x612241b6;
stock_event   = 0x61225d52;
stock_left    = 0x6122471c;
stock_right   = 0x61224c1c;
fx_back       = 0x60555e56;
fx_tail       = 0x60555ed6;
XPTR          = 692;
lv_x          = 0x6046b8ee;
lv_skip       = 0x6046b94f;
wt_back       = 0x605048c7;
XTAG          = 0x58000000;
SEL           = 0x6052cf39;
TMR_ARM       = 0x612970e8;   /* #75: start a timer (d0 id, d1 ms) */
sdl_hls_loop     = 0x60af0fff;
sdl_classifier   = 0x60af10da;
sdl_resume       = 0x60af1021;
sdl_next_receive = 0x60af10c6;
sdl_drive_status = 0x608e7b48;
sdl_heap_alloc   = 0x60dd92e0;
sdl_heap_tag     = 0x60de941d;
sdl_task_create  = 0x6004da3f;
sdl_task_start   = 0x60030899;
sdl_dly_tsk      = 0x60031581;
sdl_queue_send   = 0x6004d171;
sdl_ext_tsk      = 0x60031808;
scw_set       = 0x6128abe0;
stw_set       = 0x6128ab86;
stw_back      = 0x6128b2c6;
ar_getv       = 0x61085dbb;         /* v0.27: the key dispatcher's plain setting getter (GetValue) */
ar_setv       = 0x61085d05;         /* v0.27: its setter pair (SetValue through the facade, as the dial handler) */
ar_vget       = 0x610834b1;         /* v0.27: the dispatcher's value read, assigned value: mov d2,d0; call getter; ret */
ar_vback      = 0x610833b8;         /* v0.27: the value read after its first 5 bytes (.hook_ag) */
dl_mexp       = 0x610865c5;         /* #37: non-zero while a Multiple Exposure frame can be deleted */
dl_mx         = 0x610b8397;         /* #37: live view's stock Delete press handler (deletes that frame) */
dl_fn         = 0x610a2407;         /* #37: live view's AF-ON press handler (runs the button function) */
dl_walk       = 0x610b9fe0;         /* #37: the state block walk's loop start (clr d3) */
dl_hit        = 0x610ba01a;         /* #37: the walk's end after .hook_dl's 5 bytes, an entry with a handler */
dl_none       = 0x610ba054;         /* #37: the walk's return (d0 = found) */
gp_build      = 0x610f48c3;         /* Film Rolls: the GUI event message's builder (d0 the event, d1 its parameter, a0, a1) */
/* OpenVG 1.1 of the firmware, the C3D renderers on CPU 1 (found for Film Rolls E1, removed 2026-12-21). The direct
 * entries past each `calls` prologue, with the frames of the firmware's own call sites (research/NOTES.md, E1) */
cc_swap       = 0x610502fc;         /* the renderers' eglSwapBuffers of their surface (call ..,[],16) */
cc_w          = 0x62f490cc;         /* the Color Creator surface's width / height (the renderer's vgClear) */
cc_h          = 0x62f490d0;
c3d_wheel_end = 0x61051122;         /* command 13's wheel drawing: its `add 484,sp; ret` (hv_bg) */
vg_seti       = 0x617b4293;         /* [d2,d3],12 */
vg_trans      = 0x617b4211;         /* vgTranslate past its prologue: [d2,d3],12, d0 / d1 the floats tx / ty */
cs_choice     = 0x611d0c7f;         /* Picture Mode column update: the choice rows' bar setup ([d2,d3,a2,a3],88; test 12) */
cs_after      = 0x611d04ec;         /* ... and where their case goes on (0x611d04b6's bra) */
vg_setfv      = 0x617b42af;         /* [d2,d3,a2],20 */
vg_ident      = 0x617b41b3;         /* [],4 */
vg_clear      = 0x617b4923;         /* [d2,d3,a2,a3],28 */
vg_cpath      = 0x617b495d;         /* [d2,d3,a2,a3],40 */
vg_append     = 0x617b4a2e;         /* [d2,d3,a2,a3],28 */
vg_dpath      = 0x617b4b5f;         /* [d2,d3,a2,a3],28 */
vg_draw       = 0x617b4b85;         /* [d2,d3,a2],20 */
vg_cpaint     = 0x617b4bbb;         /* [d2],8 */
vg_dpaint     = 0x617b4bd6;         /* [d2],8 */
vg_setpi      = 0x617b4425;         /* vgSetParameteri (0x617b4420 past its movm, add): [d2,d3,a2],28; d0 object, d1 type, a0 value (0x61051715) */
vg_setpfv     = 0x617b44c7;         /* vgSetParameterfv (0x617b44c2): [d2,d3,a2,a3],32; d0 object, d1 type, a0 the floats, a1 count (as the stock call at 0x61051724) */
vg_setpaint   = 0x617b4bf0;         /* [d2,d3],12 */
vg_setcolor   = 0x617b4c29;         /* [d2,d3],12 */
ex_back       = 0x60457580;         /* v0.27 EXIF: after the hook's 8 bytes */
ds_get        = 0x610cd5ac;         /* #54: the camera's data store, read: a0 buffer, d0 item, d1 length (call [],4) */
ds_put        = 0x610cd5c4;         /* #54: and write, marking the item changed: a1 0 as the camera's (call [d2,a2],16) */
/* custom crop modes (crop.s): where the stock switch cases continue after setting width and height */
cr_os_j       = 0x60c14d28;
cr_ta_j       = 0x60c15156;
cr_sa_j       = 0x60c0670e;
cr_sb_j       = 0x60c28c7b;
cr_sc_j       = 0x60c2ab68;
cr_pb_j       = 0x60c66889;
cr_gv0        = 0x610fd8ef;         /* the GUI getter (d0 id, a0 out) */
cr_pbk1_back  = 0x61113424;         /* crop round 9b: SimplePlayCommon after mov (2844,sp),d2; mov 78,a0 */
ex_tag        = 0x6042f92e;         /* #93: the shown photo's Exif tag text (d0 group, d1 tag, a0 copy to / 0, a1 its size) -> a0 */
cr_pq_back    = 0x60c7c18f;         /* crop round 10: the record-mode lookup after its first three */
cr_pqg_back   = 0x611133d5;         /* crop round 10: SimplePlayCommon's call 0x6110130d */
cr_lr_j       = 0x60bf2d2b;         /* the live view ratio switch: mov d0,(28,sp) (the height) */
cr_rc_j       = 0x60c0d35f;         /* ratioToConvertSize: mov d0,(4,a1); retf [],0 */
cr_oa_j       = 0x60c14b95;         /* getOutputAspect: mov d0,(16,sp) */
cr_spec_back  = 0x611cb253;         /* crop round 3: after the screen spec's ratio byte */
cr_rg1_back  = 0x611e42a3;         /* #220: after 0x611e429e's read of Image Aspect */
cr_rg2_back  = 0x611eabea;         /* #220: after 0x611eabe5's read of Image Aspect */
cr_rg3_back  = 0x611d518c;         /* #220: after 0x611d5187's read of Image Aspect */
cr_rc1_back  = 0x6122bc32;         /* #220: after 0x6122bc2d's read of Image Aspect */
cr_rc2_back  = 0x6122c2bf;         /* #220: after 0x6122c2ba's read of Image Aspect */
cr_rc3_back  = 0x6122c34d;         /* #220: after 0x6122c348's read of Image Aspect */
cr_get        = 0x60419315;         /* the settings getter for `call`, no registers (d0 id -> d0) */
cr_sf_back    = 0x61042767;         /* subject frames: after the ratio compare */
cr_sfr_back   = 0x610427a5;         /* crop built-in 3: subject frames' clip, after the row pick */
cr_akr_back   = 0x61292135;         /* crop built-in 5: the AF target's area by key */
cr_rowp_back  = 0x60046a31;         /* crop built-in 5, cb8: the boxes' screen row picker */
cr_afw_back   = 0x60903ffa;         /* crop modes: the AF module's point window */
cr_afi_back   = 0x609b3c34;         /* crop built-in 5, cb7: the AF module's Image Aspect read */
cr_xsv_back   = 0x60455cff;         /* crop built-in 6, cb10: the XMP writer after its first two instructions */
cr_akm_back   = 0x61291376;         /* crop built-in 5: the AF target move's area key */
cr_dhm_back   = 0x60dc4bb7;         /* crop round 5: Set_Histogram_CalcMode after its entry */
cr_gar        = 0x60c14644;         /* #97: CapThr_ThroughImage::getAspectRatio (Image Aspect as it is; 10 / 1 / 3 in video) */
cr_za1_back   = 0x60c15488;         /* #97: getZoomArea after its getAspectRatio call */
cr_za2_back   = 0x60c13f9c;         /* #97: adjustZoomFrameLimitPos after the same call */
cr_zl_back    = 0x60c140ab;         /* crop built-in 2: adjustZoomFrameLimitPos after its row pick */
cr_szt        = 0x61577278;         /* #97: the Image Aspect screen's size records (5 x 266 B: 4:3, 16:9, 3:2, 1:1, 3:4) */
cr_szb        = 0x611f9660;         /* #97: its record loop after `add cr_szt,a1` (movhu (a1),d0: the record's ratio) */
cr13_back     = 0x61050b59;
bl_rect     = 0x610f74e6;         /* border preview #127: GPI_DRAW_OSD_RECTANGLE's port (research/border/README.md) */
bz_lvl      = 0x60211d01;         /* #127: the OSD level setter's one-plane write (a0 level, d1 plane, d0 channel) */
bz_lvret    = 0x601f3698;         /* #127: the level setter after its OSD1 call */
bz_lvret2   = 0x6020dcb2;         /* #127: the other level write (0x6020dc80) after its OSD1 call */
